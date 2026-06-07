from pathlib import Path

from utils.result_recorder import TRACE_FIELDS, normalize_record, write_csv, write_json
from utils.config_reader import load_yaml


trace_cases = load_yaml("data/stability_data.yaml")["trace_cases"]
cases_by_id = {case["case_id"]: case for case in trace_cases}


def test_trace_schema_fields_defined(case_context):
    case = cases_by_id["TRACE-SCHEMA-001"]
    case_context(case)
    required = {
        "case_id",
        "dimension",
        "nodeid",
        "input",
        "expected",
        "actual",
        "result",
        "duration",
        "browser",
        "final_url",
        "screenshot_path",
        "page_load_time",
        "failed_images",
    }
    actual = {"fields": TRACE_FIELDS, "missing": sorted(required - set(TRACE_FIELDS))}
    case_context(case, actual=actual, stable=not actual["missing"])
    assert not actual["missing"], actual


def test_trace_json_records_readable(case_context):
    case = cases_by_id["TRACE-JSON-001"]
    case_context(case)
    path = Path("reports/trace/traceability_self_check.json")
    record = normalize_record({"case_id": case["case_id"], "dimension": case["dimension"], "result": "passed"})
    write_json([record], path)
    actual = {"path": str(path), "exists": path.exists(), "size": path.stat().st_size if path.exists() else 0}
    case_context(case, actual=actual, stable=actual["exists"] and actual["size"] > 0)
    assert actual["exists"] and actual["size"] > 0, actual


def test_trace_csv_records_readable(case_context):
    case = cases_by_id["TRACE-CSV-001"]
    case_context(case)
    path = Path("reports/trace/traceability_self_check.csv")
    record = normalize_record({"case_id": case["case_id"], "dimension": case["dimension"], "result": "passed"})
    write_csv([record], path)
    actual = {"path": str(path), "exists": path.exists(), "size": path.stat().st_size if path.exists() else 0}
    case_context(case, actual=actual, stable=actual["exists"] and actual["size"] > 0)
    assert actual["exists"] and actual["size"] > 0, actual
