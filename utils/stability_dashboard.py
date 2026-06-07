# -*- coding: utf-8 -*-
import argparse
import csv
import html
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from utils.failure_analyzer import (
    analysis_by_case,
    analyze_failures,
    category_counts,
    load_csv_records,
    write_failure_analysis_reports,
)


REPORT_FIELDS = [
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


DIMENSION_LABELS = {
    "auth_entry_stability": "登录入口稳定性",
    "auth_page_stability": "登录认证页稳定性",
    "auth_page_tolerance": "登录认证页容错",
    "auth_form_stability": "登录认证页稳定性",
    "auth_form_tolerance": "登录认证页容错",
    "detail_content_stability": "详情内容稳定性",
    "home_load_stability": "首页加载稳定性",
    "image_lazy_load": "图片懒加载稳定性",
    "recommend_render_stability": "推荐流渲染稳定性",
    "route_back_stability": "路由返回稳定性",
    "route_forward_stability": "路由前进稳定性",
    "route_jump_stability": "路由跳转稳定性",
    "route_load_stability": "路由加载稳定性",
    "register_entry_stability": "注册入口稳定性",
    "register_auth_page_stability": "注册认证页稳定性",
    "register_auth_page_tolerance": "注册认证页容错",
    "register_form_stability": "注册认证页稳定性",
    "register_form_tolerance": "注册认证页容错",
    "search_async_refresh": "搜索异步刷新",
    "search_async_stability": "搜索异步稳定性",
    "search_input_tolerance": "搜索输入容错",
    "search_repeat_stability": "重复搜索稳定性",
    "traceability": "结果可追溯性",
    "window_policy_traceability": "窗口策略可追溯",
}


DIMENSION_ALIASES = {
    "auth_form_stability": "auth_page_stability",
    "auth_form_tolerance": "auth_page_tolerance",
    "register_form_stability": "register_auth_page_stability",
    "register_form_tolerance": "register_auth_page_tolerance",
}


NODEID_ALIASES = {
    "test_auth_form_stability.py": "test_auth_entry_stability.py",
    "test_register_form_stability.py": "test_register_entry_stability.py",
    "test_login_form_load_stability": "test_login_unified_auth_page_load_stability",
    "test_login_form_input_stability": "test_login_auth_options_traceability",
    "test_login_empty_submit_stability": "test_login_third_party_auth_state_stability",
    "test_login_invalid_submit_stability": "test_login_local_submit_skipped_stability",
    "test_register_form_load_stability": "test_register_unified_auth_page_load_stability",
    "test_register_form_input_stability": "test_register_auth_options_traceability",
    "test_register_empty_submit_stability": "test_register_third_party_auth_state_stability",
    "test_register_invalid_format_stability": "test_register_local_submit_skipped_stability",
}


def _normalize_dimension(dimension: str) -> str:
    return DIMENSION_ALIASES.get(dimension or "", dimension or "unknown")


def _display_nodeid(nodeid: str) -> str:
    text = nodeid or ""
    for old, new in NODEID_ALIASES.items():
        text = text.replace(old, new)
    return text


MODULE_REPORTS = [
    {
        "key": "home",
        "title": "ColorHub 首页稳定性测试报告",
        "filename": "colorhub_home_dashboard.html",
        "node_keyword": "test_home_stability.py",
    },
    {
        "key": "search",
        "title": "ColorHub 搜索稳定性测试报告",
        "filename": "colorhub_search_dashboard.html",
        "node_keyword": "test_search_stability.py",
    },
    {
        "key": "detail",
        "title": "ColorHub 详情页稳定性测试报告",
        "filename": "colorhub_detail_dashboard.html",
        "node_keyword": "test_detail_stability.py",
    },
    {
        "key": "nav",
        "title": "ColorHub 导航路由稳定性测试报告",
        "filename": "colorhub_nav_dashboard.html",
        "node_keyword": "test_nav_route_stability.py",
    },
    {
        "key": "auth",
        "title": "ColorHub 登录认证入口稳定性测试报告",
        "filename": "colorhub_auth_dashboard.html",
        "node_keyword": ["test_auth_entry_stability.py", "test_auth_form_stability.py"],
    },
    {
        "key": "register",
        "title": "ColorHub 注册认证入口稳定性测试报告",
        "filename": "colorhub_register_dashboard.html",
        "node_keyword": ["test_register_entry_stability.py", "test_register_form_stability.py"],
    },
    {
        "key": "traceability",
        "title": "ColorHub Trace 可追溯性测试报告",
        "filename": "colorhub_traceability_dashboard.html",
        "node_keyword": "test_traceability.py",
    },
]


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _json_parse(value):
    if isinstance(value, (dict, list)):
        return value
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    try:
        return json.loads(text)
    except Exception:
        return text


def _compact_json(value, limit: int = 900) -> str:
    parsed = _json_parse(value)
    if parsed == "":
        return ""
    try:
        text = json.dumps(parsed, ensure_ascii=False, indent=2)
    except TypeError:
        text = str(parsed)
    if len(text) > limit:
        return text[:limit] + "\n..."
    return text


def _duration_seconds(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _load_time_ms(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _result_class(result: str) -> str:
    result = (result or "").lower()
    if result == "passed":
        return "passed"
    if result == "failed":
        return "failed"
    if result == "skipped":
        return "skipped"
    return "other"


def _dimension_label(dimension: str) -> str:
    normalized = _normalize_dimension(dimension)
    return DIMENSION_LABELS.get(normalized, normalized or "未分类")


def _report_link(path: str) -> str:
    normalized = (path or "").replace("\\", "/")
    if normalized.startswith("reports/"):
        return normalized[len("reports/"):]
    return normalized


def _input_text(value) -> str:
    parsed = _json_parse(value)
    if isinstance(parsed, list):
        return " -> ".join(str(item) for item in parsed)
    if isinstance(parsed, dict):
        return json.dumps(parsed, ensure_ascii=False)
    return str(parsed or "")


def _failed_images_count(record: dict) -> int:
    images = _json_parse(record.get("failed_images"))
    if isinstance(images, list):
        return len([image for image in images if image])
    return 0


def _classify_failure(record: dict) -> str:
    if (record.get("result") or "").lower() != "failed":
        return "通过"

    final_url = (record.get("final_url") or "").lower()
    dimension = record.get("dimension") or ""
    failed_images = _failed_images_count(record)
    actual_text = _compact_json(record.get("actual"), limit=1200).lower()

    if "auth/login" in final_url:
        return "被重定向到登录页"
    if failed_images > 0 or "failed_images" in actual_text:
        return "图片资源加载失败"
    if "route_back" in dimension or "back_failed" in actual_text:
        return "返回/历史路由恢复失败"
    if "result_count" in actual_text and '"result_count": 0' in actual_text:
        return "结果区为空/未渲染或被广告遮挡"
    if "detail_not_loaded" in actual_text:
        return "详情页未稳定加载"
    return "其他稳定性断言未满足"


def _analysis_for(record: dict, analysis_map: dict | None) -> dict:
    if not analysis_map:
        return {}
    return analysis_map.get(record.get("case_id") or "", {})


def _failure_category(record: dict, analysis_map: dict | None = None) -> str:
    analysis = _analysis_for(record, analysis_map)
    return analysis.get("category") or _classify_failure(record)


def _failure_confidence(record: dict, analysis_map: dict | None = None) -> str:
    analysis = _analysis_for(record, analysis_map)
    return analysis.get("confidence", "")


def _analysis_details_html(record: dict, analysis_map: dict | None = None) -> str:
    analysis = _analysis_for(record, analysis_map)
    if not analysis:
        return "<span class='muted'>无自动研判详情</span>"
    items = [
        ("URL", analysis.get("final_url_evidence")),
        ("HTTP", analysis.get("http_evidence")),
        ("网络", analysis.get("network_evidence")),
        ("截图", analysis.get("screenshot_evidence")),
        ("浏览器", analysis.get("browser_evidence")),
        ("actual", analysis.get("actual_evidence")),
        ("结论", analysis.get("conclusion")),
        ("论文口径", analysis.get("paper_wording")),
    ]
    rows = "".join(
        f"<dt>{_escape(label)}</dt><dd>{_escape(value)}</dd>"
        for label, value in items
        if value
    )
    return f"<dl class='analysis-list'>{rows}</dl>"


def load_trace_csv(path) -> list[dict]:
    path = Path(path)
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(row) for row in reader]


def _records_summary(records: list[dict]) -> dict:
    total = len(records)
    result_counts = Counter((record.get("result") or "unknown").lower() for record in records)
    durations = [_duration_seconds(record.get("duration")) for record in records]
    load_times = [
        value
        for value in (_load_time_ms(record.get("page_load_time")) for record in records)
        if value is not None
    ]
    failed_images = sum(_failed_images_count(record) for record in records)
    pass_rate = (result_counts.get("passed", 0) / total * 100) if total else 0
    return {
        "total": total,
        "passed": result_counts.get("passed", 0),
        "failed": result_counts.get("failed", 0),
        "skipped": result_counts.get("skipped", 0),
        "pass_rate": pass_rate,
        "duration_total": sum(durations),
        "duration_avg": (sum(durations) / total) if total else 0,
        "load_avg": (sum(load_times) / len(load_times)) if load_times else 0,
        "failed_images": failed_images,
        "browser": next((record.get("browser") for record in records if record.get("browser")), ""),
    }


def _dimension_rows(records: list[dict]) -> str:
    grouped = defaultdict(list)
    for record in records:
        grouped[_normalize_dimension(record.get("dimension") or "unknown")].append(record)

    rows = []
    for dimension, items in sorted(grouped.items()):
        total = len(items)
        passed = len([item for item in items if (item.get("result") or "").lower() == "passed"])
        failed = len([item for item in items if (item.get("result") or "").lower() == "failed"])
        avg_duration = sum(_duration_seconds(item.get("duration")) for item in items) / total
        rate = passed / total * 100 if total else 0
        rows.append(
            "<tr>"
            f"<td>{_escape(_dimension_label(dimension))}</td>"
            f"<td>{_escape(dimension)}</td>"
            f"<td>{total}</td>"
            f"<td class='ok'>{passed}</td>"
            f"<td class='bad'>{failed}</td>"
            f"<td>{rate:.1f}%</td>"
            f"<td>{avg_duration:.2f}s</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _failure_rows(records: list[dict], analysis_map: dict | None = None) -> str:
    rows = []
    for record in records:
        if (record.get("result") or "").lower() != "failed":
            continue
        screenshot = record.get("screenshot_path") or ""
        screenshot_link = (
            f"<a href='{_escape(_report_link(screenshot))}'>截图</a>"
            if screenshot
            else "<span class='muted'>无截图</span>"
        )
        rows.append(
            "<tr>"
            f"<td><span class='status failed'>Failed</span></td>"
            f"<td><strong>{_escape(record.get('case_id'))}</strong><br><span class='muted'>{_escape(_dimension_label(record.get('dimension')))}</span></td>"
            f"<td class='text-cell'>{_escape(_input_text(record.get('input')))}</td>"
            f"<td>{_escape(_failure_category(record, analysis_map))}<br><span class='muted'>置信度：{_escape(_failure_confidence(record, analysis_map) or '未计算')}</span></td>"
            f"<td class='url-cell'><a href='{_escape(record.get('final_url'))}'>{_escape(record.get('final_url'))}</a></td>"
            f"<td class='nowrap-cell'>{screenshot_link}</td>"
            f"<td><details open><summary>自动研判</summary>{_analysis_details_html(record, analysis_map)}</details><details><summary>actual</summary><pre>{_escape(_compact_json(record.get('actual')))}</pre></details></td>"
            "</tr>"
        )
    return "\n".join(rows)


def _case_rows(records: list[dict]) -> str:
    rows = []
    for record in records:
        result_class = _result_class(record.get("result"))
        screenshot = record.get("screenshot_path") or ""
        screenshot_link = f"<a href='{_escape(_report_link(screenshot))}'>截图</a>" if screenshot else ""
        rows.append(
            "<tr>"
            f"<td><span class='status {result_class}'>{_escape(record.get('result'))}</span></td>"
            f"<td><strong>{_escape(record.get('case_id'))}</strong><br><span class='muted'>{_escape(_display_nodeid(record.get('nodeid')))}</span></td>"
            f"<td>{_escape(_dimension_label(record.get('dimension')))}</td>"
            f"<td class='text-cell'>{_escape(_input_text(record.get('input')))}</td>"
            f"<td class='nowrap-cell'>{_duration_seconds(record.get('duration')):.2f}s</td>"
            f"<td class='nowrap-cell'>{_escape(record.get('page_load_time'))} ms</td>"
            f"<td class='url-cell'>{_escape(record.get('final_url'))}</td>"
            f"<td class='nowrap-cell'>{screenshot_link}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _failure_reason_rows(records: list[dict], analyses: list[dict] | None = None) -> str:
    failed = [record for record in records if (record.get("result") or "").lower() == "failed"]
    if analyses is not None:
        counts = category_counts(analyses)
    else:
        counts = Counter(_classify_failure(record) for record in failed)
    rows = []
    for reason, count in counts.most_common():
        rows.append(f"<tr><td>{_escape(reason)}</td><td>{count}</td></tr>")
    return "\n".join(rows) if rows else "<tr><td>无失败</td><td>0</td></tr>"


def _analysis_summary_rows(analyses: list[dict]) -> str:
    if not analyses:
        return "<tr><td colspan='4' class='empty'>本次运行没有失败研判记录</td></tr>"
    rows = []
    for item in analyses:
        rows.append(
            "<tr>"
            f"<td><strong>{_escape(item.get('case_id'))}</strong><br><span class='muted'>{_escape(item.get('dimension'))}</span></td>"
            f"<td>{_escape(item.get('category'))}<br><span class='muted'>置信度：{_escape(item.get('confidence'))}</span></td>"
            f"<td>{_escape(item.get('conclusion'))}</td>"
            f"<td>{_escape(item.get('paper_wording'))}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _evidence_links_html(links: list[dict] | None) -> str:
    if not links:
        return ""
    items = []
    for link in links:
        items.append(
            "<a class='evidence-link' href='{href}'>"
            "<span class='evidence-title'>{title}</span>"
            "<span class='evidence-desc'>{desc}</span>"
            "</a>".format(
                href=_escape(link.get("href", "")),
                title=_escape(link.get("title", "")),
                desc=_escape(link.get("desc", "")),
            )
        )
    return f"""
    <section class="evidence">
      <h2>证据报告入口</h2>
      <div class="evidence-grid">{''.join(items)}</div>
    </section>
"""


def _default_evidence_links() -> list[dict]:
    return [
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
            "desc": "结合 final_url、HTTP、网络证据、浏览器快照和截图元数据给出归因与论文口径",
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
    ]


def build_dashboard_html(
    records: list[dict],
    title: str = "ColorHub 稳定性测试报告",
    evidence_links: list[dict] | None = None,
    failure_analyses: list[dict] | None = None,
) -> str:
    summary = _records_summary(records)
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    failure_analyses = failure_analyses or []
    failure_analysis_map = analysis_by_case(failure_analyses)
    failure_table = _failure_rows(records, failure_analysis_map) or (
        "<tr><td colspan='7' class='empty'>本次运行没有失败用例</td></tr>"
    )
    pass_rate_style = min(max(summary["pass_rate"], 0), 100)

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(title)}</title>
  <style>
    :root {{
      --bg: #f6f7f9;
      --panel: #ffffff;
      --ink: #172033;
      --muted: #697386;
      --line: #dfe3ea;
      --ok: #168a50;
      --bad: #c73535;
      --warn: #a76500;
      --info: #246a92;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font: 14px/1.5 "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
    }}
    header {{
      background: #172033;
      color: #fff;
      padding: 28px 36px;
      border-bottom: 4px solid #2f9f73;
    }}
    header h1 {{ margin: 0 0 8px; font-size: 28px; font-weight: 700; }}
    header p {{ margin: 0; color: #c8d0dd; }}
    main {{ max-width: 1480px; margin: 0 auto; padding: 24px 32px 48px; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(6, minmax(150px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      min-height: 92px;
    }}
    .card .label {{ color: var(--muted); font-size: 13px; }}
    .card .value {{ margin-top: 8px; font-size: 26px; font-weight: 700; }}
    .card .note {{ margin-top: 4px; color: var(--muted); font-size: 12px; line-height: 1.35; }}
    .ok {{ color: var(--ok); }}
    .bad {{ color: var(--bad); }}
    .warn {{ color: var(--warn); }}
    .info {{ color: var(--info); }}
    section {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      margin-top: 16px;
      overflow: hidden;
    }}
    section h2 {{
      margin: 0;
      padding: 14px 16px;
      font-size: 18px;
      border-bottom: 1px solid var(--line);
      background: #fbfcfd;
    }}
    .bar {{
      height: 12px;
      background: #e8ebf0;
      border-radius: 999px;
      overflow: hidden;
      margin-top: 12px;
    }}
    .bar span {{ display: block; height: 100%; background: #2f9f73; width: {pass_rate_style:.2f}%; }}
    table {{
      width: 100%;
      border-collapse: collapse;
    }}
    .table-wrap {{
      width: 100%;
      overflow-x: auto;
    }}
    .table-wrap table {{
      min-width: 980px;
    }}
    .wide-table {{
      min-width: 1600px;
      table-layout: fixed;
    }}
    .wide-table th:nth-child(1) {{ width: 8%; }}
    .wide-table th:nth-child(2) {{ width: 16%; }}
    .wide-table th:nth-child(3) {{ width: 10%; }}
    .wide-table th:nth-child(4) {{ width: 10%; }}
    .wide-table th:nth-child(5) {{ width: 28%; }}
    .wide-table th:nth-child(6) {{ width: 7%; }}
    .wide-table th:nth-child(7) {{ width: 21%; }}
    .analysis-table {{
      min-width: 1300px;
      table-layout: fixed;
    }}
    .analysis-table th:nth-child(1) {{ width: 18%; }}
    .analysis-table th:nth-child(2) {{ width: 20%; }}
    .analysis-table th:nth-child(3) {{ width: 30%; }}
    .analysis-table th:nth-child(4) {{ width: 32%; }}
    .case-table {{
      min-width: 1700px;
      table-layout: fixed;
    }}
    .case-table th:nth-child(1) {{ width: 7%; }}
    .case-table th:nth-child(2) {{ width: 23%; }}
    .case-table th:nth-child(3) {{ width: 14%; }}
    .case-table th:nth-child(4) {{ width: 12%; }}
    .case-table th:nth-child(5) {{ width: 7%; }}
    .case-table th:nth-child(6) {{ width: 8%; }}
    .case-table th:nth-child(7) {{ width: 24%; }}
    .case-table th:nth-child(8) {{ width: 5%; }}
    .url-cell,
    .text-cell {{
      overflow-wrap: anywhere;
      word-break: break-word;
    }}
    .nowrap-cell {{
      white-space: nowrap;
    }}
    th, td {{
      padding: 10px 12px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
      overflow-wrap: anywhere;
      word-break: break-word;
    }}
    th {{
      background: #fbfcfd;
      color: #4d596b;
      font-weight: 700;
      white-space: nowrap;
    }}
    tr:hover td {{ background: #fafafa; }}
    a {{ color: #1d5f8f; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .status {{
      display: inline-block;
      min-width: 64px;
      padding: 3px 8px;
      border-radius: 999px;
      font-weight: 700;
      text-align: center;
      font-size: 12px;
    }}
    .status.passed {{ color: #0f6b3d; background: #e5f5ed; }}
    .status.failed {{ color: #9c2323; background: #fdeaea; }}
    .status.skipped {{ color: #7a5200; background: #fff2cf; }}
    .status.other {{ color: #37516b; background: #e9f1f7; }}
    .muted {{ color: var(--muted); font-size: 12px; }}
    .analysis-list {{
      display: grid;
      grid-template-columns: 72px minmax(0, 1fr);
      gap: 5px 8px;
      margin: 8px 0 0;
    }}
    .analysis-list dt {{
      color: var(--muted);
      font-weight: 700;
    }}
    .analysis-list dd {{
      margin: 0;
      overflow-wrap: anywhere;
      word-break: break-word;
    }}
    pre {{
      max-width: 620px;
      max-height: 260px;
      overflow: auto;
      margin: 8px 0 0;
      padding: 10px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #f7f8fa;
      white-space: pre-wrap;
      word-break: break-word;
    }}
    .empty {{ color: var(--muted); text-align: center; padding: 24px; }}
    .evidence-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(180px, 1fr));
      gap: 12px;
      padding: 16px;
    }}
    .evidence-link {{
      display: block;
      min-height: 92px;
      padding: 14px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--ink);
    }}
    .evidence-link:hover {{
      text-decoration: none;
      border-color: #2f9f73;
      box-shadow: 0 3px 10px rgba(23, 32, 51, 0.08);
    }}
    .evidence-title {{
      display: block;
      font-weight: 700;
      font-size: 15px;
      margin-bottom: 8px;
    }}
    .evidence-desc {{
      display: block;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.45;
    }}
    @media (max-width: 1100px) {{
      .grid {{ grid-template-columns: repeat(2, minmax(150px, 1fr)); }}
      .evidence-grid {{ grid-template-columns: repeat(2, minmax(180px, 1fr)); }}
      main {{ padding: 18px; }}
      table {{ font-size: 13px; }}
      .wide-table, .case-table, .analysis-table {{ min-width: 1180px; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{_escape(title)}</h1>
    <p>生成时间：{_escape(generated)} · 浏览器：{_escape(summary["browser"] or "unknown")} · 数据来源：reports/trace/trace.csv</p>
  </header>
  <main>
    <div class="grid">
      <div class="card"><div class="label">总用例数</div><div class="value">{summary["total"]}</div></div>
      <div class="card"><div class="label">通过</div><div class="value ok">{summary["passed"]}</div></div>
      <div class="card"><div class="label">失败</div><div class="value bad">{summary["failed"]}</div></div>
      <div class="card"><div class="label">通过率</div><div class="value info">{summary["pass_rate"]:.1f}%</div><div class="bar"><span></span></div></div>
      <div class="card"><div class="label">总耗时</div><div class="value">{summary["duration_total"]:.1f}s</div></div>
      <div class="card"><div class="label">图片资源异常数</div><div class="value warn">{summary["failed_images"]}</div><div class="note">failed_images URL 数，不是失败截图数</div></div>
    </div>

    {_evidence_links_html(evidence_links)}

    <section>
      <h2>测试维度统计</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>测试维度</th><th>dimension</th><th>总数</th><th>通过</th><th>失败</th><th>通过率</th><th>平均耗时</th></tr></thead>
          <tbody>{_dimension_rows(records)}</tbody>
        </table>
      </div>
    </section>

    <section>
      <h2>失败原因归类</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>失败类型</th><th>数量</th></tr></thead>
          <tbody>{_failure_reason_rows(records, failure_analyses)}</tbody>
        </table>
      </div>
    </section>

    <section>
      <h2>失败自动研判摘要</h2>
      <div class="table-wrap">
        <table class="analysis-table">
          <thead><tr><th>用例</th><th>自动研判</th><th>证据结论</th><th>论文建议口径</th></tr></thead>
          <tbody>{_analysis_summary_rows(failure_analyses)}</tbody>
        </table>
      </div>
    </section>

    <section>
      <h2>失败用例详情</h2>
      <div class="table-wrap">
        <table class="wide-table">
          <thead><tr><th>结果</th><th>用例</th><th>输入</th><th>归因</th><th>最终 URL</th><th>截图</th><th>actual</th></tr></thead>
          <tbody>{failure_table}</tbody>
        </table>
      </div>
    </section>

    <section>
      <h2>全部用例明细</h2>
      <div class="table-wrap">
        <table class="case-table">
          <thead><tr><th>结果</th><th>用例</th><th>测试维度</th><th>输入</th><th>耗时</th><th>页面加载</th><th>最终 URL</th><th>证据</th></tr></thead>
          <tbody>{_case_rows(records)}</tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""


def _load_csv_if_exists(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def _bool_count(records: list[dict], field: str) -> int:
    return len([record for record in records if str(record.get(field, "")).lower() == "true"])


def _http_rows(records: list[dict]) -> str:
    rows = []
    for record in records:
        status = str(record.get("status_code", ""))
        status_class = "ok" if status.startswith(("2", "3")) else "bad"
        source = record.get("source_case_id") or ""
        if record.get("source_dimension"):
            source = f"{source}\n{record.get('source_dimension')}" if source else record.get("source_dimension")
        rows.append(
            "<tr>"
            f"<td><strong>{_escape(record.get('case_id'))}</strong><br><span class='muted'>{_escape(_normalize_dimension(record.get('dimension')))}</span></td>"
            f"<td>{_escape(source).replace(chr(10), '<br>')}</td>"
            f"<td>{_escape(record.get('target_type'))}</td>"
            f"<td><a href='{_escape(record.get('url'))}'>{_escape(record.get('url'))}</a></td>"
            f"<td class='{status_class}'>{_escape(status)}</td>"
            f"<td>{_escape(record.get('redirected'))}</td>"
            f"<td>{_escape(record.get('redirected_to_auth'))}</td>"
            f"<td><a href='{_escape(record.get('final_url'))}'>{_escape(record.get('final_url'))}</a></td>"
            f"<td>{_escape(record.get('content_type'))}</td>"
            f"<td>{_escape(record.get('elapsed_ms'))} ms</td>"
            f"<td><details><summary>evidence</summary><pre>{_escape(_compact_json(record.get('evidence'), limit=1200))}</pre></details></td>"
            "</tr>"
        )
    return "\n".join(rows) if rows else "<tr><td colspan='11' class='empty'>暂无 HTTP 诊断记录</td></tr>"


def _browser_state_rows(records: list[dict]) -> str:
    rows = []
    for record in records:
        screenshot = record.get("screenshot_path") or ""
        screenshot_link = f"<a href='{_escape(_report_link(screenshot))}'>截图</a>" if screenshot else ""
        overlay = (
            f"iframe={_escape(record.get('iframe_count'))}<br>"
            f"ad={_escape(record.get('ad_iframe_count'))}<br>"
            f"overlay={_escape(record.get('fixed_overlay_count'))}<br>"
            f"modal={_escape(record.get('modal_count'))}"
        )
        rows.append(
            "<tr>"
            f"<td><strong>{_escape(record.get('case_id'))}</strong><br><span class='muted'>{_escape(_normalize_dimension(record.get('dimension')))}</span></td>"
            f"<td class='url-cell'>{_escape(record.get('current_url'))}</td>"
            f"<td class='title-cell'>{_escape(record.get('title'))}</td>"
            f"<td class='title-cell'>{overlay}<br><span class='muted'>{_escape(record.get('url_hash'))}</span></td>"
            f"<td class='title-cell'>{_escape(record.get('top_center_element'))}</td>"
            f"<td class='metric-cell'>{_escape(record.get('navigator_webdriver'))}</td>"
            f"<td class='metric-cell'>{_escape(record.get('cookie_count'))}</td>"
            f"<td class='metric-cell'>{_escape(record.get('local_storage_key_count'))}</td>"
            f"<td class='metric-cell'>{_escape(record.get('session_storage_key_count'))}</td>"
            f"<td class='metric-cell'>{_escape(record.get('window_width'))} x {_escape(record.get('window_height'))}</td>"
            f"<td class='shot-cell'>{screenshot_link}</td>"
            "</tr>"
        )
    return "\n".join(rows) if rows else "<tr><td colspan='11' class='empty'>本次运行没有失败浏览器状态快照</td></tr>"


def _base_report_html(title: str, subtitle: str, cards: list[dict], body_html: str) -> str:
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    card_html = "".join(
        f"<div class='card'><div class='label'>{_escape(card['label'])}</div><div class='value {card.get('class', '')}'>{_escape(card['value'])}</div></div>"
        for card in cards
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(title)}</title>
  <style>
    :root {{ --bg:#f6f7f9; --panel:#fff; --ink:#172033; --muted:#697386; --line:#dfe3ea; --ok:#168a50; --bad:#c73535; --warn:#a76500; --info:#246a92; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; background:var(--bg); color:var(--ink); font:14px/1.5 "Microsoft YaHei","Segoe UI",Arial,sans-serif; }}
    header {{ background:#172033; color:#fff; padding:28px 36px; border-bottom:4px solid #2f9f73; }}
    header h1 {{ margin:0 0 8px; font-size:28px; font-weight:700; }}
    header p {{ margin:0; color:#c8d0dd; }}
    main {{ max-width:1480px; margin:0 auto; padding:24px 32px 48px; }}
    .grid {{ display:grid; grid-template-columns:repeat(4,minmax(160px,1fr)); gap:14px; margin-bottom:18px; }}
    .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px; min-height:92px; }}
    .card .label {{ color:var(--muted); font-size:13px; }}
    .card .value {{ margin-top:8px; font-size:26px; font-weight:700; }}
    section {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; margin-top:16px; overflow:hidden; }}
    section h2 {{ margin:0; padding:14px 16px; font-size:18px; border-bottom:1px solid var(--line); background:#fbfcfd; }}
    table {{ width:100%; border-collapse:collapse; }}
    .table-wrap {{ width:100%; overflow-x:auto; }}
    .table-wrap table {{ min-width:980px; }}
    .wide-table {{ min-width:1500px; table-layout:fixed; }}
    .wide-table th:nth-child(1) {{ width:12%; }}
    .wide-table th:nth-child(2) {{ width:12%; }}
    .wide-table th:nth-child(3) {{ width:8%; }}
    .wide-table th:nth-child(4) {{ width:22%; }}
    .wide-table th:nth-child(5) {{ width:7%; }}
    .wide-table th:nth-child(6) {{ width:7%; }}
    .wide-table th:nth-child(7) {{ width:7%; }}
    .wide-table th:nth-child(8) {{ width:18%; }}
    .wide-table th:nth-child(9) {{ width:9%; }}
    .wide-table th:nth-child(10) {{ width:6%; }}
    .wide-table th:nth-child(11) {{ width:12%; }}
    th,td {{ padding:10px 12px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
    th {{ background:#fbfcfd; color:#4d596b; font-weight:700; white-space:nowrap; }}
    td {{ overflow-wrap:anywhere; word-break:break-word; }}
    .table-wrap {{ width:100%; overflow-x:auto; }}
    .browser-state-table {{ table-layout:fixed; min-width:1500px; }}
    .browser-state-table th:nth-child(1) {{ width:11%; }}
    .browser-state-table th:nth-child(2) {{ width:24%; }}
    .browser-state-table th:nth-child(3) {{ width:18%; }}
    .browser-state-table th:nth-child(4) {{ width:10%; }}
    .browser-state-table th:nth-child(5) {{ width:15%; }}
    .browser-state-table th:nth-child(6) {{ width:6%; }}
    .browser-state-table th:nth-child(7),
    .browser-state-table th:nth-child(8),
    .browser-state-table th:nth-child(9) {{ width:6%; }}
    .browser-state-table th:nth-child(10) {{ width:7%; }}
    .browser-state-table th:nth-child(11) {{ width:5%; }}
    .browser-state-table .url-cell,
    .browser-state-table .title-cell {{ line-height:1.45; overflow-wrap:anywhere; word-break:break-word; }}
    .browser-state-table .metric-cell,
    .browser-state-table .shot-cell {{ text-align:center; white-space:nowrap; }}
    a {{ color:#1d5f8f; text-decoration:none; }}
    a:hover {{ text-decoration:underline; }}
    .ok {{ color:var(--ok); }}
    .bad {{ color:var(--bad); }}
    .warn {{ color:var(--warn); }}
    .info {{ color:var(--info); }}
    .muted {{ color:var(--muted); font-size:12px; }}
    .empty {{ color:var(--muted); text-align:center; padding:24px; }}
    pre {{ max-width:620px; max-height:260px; overflow:auto; margin:8px 0 0; padding:10px; border:1px solid var(--line); border-radius:6px; background:#f7f8fa; white-space:pre-wrap; word-break:break-word; }}
    @media (max-width:1100px) {{ .grid {{ grid-template-columns:repeat(2,minmax(160px,1fr)); }} main {{ padding:18px; }} table {{ font-size:13px; }} }}
  </style>
</head>
<body>
  <header>
    <h1>{_escape(title)}</h1>
    <p>生成时间：{_escape(generated)} · {_escape(subtitle)}</p>
  </header>
  <main>
    <div class="grid">{card_html}</div>
    {body_html}
  </main>
</body>
</html>
"""


def build_http_diagnostics_html(records: list[dict]) -> str:
    cards = [
        {"label": "诊断记录数", "value": len(records)},
        {"label": "收到响应", "value": _bool_count(records, "response_received"), "class": "ok"},
        {"label": "认证落点", "value": _bool_count(records, "redirected_to_auth"), "class": "warn"},
        {"label": "资源可用", "value": _bool_count(records, "resource_ok"), "class": "info"},
    ]
    body = f"""
    <section>
      <h2>HTTP 诊断明细</h2>
      <div class="table-wrap">
        <table class="wide-table">
          <thead><tr><th>诊断项</th><th>来源用例</th><th>目标类型</th><th>URL</th><th>状态码</th><th>重定向</th><th>认证落点</th><th>最终 URL</th><th>Content-Type</th><th>耗时</th><th>证据</th></tr></thead>
          <tbody>{_http_rows(records)}</tbody>
        </table>
      </div>
    </section>
"""
    return _base_report_html("ColorHub HTTP 诊断辅助报告", "数据来源：reports/http_diagnostics.csv", cards, body)


def build_browser_state_html(records: list[dict]) -> str:
    auth_count = len([r for r in records if "auth/login" in (r.get("current_url") or "").lower()])
    ad_overlay_count = len(
        [
            r
            for r in records
            if _duration_seconds(r.get("ad_iframe_count")) > 0
            or _duration_seconds(r.get("fixed_overlay_count")) > 0
            or "google_vignette" in (r.get("current_url") or "").lower()
        ]
    )
    cards = [
        {"label": "快照记录数", "value": len(records)},
        {"label": "认证页落点", "value": auth_count, "class": "warn"},
        {"label": "广告/浮层信号", "value": ad_overlay_count, "class": "warn"},
        {"label": "有截图记录", "value": len([r for r in records if r.get("screenshot_path")]), "class": "ok"},
    ]
    body = f"""
    <section>
      <h2>失败浏览器状态快照</h2>
      <div class="table-wrap">
        <table class="browser-state-table">
          <thead><tr><th>用例</th><th>当前 URL</th><th>标题</th><th>遮挡信号</th><th>屏幕中心元素</th><th>webdriver</th><th>Cookie</th><th>localStorage</th><th>sessionStorage</th><th>窗口</th><th>截图</th></tr></thead>
          <tbody>{_browser_state_rows(records)}</tbody>
        </table>
      </div>
    </section>
"""
    return _base_report_html("ColorHub 失败浏览器状态快照报告", "数据来源：reports/browser_state_snapshots.csv", cards, body)


def write_auxiliary_evidence_reports(output_dir="reports") -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    http_records = _load_csv_if_exists(output_dir / "http_diagnostics.csv")
    browser_records = _load_csv_if_exists(output_dir / "browser_state_snapshots.csv")

    http_path = output_dir / "http_diagnostics_report.html"
    browser_path = output_dir / "browser_state_snapshots_report.html"
    http_path.write_text(build_http_diagnostics_html(http_records), encoding="utf-8")
    browser_path.write_text(build_browser_state_html(browser_records), encoding="utf-8")
    return [http_path, browser_path]


def _module_records(records: list[dict], node_keyword) -> list[dict]:
    keywords = node_keyword if isinstance(node_keyword, (list, tuple, set)) else [node_keyword]
    return [
        record
        for record in records
        if any(keyword in (record.get("nodeid") or "") for keyword in keywords)
    ]


def _relative_report_link(path: Path, base_dir: Path) -> str:
    try:
        return path.relative_to(base_dir).as_posix()
    except ValueError:
        return path.as_posix()


def _build_module_index_html(module_results: list[dict], title: str = "ColorHub 模块测试报告索引") -> str:
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total = sum(item["summary"]["total"] for item in module_results)
    passed = sum(item["summary"]["passed"] for item in module_results)
    failed = sum(item["summary"]["failed"] for item in module_results)
    pass_rate = passed / total * 100 if total else 0
    rows = []
    for item in module_results:
        summary = item["summary"]
        rows.append(
            "<tr>"
            f"<td><strong>{_escape(item['title'])}</strong><br><span class='muted'>{_escape(item['key'])}</span></td>"
            f"<td>{summary['total']}</td>"
            f"<td class='ok'>{summary['passed']}</td>"
            f"<td class='bad'>{summary['failed']}</td>"
            f"<td>{summary['pass_rate']:.1f}%</td>"
            f"<td>{summary['duration_total']:.1f}s</td>"
            f"<td><a href='{_escape(item['href'])}'>打开报告</a></td>"
            "</tr>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(title)}</title>
  <style>
    body {{ margin: 0; background: #f6f7f9; color: #172033; font: 14px/1.5 "Microsoft YaHei", "Segoe UI", Arial, sans-serif; }}
    header {{ background: #172033; color: #fff; padding: 28px 36px; border-bottom: 4px solid #2f9f73; }}
    header h1 {{ margin: 0 0 8px; font-size: 28px; }}
    header p {{ margin: 0; color: #c8d0dd; }}
    main {{ max-width: 1280px; margin: 0 auto; padding: 24px 32px 48px; }}
    .grid {{ display: grid; grid-template-columns: repeat(4, minmax(160px, 1fr)); gap: 14px; margin-bottom: 18px; }}
    .card {{ background: #fff; border: 1px solid #dfe3ea; border-radius: 8px; padding: 16px; }}
    .card .label {{ color: #697386; font-size: 13px; }}
    .card .value {{ margin-top: 8px; font-size: 26px; font-weight: 700; }}
    section {{ background: #fff; border: 1px solid #dfe3ea; border-radius: 8px; overflow: hidden; }}
    h2 {{ margin: 0; padding: 14px 16px; font-size: 18px; border-bottom: 1px solid #dfe3ea; background: #fbfcfd; }}
    table {{ width: 100%; border-collapse: collapse; }}
    .table-wrap {{ width: 100%; overflow-x: auto; }}
    .table-wrap table {{ min-width: 960px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #dfe3ea; text-align: left; vertical-align: top; }}
    th {{ background: #fbfcfd; color: #4d596b; white-space: nowrap; }}
    a {{ color: #1d5f8f; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .ok {{ color: #168a50; }}
    .bad {{ color: #c73535; }}
    .muted {{ color: #697386; font-size: 12px; }}
  </style>
</head>
<body>
  <header>
    <h1>{_escape(title)}</h1>
    <p>生成时间：{_escape(generated)} · 数据来源：reports/trace/trace.csv</p>
  </header>
  <main>
    <div class="grid">
      <div class="card"><div class="label">模块数</div><div class="value">{len(module_results)}</div></div>
      <div class="card"><div class="label">用例总数</div><div class="value">{total}</div></div>
      <div class="card"><div class="label">通过/失败</div><div class="value"><span class="ok">{passed}</span> / <span class="bad">{failed}</span></div></div>
      <div class="card"><div class="label">通过率</div><div class="value">{pass_rate:.1f}%</div></div>
    </div>
    <section>
      <h2>模块报告</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>模块</th><th>总数</th><th>通过</th><th>失败</th><th>通过率</th><th>耗时</th><th>报告</th></tr></thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""


def write_dashboard_report(
    records: list[dict],
    output_path,
    title: str = "ColorHub 稳定性验证测试报告",
    evidence_links: list[dict] | None = None,
    write_analysis_artifacts: bool = True,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_dir = output_path.parent
    http_records = load_csv_records(output_dir / "http_diagnostics.csv")
    browser_records = load_csv_records(output_dir / "browser_state_snapshots.csv")
    failure_analyses = analyze_failures(
        records,
        http_records=http_records,
        browser_records=browser_records,
        root_dir=Path.cwd(),
    )
    if write_analysis_artifacts:
        write_failure_analysis_reports(failure_analyses, output_dir)
    output_path.write_text(
        build_dashboard_html(
            records,
            title=title,
            evidence_links=evidence_links,
            failure_analyses=failure_analyses,
        ),
        encoding="utf-8",
    )
    return output_path


def write_module_dashboard_reports(records: list[dict], output_dir="reports") -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    module_results = []
    output_paths = []

    for spec in MODULE_REPORTS:
        subset = _module_records(records, spec["node_keyword"])
        if not subset:
            continue
        output_path = output_dir / spec["filename"]
        write_dashboard_report(subset, output_path, title=spec["title"], write_analysis_artifacts=False)
        summary = _records_summary(subset)
        module_results.append(
            {
                "key": spec["key"],
                "title": spec["title"],
                "path": output_path,
                "href": _relative_report_link(output_path, output_dir),
                "summary": summary,
            }
        )
        output_paths.append(output_path)

    index_path = output_dir / "colorhub_module_reports_index.html"
    index_path.write_text(_build_module_index_html(module_results), encoding="utf-8")
    output_paths.append(index_path)
    return output_paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate ColorHub stability dashboard from trace CSV.")
    parser.add_argument("--input", default="reports/trace/trace.csv")
    parser.add_argument("--output", default="reports/colorhub_stability_dashboard.html")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--split-modules", action="store_true")
    args = parser.parse_args()

    records = load_trace_csv(args.input)
    write_auxiliary_evidence_reports(args.output_dir)
    output = write_dashboard_report(records, args.output, evidence_links=_default_evidence_links())
    print(output)
    if args.split_modules:
        for path in write_module_dashboard_reports(records, args.output_dir):
            print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
