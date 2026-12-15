from __future__ import annotations

import os
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from confluent_kafka import KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from prometheus_client import Counter, Histogram, make_asgi_app

BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "redpanda:9092")
EVENT_TOPIC = os.getenv("KAFKA_EVENT_TOPIC", "events.v1")
DLQ_TOPIC = os.getenv("KAFKA_DLQ_TOPIC", "events.dlq")
PARTITIONS = int(os.getenv("KAFKA_PARTITIONS", "6"))

PUBLISHED = Counter("ingestion_events_published_total", "Events acknowledged by Kafka")
PUBLISH_SECONDS = Histogram("ingestion_publish_seconds", "Time spent publishing an event")
producer = Producer({
    "bootstrap.servers": BOOTSTRAP_SERVERS,
    "enable.idempotence": True,
    "acks": "all",
    "compression.type": "zstd",
    "linger.ms": 10,
    "client.id": "ingestion-api",
})


class EventIn(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    source: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=128)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any]


class EventAccepted(BaseModel):
    event_id: UUID
    status: str


def ensure_topics() -> None:
    admin = AdminClient({"bootstrap.servers": BOOTSTRAP_SERVERS})
    futures = admin.create_topics([
        NewTopic(EVENT_TOPIC, num_partitions=PARTITIONS, replication_factor=1),
        NewTopic(DLQ_TOPIC, num_partitions=PARTITIONS, replication_factor=1),
    ])
    for topic, future in futures.items():
        try:
            future.result(timeout=15)
        except KafkaException as exc:
            if "TOPIC_ALREADY_EXISTS" not in str(exc):
                raise RuntimeError(f"Could not create Kafka topic {topic}: {exc}") from exc


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    ensure_topics()
    yield
    # Deliver anything still buffered before the process exits.
    producer.flush(10)


app = FastAPI(title="Realtime Ingestion API", version="1.0.0", lifespan=lifespan)
app.mount("/metrics", make_asgi_app())


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def publish(payload: bytes, key: str) -> None:
    delivered = threading.Event()
    outcome: list[object] = []

    def on_delivery(error: object, _message: object) -> None:
        outcome.append(error)
        delivered.set()

    try:
        producer.produce(EVENT_TOPIC, key=key, value=payload, on_delivery=on_delivery)
    except BufferError as exc:
        producer.poll(0)
        raise HTTPException(status_code=503, detail="Kafka producer queue is full.") from exc

    deadline = time.monotonic() + 10
    while not delivered.is_set() and time.monotonic() < deadline:
        producer.poll(0.1)
    if not delivered.is_set():
        raise HTTPException(status_code=504, detail="Timed out waiting for Kafka acknowledgement.")
    if outcome[0] is not None:
        raise HTTPException(status_code=503, detail=f"Kafka delivery failed: {outcome[0]}")


@app.post("/v1/events", response_model=EventAccepted, status_code=202)
def ingest(event: EventIn, response: Response) -> EventAccepted:
    encoded = event.model_dump_json().encode("utf-8")
    with PUBLISH_SECONDS.time():
        publish(encoded, str(event.event_id))
    PUBLISHED.inc()
    response.headers["Location"] = f"/v1/events/{event.event_id}"
    return EventAccepted(event_id=event.event_id, status="accepted")
