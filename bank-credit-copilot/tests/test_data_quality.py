from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.data_quality import validate_batch
from app.ingestion import read_source


@pytest.fixture(scope="module")
def source_cases():
    return read_source(Path(__file__).resolve().parents[1] / "samples")[0]


def test_demo_passes_with_completeness_warnings_and_no_personal_values(source_cases):
    report = validate_batch(source_cases)
    assert report["engine"] == "great_expectations" and report["engine_version"] == "1.25.0"
    assert report["passed"] and report["error_count"] == 0
    assert report["warning_count"] > 0  # messy/missing-field examples remain ingestible
    assert report["counts"]["cases"] == 6 and report["counts"]["documents"] == 24
    serialized = json.dumps(report)
    assert "079090000001" not in serialized and "HS-001" not in serialized
    assert "120000000" not in serialized and "unexpected_list" not in serialized


@pytest.mark.parametrize("column,value", [("requested_amount", 0), ("term_months", 0),
                                          ("existing_monthly_debt", -1), ("requested_amount", float("inf"))])
def test_invalid_numeric_values_block_publication(source_cases, column, value):
    cases = copy.deepcopy(source_cases[:1])
    cases[0]["fields"]["loan_application"][column] = value
    report = validate_batch(cases)
    assert not report["passed"] and report["error_count"] > 0


def test_valid_data_outside_credit_limits_is_not_a_quality_failure(source_cases):
    cases = copy.deepcopy(source_cases[:1])
    cases[0]["fields"]["loan_application"]["requested_amount"] = 900_000_000
    cases[0]["fields"]["labor_contract"]["monthly_salary"] = 5_000_000
    assert validate_batch(cases)["passed"]  # eligibility belongs to the rule engine


def test_duplicate_and_corrupt_metadata_are_quality_failures(source_cases):
    cases = copy.deepcopy(source_cases[:1] * 2)
    cases[0]["documents"][0]["sha256"] = "broken"
    report = validate_batch(cases)
    assert not report["passed"]
    assert any(c["expectation"] == "expect_column_values_to_be_unique" and not c["success"] for c in report["checks"])
    assert any(c["column"] == "sha256" and not c["success"] for c in report["checks"])


def test_empty_batch_is_rejected():
    assert not validate_batch([])["passed"]


def test_invalid_salary_date_and_amount_are_rejected(source_cases):
    cases = copy.deepcopy(source_cases[:1])
    cases[0]["salary_credits"][0] = {"date": "2026-02-30", "amount": -100}
    assert not validate_batch(cases)["passed"]
