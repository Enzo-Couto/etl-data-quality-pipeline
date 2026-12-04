"""A small, dependency-free ETL pipeline using synthetic transaction data."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

OUTPUT_FIELDS = ("transaction_id", "email", "amount", "currency", "created_at")
REQUIRED_FIELDS = set(OUTPUT_FIELDS)


def extract(source: Path) -> list[dict[str, str]]:
    with source.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_FIELDS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
        return list(reader)


def transform(rows: Iterable[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    accepted: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []

    for line_number, row in enumerate(rows, start=2):
        transaction_id = (row.get("transaction_id") or "").strip()
        email = (row.get("email") or "").strip().lower()
        created_at = (row.get("created_at") or "").strip()
        currency = (row.get("currency") or "BRL").strip().upper()
        raw_amount = (row.get("amount") or "").strip()
        errors: list[str] = []

        if not transaction_id:
            errors.append("missing_transaction_id")
        if "@" not in email:
            errors.append("invalid_email")
        if not created_at:
            errors.append("missing_created_at")

        try:
            amount = Decimal(raw_amount)
            if not amount.is_finite() or amount < 0:
                errors.append("invalid_amount")
        except InvalidOperation:
            amount = Decimal("0")
            errors.append("invalid_amount")

        if errors:
            rejected.append({
                "line_number": str(line_number),
                "reason": ";".join(errors),
                **{key: row.get(key, "") for key in OUTPUT_FIELDS},
            })
            continue

        accepted.append({
            "transaction_id": transaction_id,
            "email": email,
            "amount": f"{amount:.2f}",
            "currency": currency,
            "created_at": created_at,
        })

    return accepted, rejected


def load(rows: list[dict[str, str]], destination: Path, fields: tuple[str, ...]) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(source: Path, output_dir: Path) -> tuple[int, int]:
    extracted = extract(source)
    accepted, rejected = transform(extracted)
    load(accepted, output_dir / "processed_transactions.csv", OUTPUT_FIELDS)
    load(rejected, output_dir / "rejected_transactions.csv",
         ("line_number", "reason", *OUTPUT_FIELDS))
    return len(accepted), len(rejected)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and normalize transaction CSV data.")
    parser.add_argument("--input", type=Path, default=Path("data/sample_transactions.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    accepted, rejected = run(args.input, args.output_dir)
    print(f"Pipeline complete: {accepted} accepted, {rejected} rejected.")


if __name__ == "__main__":
    main()
