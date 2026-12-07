# Realtime Ingestion Platform

A local portfolio project that accepts JSON events over HTTP, publishes them to partitioned Kafka topics, and stores them in PostgreSQL with an independently scalable consumer.

## Architecture

```text
HTTP clients -> FastAPI -> Redpanda (Kafka API) -> consumer group -> PostgreSQL
                                                   |-> events.dlq
```

- FastAPI validates event envelopes and acknowledges an event only after Kafka confirms delivery.
- Kafka uses six partitions, idempotent production, acknowledgements from all replicas, batching and compression.
- Consumers read batches and commit offsets only after the PostgreSQL transaction succeeds.
- A unique event ID and `ON CONFLICT DO NOTHING` make database writes safe to replay after a consumer restart.
- Malformed records go to a dead-letter topic with their original topic, partition and offset.
- `/metrics` exposes basic API publish counters and latency in Prometheus format.

The Compose setup uses a single local Redpanda broker with replication factor one. It demonstrates the application design, not production availability or a production security configuration.

## Run locally

Requires Docker Compose.

```bash
docker compose up --build
```

The API is available at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. On first startup, the API creates `events.v1` and `events.dlq`.

Send an event:

```bash
curl -X POST http://localhost:8000/v1/events \
  -H "Content-Type: application/json" \
  -d '{
    "source": "demo",
    "event_type": "order.created",
    "payload": {"order_id": "order-123", "total": 149.90}
  }'
```

Reuse the returned `event_id` in a retried request to demonstrate idempotent storage. Inspect API metrics at `http://localhost:8000/metrics`. Query PostgreSQL with:

```bash
docker compose exec postgres psql -U ingestion -d ingestion -c "SELECT event_type, count(*) FROM events GROUP BY event_type;"
```

## Scaling experiments

Scale the consumer group independently from the API:

```bash
docker compose up --scale consumer=3
```

A consumer group can use up to the number of topic partitions concurrently. Try several batch sizes and producer concurrency levels, then record events/second, p50/p95 publish latency, consumer lag, duplicate retries and recovery time after stopping a consumer.

For a real deployment, use multiple brokers with replication, managed secrets, authentication and TLS, resource limits, schema evolution, retention policies, alerting and load tests. Event delivery from Kafka to PostgreSQL is at-least-once; idempotent writes prevent duplicate rows, but this is not a claim of exactly-once effects across arbitrary systems.
