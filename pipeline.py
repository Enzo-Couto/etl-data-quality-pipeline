"""A small, dependency-free ETL pipeline using synthetic transaction data."""
from __future__ import annotations

import argparse
import csv
import re
import tempfile
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, Iterator

OUTPUT_FIELDS = ("transaction_id", "email", "amount", "currency", "created_at")
REQUIRED_FIELDS = set(OUTPUT_FIELDS)
REJECTED_FIELDS = ("line_number", "reason", *OUTPUT_FIELDS)
CURRENCY_PATTERN = re.compile(r"[A-Z]{3}")


def _is_iso_timestamp(value: str) -> bool:
    """Accept ISO 8601 timestamps, including a trailing "Z", on Python 3.10+."""
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def extract(source: Path) -> Iterator[dict[str, str]]:
    """Yield CSV rows one at a time so large inputs do not have to fit in memory."""
    with source.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_FIELDS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
        yield from reader


def iter_transform(
    rows: Iterable[dict[str, str]],
) -> Iterator[tuple[dict[str, str] | None, dict[str, str] | None]]:
    """Yield each row as (accepted, rejected), with exactly one populated.

    A transaction_id that was already accepted earlier in the input is rejected
    as a duplicate so the same transaction is never loaded twice.
    """
    seen_ids: set[str] = set()
    for line_number, row in enumerate(rows, start=2):
        transaction_id = (row.get("transaction_id") or "").strip()
        email = (row.get("email") or "").strip().lower()
        created_at = (row.get("created_at") or "").strip()
        currency = (row.get("currency") or "").strip().upper() or "BRL"
        raw_amount = (row.get("amount") or "").strip()
        errors: list[str] = []

        if not transaction_id:
            errors.append("missing_transaction_id")
        elif transaction_id in seen_ids:
            errors.append("duplicate_transaction_id")
        if "@" not in email:
            errors.append("invalid_email")
        if not CURRENCY_PATTERN.fullmatch(currency):
            errors.append("invalid_currency")
        if not created_at:
            errors.append("missing_created_at")
        elif not _is_iso_timestamp(created_at):
            errors.append("invalid_created_at")

        try:
            amount = Decimal(raw_amount)
            if not amount.is_finite() or amount < 0:
                errors.append("invalid_amount")
        except InvalidOperation:
            amount = Decimal("0")
            errors.append("invalid_amount")

        if errors:
            yield None, {
                "line_number": str(line_number),
                "reason": ";".join(errors),
                **{key: row.get(key, "") for key in OUTPUT_FIELDS},
            }
            continue

        seen_ids.add(transaction_id)
        yield {
            "transaction_id": transaction_id,
            "email": email,
            "amount": f"{amount:.2f}",
            "currency": currency,
            "created_at": created_at,
        }, None


def transform(rows: Iterable[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Compatibility helper for callers that need in-memory results."""
    accepted: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []
    for accepted_row, rejected_row in iter_transform(rows):
        if accepted_row is not None:
            accepted.append(accepted_row)
        if rejected_row is not None:
            rejected.append(rejected_row)
    return accepted, rejected


def load(rows: Iterable[dict[str, str]], destination: Path, fields: tuple[str, ...]) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(source: Path, output_dir: Path) -> tuple[int, int]:
    output_dir.mkdir(parents=True, exist_ok=True)
    accepted_path = output_dir / "processed_transactions.csv"
    rejected_path = output_dir / "rejected_transactions.csv"
    accepted_temp: Path | None = None
    rejected_temp: Path | None = None
    accepted_count = rejected_count = 0

    try:
        with tempfile.NamedTemporaryFile(
            mode="w", newline="", encoding="utf-8", dir=output_dir, suffix=".tmp", delete=False
        ) as accepted_handle, tempfile.NamedTemporaryFile(
            mode="w", newline="", encoding="utf-8", dir=output_dir, suffix=".tmp", delete=False
        ) as rejected_handle:
            accepted_temp = Path(accepted_handle.name)
            rejected_temp = Path(rejected_handle.name)
            accepted_writer = csv.DictWriter(accepted_handle, fieldnames=OUTPUT_FIELDS)
            rejected_writer = csv.DictWriter(rejected_handle, fieldnames=REJECTED_FIELDS)
            accepted_writer.writeheader()
            rejected_writer.writeheader()

            for accepted_row, rejected_row in iter_transform(extract(source)):
                if accepted_row is not None:
                    accepted_writer.writerow(accepted_row)
                    accepted_count += 1
                if rejected_row is not None:
                    rejected_writer.writerow(rejected_row)
                    rejected_count += 1

        accepted_temp.replace(accepted_path)
        rejected_temp.replace(rejected_path)
        return accepted_count, rejected_count
    finally:
        for temporary_path in (accepted_temp, rejected_temp):
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and normalize transaction CSV data.")
    parser.add_argument("--input", type=Path, default=Path("data/sample_transactions.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    accepted, rejected = run(args.input, args.output_dir)
    print(f"Pipeline complete: {accepted} accepted, {rejected} rejected.")


if __name__ == "__main__":
    main()
