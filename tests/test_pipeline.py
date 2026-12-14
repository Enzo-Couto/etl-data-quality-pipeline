"""Tests for the dependency-free ETL pipeline. Run with: python -m unittest"""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

import pipeline

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_transactions.csv"


def make_row(**overrides: str) -> dict[str, str]:
    row = {
        "transaction_id": "tx-1",
        "email": "ana@example.com",
        "amount": "10",
        "currency": "brl",
        "created_at": "2026-01-10T09:30:00Z",
    }
    row.update(overrides)
    return row


def reasons(rows: list[dict[str, str]]) -> list[str]:
    _, rejected = pipeline.transform(rows)
    return [row["reason"] for row in rejected]


class TransformTests(unittest.TestCase):
    def test_normalizes_valid_row(self) -> None:
        accepted, rejected = pipeline.transform([make_row(email=" ANA@EXAMPLE.COM ", amount="79.9")])
        self.assertEqual(rejected, [])
        self.assertEqual(
            accepted,
            [{
                "transaction_id": "tx-1",
                "email": "ana@example.com",
                "amount": "79.90",
                "currency": "BRL",
                "created_at": "2026-01-10T09:30:00Z",
            }],
        )

    def test_blank_currency_defaults_to_brl(self) -> None:
        accepted, _ = pipeline.transform([make_row(currency="  ")])
        self.assertEqual(accepted[0]["currency"], "BRL")

    def test_rejects_invalid_values_with_all_reasons(self) -> None:
        self.assertEqual(
            reasons([make_row(transaction_id="", email="no-at", amount="abc")]),
            ["missing_transaction_id;invalid_email;invalid_amount"],
        )

    def test_rejects_negative_and_non_finite_amounts(self) -> None:
        rows = [make_row(transaction_id=f"tx-{i}", amount=value) for i, value in enumerate(["-1", "NaN", "Infinity"])]
        self.assertEqual(reasons(rows), ["invalid_amount"] * 3)

    def test_rejects_invalid_currency_and_timestamp(self) -> None:
        self.assertEqual(
            reasons([make_row(currency="R$", created_at="yesterday")]),
            ["invalid_currency;invalid_created_at"],
        )

    def test_rejects_duplicate_transaction_id(self) -> None:
        accepted, rejected = pipeline.transform([make_row(), make_row(amount="20")])
        self.assertEqual(len(accepted), 1)
        self.assertEqual(rejected[0]["reason"], "duplicate_transaction_id")
        self.assertEqual(rejected[0]["line_number"], "3")

    def test_rejected_first_occurrence_does_not_block_a_valid_retry(self) -> None:
        accepted, rejected = pipeline.transform([make_row(amount="oops"), make_row()])
        self.assertEqual(len(accepted), 1)
        self.assertEqual(rejected[0]["reason"], "invalid_amount")


class RunTests(unittest.TestCase):
    def test_sample_file_produces_expected_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            self.assertEqual(pipeline.run(SAMPLE, output_dir), (2, 2))
            with (output_dir / "rejected_transactions.csv").open(encoding="utf-8") as handle:
                rejected_ids = [row["transaction_id"] for row in csv.DictReader(handle)]
            self.assertEqual(rejected_ids, ["tx-1003", "tx-1004"])
            self.assertEqual(sorted(p.name for p in output_dir.iterdir()),
                             ["processed_transactions.csv", "rejected_transactions.csv"])

    def test_missing_columns_raise_and_leave_no_temp_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.csv"
            source.write_text("transaction_id,email\ntx-1,a@b.com\n", encoding="utf-8")
            output_dir = Path(tmp) / "out"
            with self.assertRaisesRegex(ValueError, "Missing required columns"):
                pipeline.run(source, output_dir)
            self.assertEqual(list(output_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
