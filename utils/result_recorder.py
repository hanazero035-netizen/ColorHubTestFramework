import csv
import json
from pathlib import Path


TRACE_FIELDS = [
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
]

TRACE_RECORDS = []


def _json_safe(value):
    try:
        json.dumps(value, ensure_ascii=False)
        return value
    except TypeError:
        return str(value)


def _props_dict(item):
    props = {}
    for key, value in getattr(item, "user_properties", []):
        props[key] = value
    return props


def extract_case_meta(item) -> dict:
    props = _props_dict(item)
    case = props.get("case")

    if not case and hasattr(item, "callspec"):
        params = getattr(item.callspec, "params", {})
        case = params.get("case")

    if not isinstance(case, dict):
        case = {}

    case_input = (
        props.get("input")
        if "input" in props
        else case.get("input", case.get("keyword", case.get("keywords", "")))
    )

    return {
        "case_id": props.get("case_id") or case.get("case_id") or case.get("id") or item.name,
        "dimension": props.get("dimension") or case.get("dimension") or "smoke",
        "input": case_input,
        "expected": props.get("expected") if "expected" in props else case.get("expected", case.get("expected_state", "")),
        "actual": props.get("actual", {}),
    }


def normalize_record(record: dict) -> dict:
    normalized = {}
    for field in TRACE_FIELDS:
        value = record.get(field, "")
        if field in {"input", "expected", "actual", "failed_images"}:
            value = _json_safe(value)
        normalized[field] = value
    return normalized


def record_case_result(record: dict) -> dict:
    normalized = normalize_record(record)
    TRACE_RECORDS.append(normalized)
    return normalized


def write_json(records, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([normalize_record(record) for record in records], f, ensure_ascii=False, indent=2)


def write_csv(records, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=TRACE_FIELDS)
        writer.writeheader()
        for record in records:
            row = normalize_record(record)
            for field in ("input", "expected", "actual", "failed_images"):
                row[field] = json.dumps(row.get(field, ""), ensure_ascii=False)
            writer.writerow(row)
