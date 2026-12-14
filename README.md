# ETL Data Quality Pipeline

A small, dependency-free Python example of an ETL workflow: extract rows from CSV, validate and normalize fields, then write accepted and rejected records separately.

> **Portfolio demo:** this repository is an illustrative project built with synthetic data. It does not contain company data or represent a production system.

## What it demonstrates

- Clear extract, transform, and load stages
- Email, amount, currency and timestamp validation with actionable rejection reasons
- Duplicate `transaction_id` detection so a transaction is loaded only once
- Consistent email casing, currency codes, and decimal formatting
- Separate output files for accepted and rejected records
- A reproducible command-line interface

## Requirements

- Python 3.10 or newer
- No third-party packages

## Run

```bash
python pipeline.py
```

Or choose input and output locations:

```bash
python pipeline.py --input data/sample_transactions.csv --output-dir output
```

The sample contains two valid and two invalid rows. The command creates `output/processed_transactions.csv` and `output/rejected_transactions.csv`. Generated files are ignored by Git.

Example terminal output:

```text
Pipeline complete: 2 accepted, 2 rejected.
```

A row that fails validation is written to the rejected file with its line number and every reason that applies, so it can be reviewed separately:

| Reason | Rule |
| --- | --- |
| `missing_transaction_id` | `transaction_id` is empty |
| `duplicate_transaction_id` | the same `transaction_id` was already accepted earlier in the file |
| `invalid_email` | `email` has no `@` |
| `invalid_amount` | `amount` is not a finite, non-negative number |
| `invalid_currency` | `currency` is not a three-letter code (blank defaults to `BRL`) |
| `missing_created_at` / `invalid_created_at` | `created_at` is empty or not an ISO 8601 timestamp |

## Tests

```bash
python -m unittest
```

The same tests, a syntax check of every Python file and a sample pipeline run execute on GitHub Actions for each push and pull request.

## Project structure

```text
.
├── data/
│   └── sample_transactions.csv
├── output/                 # generated locally
├── tests/
│   └── test_pipeline.py
├── pipeline.py
└── README.md
```

## Other projects in this repository

Each folder below is an independent project with its own `README.md` and `requirements.txt`; they are not used by `pipeline.py`.

| Folder | What it is |
| --- | --- |
| [`realtime-ingestion-platform/`](realtime-ingestion-platform/) | FastAPI event API that publishes to Kafka (Redpanda) and an idempotent consumer that stores events in PostgreSQL, with Docker Compose |
| [`market-price-dashboard/`](market-price-dashboard/) | Streamlit dashboard comparing product prices across markets |
| [`data-center-simulator/`](data-center-simulator/) | Streamlit simulator for data center capacity, PUE and energy cost |
| [`youtube-live-transcriber/`](youtube-live-transcriber/) | Streamlit app that transcribes YouTube videos or live streams in chunks |

Replace the sample with data you are authorized to process before adapting this example.

## License

MIT
