import csv
import json
import socket
import ssl
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


HTTP_DIAGNOSTIC_FIELDS = [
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
]

HTTP_DIAGNOSTIC_RECORDS = []


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(base_url: str) -> str:
    parts = urlsplit(base_url)
    return urlunsplit((parts.scheme, parts.netloc, "", "", ""))


def resolve_url(base_url: str, target: str) -> str:
    if target.startswith("http://") or target.startswith("https://"):
        return target
    return urljoin(_origin(base_url), target)


def _request_once(url: str, timeout: float, method: str, user_agent: str) -> dict:
    opener = build_opener(_NoRedirectHandler)
    request = Request(
        url,
        method=method,
        headers={
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/*,*/*;q=0.8",
        },
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            headers = dict(response.headers.items())
            return {
                "status_code": response.status,
                "url": url,
                "final_url": response.geturl(),
                "headers": headers,
                "location": headers.get("Location", ""),
                "error": "",
                "response_received": True,
            }
    except HTTPError as exc:
        headers = dict(exc.headers.items()) if exc.headers else {}
        return {
            "status_code": exc.code,
            "url": url,
            "final_url": exc.geturl(),
            "headers": headers,
            "location": headers.get("Location", ""),
            "error": "",
            "response_received": True,
        }
    except (URLError, TimeoutError, socket.timeout, ssl.SSLError, OSError) as exc:
        return {
            "status_code": "",
            "url": url,
            "final_url": url,
            "headers": {},
            "location": "",
            "error": f"{type(exc).__name__}: {exc}",
            "response_received": False,
        }


def probe_url(
    url: str,
    *,
    timeout: float = 8,
    method: str = "GET",
    max_redirects: int = 5,
    user_agent: str = "ColorHubTestFramework HTTP diagnostics",
) -> dict:
    started = time.perf_counter()
    chain = []
    current_url = url
    response = {}

    for _ in range(max_redirects + 1):
        response = _request_once(current_url, timeout, method, user_agent)
        chain.append(
            {
                "url": current_url,
                "status_code": response.get("status_code", ""),
                "location": response.get("location", ""),
                "response_received": response.get("response_received", False),
                "error": response.get("error", ""),
            }
        )
        status_code = response.get("status_code")
        location = response.get("location")
        if not response.get("response_received") or not location or not isinstance(status_code, int):
            break
        if status_code < 300 or status_code >= 400:
            break
        current_url = urljoin(current_url, location)

    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    final_url = response.get("final_url") or current_url
    content_type = response.get("headers", {}).get("Content-Type", "")
    status_code = response.get("status_code", "")
    response_received = bool(response.get("response_received"))
    redirected = len(chain) > 1 or any(
        isinstance(item.get("status_code"), int) and 300 <= item["status_code"] < 400 for item in chain
    )
    redirected_to_auth = "auth/login" in final_url or any("auth/login" in item.get("location", "") for item in chain)

    return {
        "url": url,
        "status_code": status_code,
        "resource_ok": response_received and isinstance(status_code, int) and 200 <= status_code < 400,
        "response_received": response_received,
        "redirected": redirected,
        "redirect_count": max(0, len(chain) - 1),
        "redirected_to_auth": redirected_to_auth,
        "final_url": final_url,
        "content_type": content_type,
        "elapsed_ms": elapsed_ms,
        "error": response.get("error", ""),
        "redirect_chain": chain,
    }


def diagnose_case(case: dict, settings: dict) -> dict:
    http_settings = settings.get("http_diagnostics", {})
    timeout = float(case.get("timeout", http_settings.get("timeout", 8)))
    method = case.get("method", http_settings.get("method", "GET"))
    max_redirects = int(case.get("max_redirects", http_settings.get("max_redirects", 5)))
    user_agent = http_settings.get("user_agent", "ColorHubTestFramework HTTP diagnostics")
    base_url = settings.get("base_url", "https://colorhub.me/recommends")
    target = case.get("url") or case.get("path") or base_url
    url = resolve_url(base_url, target)
    probe = probe_url(url, timeout=timeout, method=method, max_redirects=max_redirects, user_agent=user_agent)
    target_type = case.get("target_type", "page")
    expected_content_type = case.get("expected_content_type", "")

    content_type_ok = True
    if expected_content_type:
        content_type_ok = expected_content_type.lower() in probe.get("content_type", "").lower()

    diagnostic_completed = bool(probe.get("response_received"))
    actual = {
        **probe,
        "target_type": target_type,
        "diagnostic_completed": diagnostic_completed,
        "content_type_ok": content_type_ok,
    }

    # HTTP diagnostics are auxiliary evidence. A reachable 404/302 is still useful evidence,
    # but a network failure cannot support failure attribution.
    stable = diagnostic_completed and content_type_ok
    if case.get("allow_auth_redirect") and probe.get("redirected_to_auth"):
        stable = diagnostic_completed

    return build_result(case, actual, stable)


def build_result(case: dict, actual: dict, stable: bool) -> dict:
    return {
        "stable": bool(stable),
        "case_id": case.get("case_id", ""),
        "dimension": case.get("dimension", "http_diagnostics"),
        "input": case.get("input", case.get("url", case.get("path", ""))),
        "expected": case.get("expected_state", "diagnostic_completed"),
        "actual": actual,
    }


def _json_safe(value):
    try:
        json.dumps(value, ensure_ascii=False)
        return value
    except TypeError:
        return str(value)


def normalize_http_record(result: dict) -> dict:
    actual = result.get("actual", {})
    record = {
        "case_id": result.get("case_id", ""),
        "dimension": result.get("dimension", ""),
        "source_case_id": actual.get("source_case_id", ""),
        "source_dimension": actual.get("source_dimension", ""),
        "target_type": actual.get("target_type", ""),
        "input": result.get("input", ""),
        "url": actual.get("url", ""),
        "status_code": actual.get("status_code", ""),
        "resource_ok": actual.get("resource_ok", ""),
        "response_received": actual.get("response_received", ""),
        "redirected": actual.get("redirected", ""),
        "redirect_count": actual.get("redirect_count", ""),
        "redirected_to_auth": actual.get("redirected_to_auth", ""),
        "final_url": actual.get("final_url", ""),
        "content_type": actual.get("content_type", ""),
        "elapsed_ms": actual.get("elapsed_ms", ""),
        "error": actual.get("error", ""),
        "evidence": {
            "stable": result.get("stable", False),
            "expected": result.get("expected", ""),
            "redirect_chain": actual.get("redirect_chain", []),
            "content_type_ok": actual.get("content_type_ok", ""),
        },
    }
    return {field: _json_safe(record.get(field, "")) for field in HTTP_DIAGNOSTIC_FIELDS}


def record_http_diagnostic(result: dict) -> dict:
    record = normalize_http_record(result)
    HTTP_DIAGNOSTIC_RECORDS.append(record)
    return record


def write_http_diagnostics(records, json_path, csv_path) -> None:
    json_path = Path(json_path)
    csv_path = Path(csv_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    normalized = [normalize_http_record(record) if "actual" in record else record for record in records]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HTTP_DIAGNOSTIC_FIELDS)
        writer.writeheader()
        for record in normalized:
            row = dict(record)
            row["evidence"] = json.dumps(row.get("evidence", ""), ensure_ascii=False)
            writer.writerow(row)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)


def _parse_jsonish(value, default):
    if isinstance(value, (list, dict)):
        return value
    if not value:
        return default
    if not isinstance(value, str):
        return default
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return default
    if isinstance(parsed, str):
        try:
            return json.loads(parsed)
        except json.JSONDecodeError:
            return default
    return parsed


def failed_final_urls_from_records(records, limit: int = 20) -> list[dict]:
    targets = []
    seen = set()
    for record in records:
        if record.get("result") != "failed":
            continue
        url = record.get("final_url", "")
        if not url or url in seen:
            continue
        seen.add(url)
        targets.append(
            {
                "case_id": record.get("case_id", ""),
                "dimension": record.get("dimension", ""),
                "url": url,
            }
        )
        if len(targets) >= limit:
            break
    return targets


def failed_image_urls_from_records(records, limit: int = 20) -> list[dict]:
    targets = []
    seen = set()
    for record in records:
        if record.get("result") != "failed":
            continue
        images = _parse_jsonish(record.get("failed_images", []), [])
        if not isinstance(images, list):
            continue
        for url in images:
            if not url or url in seen:
                continue
            seen.add(url)
            targets.append(
                {
                    "case_id": record.get("case_id", ""),
                    "dimension": record.get("dimension", ""),
                    "url": url,
                }
            )
            if len(targets) >= limit:
                return targets
    return targets


def build_diagnostics_for_trace_records(records, settings: dict) -> list[dict]:
    http_settings = settings.get("http_diagnostics", {})
    max_failed_urls = int(http_settings.get("max_failed_urls", 20))
    max_failed_images = int(http_settings.get("max_failed_images", 20))
    results = []

    for index, target in enumerate(failed_final_urls_from_records(records, max_failed_urls), start=1):
        case = {
            "case_id": f"HTTP-AUTO-URL-{index:03d}",
            "dimension": "http_auto_failed_url_recheck",
            "target_type": "trace_final_url",
            "url": target["url"],
            "input": target["url"],
            "expected_state": "failed_final_url_rechecked",
            "allow_auth_redirect": True,
        }
        result = diagnose_case(case, settings)
        result["actual"]["source_case_id"] = target["case_id"]
        result["actual"]["source_dimension"] = target["dimension"]
        results.append(result)

    for index, target in enumerate(failed_image_urls_from_records(records, max_failed_images), start=1):
        case = {
            "case_id": f"HTTP-AUTO-IMG-{index:03d}",
            "dimension": "http_auto_failed_image_recheck",
            "target_type": "image",
            "url": target["url"],
            "input": target["url"],
            "expected_state": "failed_image_url_rechecked",
            "expected_content_type": "image/",
        }
        result = diagnose_case(case, settings)
        result["actual"]["source_case_id"] = target["case_id"]
        result["actual"]["source_dimension"] = target["dimension"]
        results.append(result)

    return results


def write_auto_http_diagnostics(records, settings: dict) -> list[dict]:
    if not settings.get("http_diagnostics", {}).get("enabled", True):
        return []
    http_settings = settings.get("http_diagnostics", {})
    json_path = http_settings.get("json_report", "reports/http_diagnostics.json")
    csv_path = http_settings.get("csv_report", "reports/http_diagnostics.csv")
    auto_results = build_diagnostics_for_trace_records(records, settings)
    results = list(HTTP_DIAGNOSTIC_RECORDS) + auto_results
    write_http_diagnostics(results, json_path, csv_path)
    return results


def read_failed_final_urls(trace_csv: Path, limit: int = 5) -> list[str]:
    if not trace_csv.exists():
        return []
    urls = []
    with trace_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("result") != "failed":
                continue
            url = row.get("final_url", "")
            if url and url not in urls:
                urls.append(url)
            if len(urls) >= limit:
                break
    return urls


def read_failed_image_urls(trace_csv: Path, limit: int = 5) -> list[str]:
    if not trace_csv.exists():
        return []
    urls = []
    with trace_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            raw = row.get("failed_images", "")
            try:
                images = json.loads(raw)
            except (TypeError, json.JSONDecodeError):
                images = []
            if isinstance(images, str):
                try:
                    images = json.loads(images)
                except json.JSONDecodeError:
                    images = []
            for url in images if isinstance(images, list) else []:
                if url and url not in urls:
                    urls.append(url)
                if len(urls) >= limit:
                    return urls
    return urls
