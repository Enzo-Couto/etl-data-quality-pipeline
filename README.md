# ETL Data Quality Pipeline

A small, dependency-free Python example of an ETL workflow: extract rows from CSV, validate and normalize fields, then write accepted and rejected records separately.

> **Portfolio demo:** this repository is an illustrative project built with synthetic data. It does not contain company data or represent a production system.

## What it demonstrates

- Clear extract, transform, and load stages
- Email and amount validation with actionable rejection reasons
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

A row with an invalid email or amount is written to the rejected file with a reason so it can be reviewed separately.

## Project structure

```text
.
├── data/
│   └── sample_transactions.csv
├── output/                 # generated locally
├── pipeline.py
└── README.md
```

Replace the sample with data you are authorized to process before adapting this example.

## License

MIT
