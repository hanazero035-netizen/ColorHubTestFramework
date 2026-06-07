from pathlib import Path
import shutil

import pytest

from base.base_page import BasePage
from utils.config_reader import load_yaml
from utils.driver_factory import get_driver
from utils.result_recorder import (
    TRACE_RECORDS,
    extract_case_meta,
    record_case_result,
    write_csv,
    write_json,
)
from utils.stability_dashboard import (
    write_auxiliary_evidence_reports,
    write_dashboard_report,
    write_module_dashboard_reports,
)
from utils.http_diagnostics import write_auto_http_diagnostics
from utils.browser_state_recorder import (
    BROWSER_STATE_RECORDS,
    collect_browser_state_snapshot,
    record_browser_state_snapshot,
    write_browser_state_snapshots,
)

ROOT_DIR = Path(__file__).resolve().parent


def _relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def _safe_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in name)
    return safe.strip("_") or "screenshot"


def _trace_paths(settings):
    trace_dir = ROOT_DIR / settings.get("trace_dir", "reports/trace")
    json_name = settings.get("trace_json", "trace.json")
    csv_name = settings.get("trace_csv", "trace.csv")
    return trace_dir, trace_dir / json_name, trace_dir / csv_name


def _write_trace_files(settings):
    trace_dir, json_path, csv_path = _trace_paths(settings)
    trace_dir.mkdir(parents=True, exist_ok=True)
    write_json(TRACE_RECORDS, json_path)
    write_csv(TRACE_RECORDS, csv_path)


def _write_dashboard_file(settings):
    report_dir = ROOT_DIR / settings.get("report_dir", "reports")
    output_path = ROOT_DIR / settings.get("dashboard_report", "reports/colorhub_stability_dashboard.html")
    write_auxiliary_evidence_reports(report_dir)
    write_dashboard_report(
        TRACE_RECORDS,
        output_path,
        evidence_links=[
            {
                "href": "colorhub_module_reports_index.html",
                "title": "模块报告索引",
                "desc": "首页、搜索、详情、导航、登录、注册、Trace 分模块报告",
            },
            {
                "href": "http_diagnostics_report.html",
                "title": "HTTP 诊断报告",
                "desc": "失败 final_url 与 failed_images 的状态码、重定向和 Content-Type 复核",
            },
            {
                "href": "failure_analysis_report.html",
                "title": "失败自动研判报告",
                "desc": "结合 final_url、HTTP、浏览器快照和截图元数据给出归因与论文口径",
            },
            {
                "href": "browser_state_snapshots_report.html",
                "title": "浏览器状态快照",
                "desc": "失败时 URL、标题、User-Agent、Cookie、本地存储和窗口状态",
            },
            {
                "href": "colorhub_stability_report.html",
                "title": "pytest-html 原始报告",
                "desc": "pytest 生成的原始执行详情和异常信息",
            },
        ],
    )
    write_module_dashboard_reports(TRACE_RECORDS, report_dir)


def _write_excel_tables():
    from tools.build_excel_tables import main as write_excel_tables

    write_excel_tables()


def _browser_state_paths(settings):
    state_settings = settings.get("browser_state_snapshot", {})
    json_path = ROOT_DIR / state_settings.get("json_report", "reports/browser_state_snapshots.json")
    csv_path = ROOT_DIR / state_settings.get("csv_report", "reports/browser_state_snapshots.csv")
    return json_path, csv_path


def _write_browser_state_files(settings):
    json_path, csv_path = _browser_state_paths(settings)
    write_browser_state_snapshots(BROWSER_STATE_RECORDS, json_path, csv_path)


def _collect_driver_observation(drv, settings):
    final_url = ""
    page_load_time = None
    failed_images = []

    if not drv:
        return final_url, page_load_time, failed_images

    try:
        final_url = drv.current_url or ""
    except Exception:
        final_url = ""

    try:
        page = BasePage(drv, timeout=int(settings.get("timeout", 12)))
        page_load_time = page.get_page_load_time()
        failed_images = page.get_failed_image_urls()
    except Exception:
        page_load_time = None
        failed_images = []

    return final_url, page_load_time, failed_images


def _save_failure_screenshot(item, report, drv, settings) -> str:
    if not drv or not report.failed:
        return ""

    screenshot_dir = ROOT_DIR / settings.get("screenshot_dir", "reports/screenshots")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    target = screenshot_dir / f"{_safe_filename(item.name)}.png"
    try:
        drv.save_screenshot(str(target))
    except Exception:
        return ""
    return _relative_path(target)


def _set_user_property(item, key, value):
    item.user_properties[:] = [(k, v) for k, v in item.user_properties if k != key]
    item.user_properties.append((key, value))


@pytest.fixture(scope="session")
def settings():
    return load_yaml("config/settings.yaml")


@pytest.fixture(scope="function")
def driver(settings):
    browser = settings.get("browser", "edge")
    headless = bool(settings.get("headless", False))
    driver_path = settings.get("driver_path")
    drv = get_driver(browser=browser, headless=headless, driver_path=driver_path)
    drv.implicitly_wait(int(settings.get("implicitly_wait", 3)))
    try:
        drv.set_page_load_timeout(int(settings.get("page_load_timeout", 30)))
    except Exception:
        pass

    window_size = settings.get("window_size", {})
    if settings.get("window_maximize", True):
        try:
            drv.maximize_window()
        except Exception:
            pass
    elif window_size:
        try:
            drv.set_window_size(int(window_size.get("width", 1366)), int(window_size.get("height", 768)))
        except Exception:
            pass

    yield drv
    user_data_dir = getattr(drv, "_colorhub_user_data_dir", None)
    drv.quit()
    if user_data_dir:
        shutil.rmtree(user_data_dir, ignore_errors=True)


@pytest.fixture
def case_context(request):
    def update(case=None, actual=None, stable=None):
        if case is not None:
            _set_user_property(request.node, "case", case)
            if isinstance(case, dict):
                _set_user_property(request.node, "case_id", case.get("case_id") or case.get("id") or request.node.name)
                _set_user_property(request.node, "dimension", case.get("dimension", "smoke"))
                _set_user_property(
                    request.node,
                    "input",
                    case.get("input", case.get("keyword", case.get("keywords", ""))),
                )
                _set_user_property(
                    request.node,
                    "expected",
                    case.get("expected", case.get("expected_state", "")),
                )
        if actual is not None:
            _set_user_property(request.node, "actual", actual)
        if stable is not None:
            _set_user_property(request.node, "stable", stable)

    return update


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    should_record = report.when == "call" or (report.when == "setup" and report.failed)
    if not should_record:
        return

    drv = item.funcargs.get("driver")
    settings = item.funcargs.get("settings") or load_yaml("config/settings.yaml")
    meta = extract_case_meta(item)

    screenshot_path = _save_failure_screenshot(item, report, drv, settings)
    final_url, page_load_time, failed_images = _collect_driver_observation(drv, settings)
    browser_state = {}

    actual = meta.get("actual") or {}
    if isinstance(actual, dict) and actual.get("failed_images"):
        failed_images = actual.get("failed_images")

    if report.failed and drv and settings.get("browser_state_snapshot", {}).get("enabled", True):
        try:
            browser_state = collect_browser_state_snapshot(drv)
        except Exception as exc:
            browser_state = {"error": f"browser_state_snapshot_failed: {type(exc).__name__}: {exc}"}
        browser_state_record = {
            "case_id": meta.get("case_id", item.name),
            "dimension": meta.get("dimension", "smoke"),
            "nodeid": item.nodeid,
            "result": report.outcome,
            "browser": settings.get("browser", ""),
            "screenshot_path": screenshot_path,
            **browser_state,
        }
        record_browser_state_snapshot(browser_state_record)
        if isinstance(actual, dict):
            actual = dict(actual)
            actual["browser_state"] = browser_state
        else:
            actual = {"value": actual, "browser_state": browser_state}

    if report.failed:
        failure_message = getattr(report, "longreprtext", "") or str(getattr(report, "longrepr", ""))
        if failure_message:
            failure_message = failure_message.strip()
            if isinstance(actual, dict):
                actual = dict(actual)
                actual["failure_message"] = failure_message[:4000]
            else:
                actual = {"value": actual, "failure_message": failure_message[:4000]}

    record_case_result(
        {
            "case_id": meta.get("case_id", item.name),
            "dimension": meta.get("dimension", "smoke"),
            "nodeid": item.nodeid,
            "input": meta.get("input", ""),
            "expected": meta.get("expected", ""),
            "actual": actual,
            "result": report.outcome,
            "duration": round(report.duration, 4),
            "browser": settings.get("browser", ""),
            "final_url": final_url,
            "screenshot_path": screenshot_path,
            "page_load_time": page_load_time,
            "failed_images": failed_images,
        }
    )
    _write_trace_files(settings)
    _write_browser_state_files(settings)


def pytest_sessionfinish(session, exitstatus):
    if getattr(session.config.option, "collectonly", False):
        return

    settings = load_yaml("config/settings.yaml")

    steps = [
        ("trace files", lambda: _write_trace_files(settings)),
        ("browser state files", lambda: _write_browser_state_files(settings)),
        ("http diagnostics", lambda: write_auto_http_diagnostics(TRACE_RECORDS, settings)),
        ("dashboard files", lambda: _write_dashboard_file(settings)),
        ("excel tables", _write_excel_tables),
    ]
    for label, write_step in steps:
        try:
            write_step()
        except Exception as exc:
            print(f"[ColorHub report] failed to write {label}: {type(exc).__name__}: {exc}")
