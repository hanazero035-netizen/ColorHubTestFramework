from pathlib import Path
import sys


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from utils.config_reader import load_yaml
from utils.http_diagnostics import (
    HTTP_DIAGNOSTIC_FIELDS,
    HTTP_DIAGNOSTIC_RECORDS,
    diagnose_case,
    read_failed_final_urls,
    read_failed_image_urls,
    record_http_diagnostic,
    write_http_diagnostics,
)
from utils.stability_dashboard import write_auxiliary_evidence_reports


def _report_paths(settings):
    http_settings = settings.get("http_diagnostics", {})
    json_path = ROOT_DIR / http_settings.get("json_report", "reports/http_diagnostics.json")
    csv_path = ROOT_DIR / http_settings.get("csv_report", "reports/http_diagnostics.csv")
    return json_path, csv_path


def _trace_csv_path(settings):
    return ROOT_DIR / settings.get("trace_dir", "reports/trace") / settings.get("trace_csv", "trace.csv")


def _record(result):
    record_http_diagnostic(result)
    status = "OK" if result.get("stable") else "CHECK"
    print(f"[{status}] {result.get('case_id')} {result.get('dimension')}")
    return bool(result.get("stable"))


def _run_route_diagnostics(settings, http_cases):
    ok = True
    for case in http_cases.get("route_cases", []):
        ok = _record(diagnose_case(case, settings)) and ok
    return ok


def _run_trace_final_url_diagnostics(settings, http_cases):
    case = http_cases.get("trace_failure_cases", [{}])[0]
    urls = read_failed_final_urls(_trace_csv_path(settings), limit=int(case.get("max_urls", 5)))
    if not urls:
        print("[SKIP] no failed final_url records found in reports/trace/trace.csv")
        return True

    ok = True
    for index, url in enumerate(urls, start=1):
        sub_case = {**case, "case_id": f"{case['case_id']}-{index:02d}", "url": url, "input": url}
        ok = _record(diagnose_case(sub_case, settings)) and ok
    return ok


def _run_trace_image_diagnostics(settings, http_cases):
    case = http_cases.get("image_cases", [{}])[0]
    urls = read_failed_image_urls(_trace_csv_path(settings), limit=int(case.get("max_urls", 3)))
    if not urls:
        print("[SKIP] no failed image URLs found in reports/trace/trace.csv")
        return True

    ok = True
    for index, url in enumerate(urls, start=1):
        sub_case = {
            **case,
            "case_id": f"{case['case_id']}-{index:02d}",
            "url": url,
            "input": url,
            "expected_content_type": case.get("expected_content_type", "image/"),
        }
        ok = _record(diagnose_case(sub_case, settings)) and ok
    return ok


def _run_schema_check(http_cases):
    case = http_cases.get("schema_cases", [{}])[0]
    sample_fields = {
        "case_id",
        "dimension",
        "source_case_id",
        "source_dimension",
        "target_type",
        "input",
        "url",
        "status_code",
        "resource_ok",
        "response_received",
        "redirected",
        "redirect_count",
        "redirected_to_auth",
        "final_url",
        "content_type",
        "elapsed_ms",
        "error",
        "evidence",
    }
    missing = sorted(set(HTTP_DIAGNOSTIC_FIELDS) - sample_fields)
    result = {
        "stable": not missing,
        "case_id": case.get("case_id", "HTTP-SCHEMA-001"),
        "dimension": case.get("dimension", "http_diagnostics_traceability"),
        "input": "",
        "expected": case.get("expected_state", "http_diagnostic_record_fields_complete"),
        "actual": {"required_fields": HTTP_DIAGNOSTIC_FIELDS, "missing_fields": missing},
    }
    return _record(result)


def main() -> int:
    settings = load_yaml("config/settings.yaml")
    http_cases = load_yaml("data/http_diagnostics_data.yaml")
    HTTP_DIAGNOSTIC_RECORDS.clear()

    ok = True
    ok = _run_route_diagnostics(settings, http_cases) and ok
    ok = _run_trace_final_url_diagnostics(settings, http_cases) and ok
    ok = _run_trace_image_diagnostics(settings, http_cases) and ok
    ok = _run_schema_check(http_cases) and ok

    json_path, csv_path = _report_paths(settings)
    write_http_diagnostics(HTTP_DIAGNOSTIC_RECORDS, json_path, csv_path)
    write_auxiliary_evidence_reports(ROOT_DIR / settings.get("report_dir", "reports"))

    print(f"JSON report: {json_path}")
    print(f"CSV report: {csv_path}")
    print(f"HTML report: {ROOT_DIR / settings.get('report_dir', 'reports') / 'http_diagnostics_report.html'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
