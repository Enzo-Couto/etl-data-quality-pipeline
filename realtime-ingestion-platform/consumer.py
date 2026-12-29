from __future__ import annotations

import json
import logging
import os
import signal
import time
from datetime import datetime
from typing import Any

import psycopg
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer, TopicPartition
from psycopg.types.json import Jsonb

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("ingestion-consumer")

BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "redpanda:9092")
EVENT_TOPIC = os.getenv("KAFKA_EVENT_TOPIC", "events.v1")
DLQ_TOPIC = os.getenv("KAFKA_DLQ_TOPIC", "events.dlq")
GROUP_ID = os.getenv("KAFKA_GROUP_ID", "events-to-postgres-v1")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://ingestion:ingestion@postgres:5432/ingestion"
)
BATCH_SIZE = int(os.getenv("CONSUMER_BATCH_SIZE", "100"))

running = True


def stop(_signum: int, _frame: Any) -> None:
    global running
    running = False


signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)


def connect_database() -> psycopg.Connection:
    while running:
        try:
            connection = psycopg.connect(DATABASE_URL)
            logger.info("Connected to PostgreSQL")
            return connection
        except psycopg.OperationalError:
            logger.info("Waiting for PostgreSQL")
            time.sleep(2)
    raise RuntimeError("Consumer stopped before the database became available")


def send_to_dlq(producer: Producer, message: Any, error: str) -> None:
    record = {
        "source_topic": message.topic(),
        "partition": message.partition(),
        "offset": message.offset(),
        "error": error,
        "raw_value": (message.value() or b"").decode("utf-8", errors="replace"),
    }
    producer.produce(
        DLQ_TOPIC,
        key=f"{message.topic()}:{message.partition()}:{message.offset()}",
        value=json.dumps(record).encode("utf-8"),
    )
    if producer.flush(10) != 0:
        raise RuntimeError("Timed out delivering a malformed event to the dead-letter topic")


def parse_event(message: Any) -> tuple[str, str, str, datetime, dict[str, Any]]:
    raw_value = message.value()
    if raw_value is None:
        raise ValueError("message has no value")
    event = json.loads(raw_value)
    if not isinstance(event, dict):
        raise ValueError("event must be a JSON object")
    event_id = str(event["event_id"])
    source = str(event["source"])
    event_type = str(event["event_type"])
    raw_occurred_at = event["occurred_at"]
    if not isinstance(raw_occurred_at, str):
        raise ValueError("occurred_at must be an ISO 8601 string")
    occurred_at = datetime.fromisoformat(raw_occurred_at.replace("Z", "+00:00"))
    payload = event["payload"]
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    return event_id, source, event_type, occurred_at, payload


def main() -> None:
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP_SERVERS,
        "group.id": GROUP_ID,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
        "max.poll.interval.ms": 300000,
    })
    dlq_producer = Producer({
        "bootstrap.servers": BOOTSTRAP_SERVERS,
        "enable.idempotence": True,
        "acks": "all",
        "compression.type": "zstd",
    })
    consumer.subscribe([EVENT_TOPIC])
    connection = connect_database()

    try:
        while running:
            batch: list[Any] = []
            first_message = consumer.poll(1.0)
            if first_message is None:
                continue
            if first_message.error():
                if first_message.error().code() != KafkaError._PARTITION_EOF:
                    logger.error("Kafka poll failed: %s", first_message.error())
                continue
            batch.append(first_message)

            deadline = time.monotonic() + 0.25
            while len(batch) < BATCH_SIZE and time.monotonic() < deadline:
                message = consumer.poll(0.05)
                if message is None:
                    continue
                if message.error():
                    if message.error().code() != KafkaError._PARTITION_EOF:
                        logger.error("Kafka poll failed: %s", message.error())
                    continue
                batch.append(message)

            valid_rows = []
            offsets: dict[tuple[str, int], int] = {}
            for message in batch:
                key = (message.topic(), message.partition())
                offsets[key] = max(offsets.get(key, -1), message.offset() + 1)
                try:
                    valid_rows.append(parse_event(message))
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                    logger.exception("Sending malformed event to dead-letter topic")
                    send_to_dlq(dlq_producer, message, str(exc))

            try:
                with connection.cursor() as cursor:
                    cursor.executemany(
                        """
                        INSERT INTO events (event_id, source, event_type, occurred_at, payload)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (event_id) DO NOTHING
                        """,
                        [
                            (event_id, source, event_type, occurred_at, Jsonb(payload))
                            for event_id, source, event_type, occurred_at, payload in valid_rows
                        ],
                    )
                connection.commit()
            except Exception:
                connection.rollback()
                logger.exception("Database batch failed; Kafka offsets will not be committed")
                time.sleep(1)
                continue

            consumer.commit(
                offsets=[
                    TopicPartition(topic, partition, offset)
                    for (topic, partition), offset in offsets.items()
                ],
                asynchronous=False,
            )
            logger.info("Committed %d messages (%d valid)", len(batch), len(valid_rows))
    finally:
        connection.close()
        consumer.close()
        dlq_producer.flush(5)


if __name__ == "__main__":
    main()
