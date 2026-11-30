"""Great Expectations quality gate for the normalized ingestion batch, before publication."""

from __future__ import annotations

from datetime import date

SUITE_VERSION = "1"
REQUIRED_DOCUMENTS = {"cccd", "loan_application", "labor_contract", "bank_statement"}


class DataQualityError(RuntimeError):
    """Deterministic data failure: fix the source before retrying the batch."""


def validate_batch(cases: list[dict]) -> dict:
    """Validate exactly the in-memory snapshot that will be written. Return aggregate results only."""
    import great_expectations as gx
    import pandas as pd
    from great_expectations.data_context.types.base import DataContextConfig, InMemoryStoreBackendDefaults

    context = gx.get_context(mode="ephemeral", project_config=DataContextConfig(
        analytics_enabled=False, progress_bars={"globally": False},
        store_backend_defaults=InMemoryStoreBackendDefaults(),
    ))
    source = context.data_sources.add_pandas("loan_ingestion")
    case_rows, doc_rows, credit_rows = [], [], []
    for case in cases:
        fields = case["fields"]
        loan = fields.get("loan_application", {})
        numbers = {
            "requested_amount": loan.get("requested_amount"), "term_months": loan.get("term_months"),
            "existing_monthly_debt": loan.get("existing_monthly_debt"),
            "monthly_salary": fields.get("labor_contract", {}).get("monthly_salary"),
        }
        types = [doc["doc_type"] for doc in case["documents"]]
        case_rows.append({"case_id": case["case_id"].upper(), "sha256": case["source_sha256"],
                          "document_count": len(case["documents"]), **numbers,
                          "integer_values": all(value is None or type(value) is int for value in numbers.values()),
                          "required_documents": REQUIRED_DOCUMENTS.issubset(types),
                          "salary_months": len({c["date"][:7] for c in case["salary_credits"]})})
        doc_rows.extend({"case_id": case["case_id"].upper(), **doc} for doc in case["documents"])
        for credit in case["salary_credits"]:
            try:
                date.fromisoformat(credit["date"])
                valid_date = True
            except (ValueError, TypeError):
                valid_date = False
            credit_rows.append({"amount": credit["amount"], "valid_date": valid_date,
                                "integer_amount": type(credit["amount"]) is int})

    e = gx.expectations
    case_checks = [
        e.ExpectTableRowCountToBeBetween(min_value=1),
        e.ExpectColumnValuesToNotBeNull(column="case_id"),
        e.ExpectColumnValuesToBeUnique(column="case_id"),
        e.ExpectColumnValuesToMatchRegex(column="case_id", regex=r"^[A-Z0-9][A-Z0-9_-]{0,99}$"),
        e.ExpectColumnValuesToNotBeNull(column="sha256"),
        e.ExpectColumnValuesToMatchRegex(column="sha256", regex=r"^[a-f0-9]{64}$"),
        e.ExpectColumnValuesToBeBetween(column="document_count", min_value=1, max_value=8),
        e.ExpectColumnValuesToBeInSet(column="integer_values", value_set=[True]),
    ]
    # These are data validity checks, not the bank's credit eligibility thresholds.
    for column in ("requested_amount", "term_months", "monthly_salary"):
        case_checks.append(e.ExpectColumnValuesToBeBetween(column=column, min_value=0, strict_min=True))
    case_checks.append(e.ExpectColumnValuesToBeBetween(column="existing_monthly_debt", min_value=0))
    doc_checks = [
        e.ExpectTableRowCountToBeBetween(min_value=1),
        e.ExpectCompoundColumnsToBeUnique(column_list=["case_id", "filename"]),
        e.ExpectColumnValuesToNotBeNull(column="sha256"),
        e.ExpectColumnValuesToMatchRegex(column="sha256", regex=r"^[a-f0-9]{64}$"),
        e.ExpectColumnValuesToBeBetween(column="pages", min_value=1),
        e.ExpectColumnValuesToBeBetween(column="bytes", min_value=1, max_value=10 * 1024 * 1024),
    ]
    warning_checks = [
        e.ExpectColumnValuesToNotBeNull(column=column)
        for column in ("requested_amount", "term_months", "monthly_salary")
    ] + [e.ExpectColumnValuesToBeInSet(column="required_documents", value_set=[True]),
         e.ExpectColumnValuesToBeBetween(column="salary_months", min_value=3)]
    suites = [
        ("cases_validity", "error", pd.DataFrame(case_rows, columns=[
            "case_id", "sha256", "document_count", "requested_amount", "term_months", "existing_monthly_debt",
            "monthly_salary", "integer_values", "required_documents", "salary_months",
        ]), case_checks),
        ("documents_validity", "error", pd.DataFrame(doc_rows, columns=[
            "case_id", "filename", "sha256", "doc_type", "pages", "bytes",
        ]), doc_checks),
        ("cases_completeness", "warning", pd.DataFrame(case_rows, columns=[
            "requested_amount", "term_months", "monthly_salary", "required_documents", "salary_months",
        ]), warning_checks),
        ("document_classification", "warning", pd.DataFrame(doc_rows, columns=["doc_type"]), [
            e.ExpectColumnValuesToBeInSet(column="doc_type", value_set=sorted(REQUIRED_DOCUMENTS)),
        ]),
    ]
    if credit_rows:
        suites.append(("salary_validity", "error", pd.DataFrame(credit_rows), [
            e.ExpectColumnValuesToNotBeNull(column="amount"),
            e.ExpectColumnValuesToBeBetween(column="amount", min_value=0, strict_min=True),
            e.ExpectColumnValuesToBeInSet(column="integer_amount", value_set=[True]),
            e.ExpectColumnValuesToBeInSet(column="valid_date", value_set=[True]),
        ]))
    checks = []
    for name, severity, frame, expectations in suites:
        asset = source.add_dataframe_asset(name=name)
        batch = asset.add_batch_definition_whole_dataframe("whole_batch")
        suite = context.suites.add(gx.ExpectationSuite(name=name, expectations=expectations))
        definition = context.validation_definitions.add(gx.ValidationDefinition(name=name, data=batch, suite=suite))
        result = definition.run(batch_parameters={"dataframe": frame}, result_format="BOOLEAN_ONLY")
        for check in result.results:
            # No unexpected values, row samples, source contents or traces are persisted.
            info = check.exception_info or {}
            execution_error = bool(info.get("raised_exception"))
            checks.append({"suite": name, "expectation": check.expectation_config.type,
                           "column": check.expectation_config.kwargs.get("column"),
                           "severity": "error" if execution_error else severity,
                           "success": bool(check.success) and not execution_error})
    errors = sum(not check["success"] and check["severity"] == "error" for check in checks)
    warnings = sum(not check["success"] and check["severity"] == "warning" for check in checks)
    return {"engine": "great_expectations", "engine_version": gx.__version__, "suite_version": SUITE_VERSION,
            "passed": errors == 0, "error_count": errors, "warning_count": warnings,
            "counts": {"cases": len(case_rows), "documents": len(doc_rows), "salary_credits": len(credit_rows)},
            "checks": checks}
