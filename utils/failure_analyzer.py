# -*- coding: utf-8 -*-
import csv
import html
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


FAILURE_ANALYSIS_FIELDS = [
    "case_id",
    "dimension",
    "category",
    "confidence",
    "final_url",
    "final_url_evidence",
    "http_evidence",
    "network_evidence",
    "screenshot_evidence",
    "browser_evidence",
    "actual_evidence",
    "conclusion",
    "paper_wording",
    "next_action",
    "screenshot_path",
]


def _parse_jsonish(value, default=None):
    if default is None:
        default = {}
    if isinstance(value, (dict, list)):
        return value
    if value is None:
        return default
    if not isinstance(value, str):
        return default
    text = value.strip()
    if not text:
        return default
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return default
    if isinstance(parsed, str):
        try:
            return json.loads(parsed)
        except json.JSONDecodeError:
            return parsed
    return parsed


def _compact(value, limit: int = 360) -> str:
    if value in (None, "", [], {}):
        return ""
    try:
        text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    except TypeError:
        text = str(value)
    return text if len(text) <= limit else text[:limit] + "..."


def _text(value) -> str:
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except TypeError:
        return str(value)


def _lower_text(value) -> str:
    return _text(value).lower()


def _int(value, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _status_code(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _nested_get(data, path, default=None):
    current = data
    for key in path:
        if not isinstance(current, dict):
            return default
        current = current.get(key)
    return default if current is None else current


def _as_list(value):
    parsed = _parse_jsonish(value, [])
    return parsed if isinstance(parsed, list) else []


def _relative_to_root(path: str, root_dir: Path) -> Path:
    candidate = Path(path or "")
    if candidate.is_absolute():
        return candidate
    return root_dir / candidate


def _png_dimensions(path: Path) -> tuple[int, int]:
    try:
        with path.open("rb") as f:
            header = f.read(24)
    except OSError:
        return 0, 0
    if len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n":
        width = int.from_bytes(header[16:20], "big")
        height = int.from_bytes(header[20:24], "big")
        return width, height
    return 0, 0


def screenshot_metadata(screenshot_path: str, root_dir: Path) -> dict:
    if not screenshot_path:
        return {
            "exists": False,
            "path": "",
            "size_bytes": 0,
            "width": 0,
            "height": 0,
            "evidence": "无失败截图",
        }
    path = _relative_to_root(screenshot_path, root_dir)
    if not path.exists():
        return {
            "exists": False,
            "path": screenshot_path,
            "size_bytes": 0,
            "width": 0,
            "height": 0,
            "evidence": "截图路径存在于 trace，但文件不存在",
        }
    width, height = _png_dimensions(path)
    size = path.stat().st_size
    detail = f"截图存在，{width}x{height}px，{size} bytes" if width and height else f"截图存在，{size} bytes"
    return {
        "exists": True,
        "path": screenshot_path,
        "size_bytes": size,
        "width": width,
        "height": height,
        "evidence": detail,
    }


def _http_by_case(http_records: list[dict]) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    for record in http_records:
        source = record.get("source_case_id") or record.get("case_id") or ""
        if source:
            grouped[source].append(record)
    return grouped


def _browser_by_case(browser_records: list[dict]) -> dict[str, dict]:
    grouped = {}
    for record in browser_records:
        case_id = record.get("case_id") or ""
        if case_id:
            grouped[case_id] = record
    return grouped


def _http_evidence(records: list[dict]) -> tuple[str, dict]:
    if not records:
        return "无 HTTP 复核记录", {
            "has_http": False,
            "auth": False,
            "resource_error": False,
            "network_error": False,
            "server_error": False,
            "image_content_type_error": False,
            "strong_network": False,
            "network_evidence": "无 HTTP 复核记录",
            "ok": False,
        }

    parts = []
    network_parts = []
    signal = {
        "has_http": True,
        "auth": False,
        "resource_error": False,
        "network_error": False,
        "server_error": False,
        "image_content_type_error": False,
        "strong_network": False,
        "network_evidence": "",
        "ok": False,
    }
    network_error_markers = (
        "urlerror",
        "timeouterror",
        "timed out",
        "socket.timeout",
        "sslerror",
        "ssl",
        "dns",
        "name resolution",
        "connection",
        "connectionreset",
        "connectionaborted",
        "connectionrefused",
        "remote end closed",
    )
    for record in records:
        target = record.get("target_type") or "target"
        status = record.get("status_code") or "no_status"
        status_code = _status_code(status)
        final_url = record.get("final_url") or ""
        content_type = record.get("content_type") or ""
        error = record.get("error") or ""
        response_received = _truthy(record.get("response_received"))
        resource_ok = _truthy(record.get("resource_ok"))
        target_is_image = str(target).lower() == "image"
        if _truthy(record.get("redirected_to_auth")) or "auth/login" in final_url.lower():
            signal["auth"] = True
        if not response_received:
            signal["network_error"] = True
            network_parts.append(f"{target}: 未收到 HTTP 响应，error={error or '-'}")
        if error and any(marker in error.lower() for marker in network_error_markers):
            signal["network_error"] = True
            network_parts.append(f"{target}: 网络异常 {error}")
        if status_code is not None and status_code >= 500:
            signal["server_error"] = True
            network_parts.append(f"{target}: HTTP {status_code}")
        if target_is_image and not resource_ok:
            signal["resource_error"] = True
            network_parts.append(f"{target}: 图片资源复核失败，status={status}")
        if target_is_image and response_received and "image/" not in content_type.lower():
            signal["image_content_type_error"] = True
            network_parts.append(f"{target}: Content-Type 非图片：{content_type or '-'}")
        if resource_ok:
            signal["ok"] = True
        parts.append(
            f"{target}: status={status}, response={response_received}, ok={resource_ok}, "
            f"content_type={content_type or '-'}, error={error or '-'}, final={final_url or '-'}"
        )
    signal["strong_network"] = (
        signal["network_error"]
        or signal["server_error"]
        or signal["resource_error"]
        or signal["image_content_type_error"]
    )
    signal["network_evidence"] = "；".join(dict.fromkeys(network_parts)) if network_parts else "未发现明确网络/第三方资源错误"
    return "；".join(parts), signal


def _browser_evidence(browser: dict) -> tuple[str, dict]:
    if not browser:
        return "无浏览器状态快照", {
            "has_browser": False,
            "auth": False,
            "google_vignette": False,
            "edge_new_tab": False,
            "ad_or_overlay": False,
        }

    current_url = browser.get("current_url") or ""
    title = browser.get("title") or ""
    ad_iframes = _int(browser.get("ad_iframe_count"))
    fixed_overlays = _int(browser.get("fixed_overlay_count"))
    modals = _int(browser.get("modal_count"))
    url_hash = browser.get("url_hash") or ""
    overlay_signal = ad_iframes > 0 or fixed_overlays > 0 or modals > 0
    google_vignette = "google_vignette" in current_url.lower() or "google_vignette" in url_hash.lower()
    edge_new_tab = "ntp.msn.com/edge/ntp" in current_url.lower() or title == "新建标签页"
    evidence = (
        f"url={current_url or '-'}；title={title or '-'}；"
        f"ad_iframe={ad_iframes}；overlay={fixed_overlays}；modal={modals}"
    )
    return evidence, {
        "has_browser": True,
        "auth": "auth/login" in current_url.lower(),
        "google_vignette": google_vignette,
        "edge_new_tab": edge_new_tab,
        "ad_or_overlay": overlay_signal or google_vignette,
    }


def _actual_signals(record: dict, actual) -> tuple[str, dict]:
    actual_text = _lower_text(actual)
    failed_images = _as_list(record.get("failed_images"))
    result_count = _nested_get(actual, ["result_count"])
    image_count = _nested_get(actual, ["cards", "image_count"])
    loaded_image_count = _nested_get(actual, ["cards", "loaded_image_count"])
    refresh_stable = _nested_get(actual, ["refresh_state", "stable"])
    empty_visible = _nested_get(actual, ["refresh_state", "empty_visible"])

    signals = {
        "failed_images": bool(failed_images),
        "result_count_zero": result_count == 0 or '"result_count": 0' in actual_text,
        "image_count_zero": image_count == 0 or '"image_count": 0' in actual_text,
        "detail_not_loaded": "detail_not_loaded" in actual_text,
        "detail_core_missing": '"has_core_content": false' in actual_text or '"detail_loaded": false' in actual_text,
        "back_failed": "back_failed" in actual_text,
        "auth_redirect": "auth_redirect" in actual_text and "true" in actual_text,
        "empty_visible": empty_visible is True or '"empty_visible": true' in actual_text,
        "refresh_not_stable": refresh_stable is False,
        "core_loaded_false": '"core_loaded": false' in actual_text,
        "body_empty": '"body_text_length": 0' in actual_text,
        "not_visible": "not_visible" in actual_text,
        "entry_missing": '"entry_visible": false' in actual_text,
        "browser_timeout": "timeoutexception" in actual_text or "timed out receiving message from renderer" in actual_text,
    }
    parts = []
    if result_count is not None:
        parts.append(f"result_count={result_count}")
    if image_count is not None:
        parts.append(f"image_count={image_count}")
    if loaded_image_count is not None:
        parts.append(f"loaded_image_count={loaded_image_count}")
    if failed_images:
        parts.append(f"failed_images={len(failed_images)}")
    if signals["detail_not_loaded"]:
        parts.append("detail_not_loaded")
    if signals["detail_core_missing"]:
        parts.append("detail_core_missing")
    if signals["back_failed"]:
        parts.append("back_failed")
    if signals["core_loaded_false"]:
        parts.append("core_loaded=false")
    if signals["body_empty"]:
        parts.append("body_text_length=0")
    if signals["not_visible"]:
        parts.append("not_visible")
    if signals["browser_timeout"]:
        parts.append("browser_timeout")
    if signals["empty_visible"]:
        parts.append("empty_visible=true")
    return "；".join(parts) if parts else "actual 未暴露关键计数字段", signals


def _final_url_evidence(final_url: str) -> tuple[str, dict]:
    url = (final_url or "").lower()
    signal = {
        "auth": "auth/login" in url,
        "google_vignette": "google_vignette" in url,
        "search": "/search" in url,
        "detail": "/photos/" in url,
        "edge_new_tab": "ntp.msn.com/edge/ntp" in url,
        "missing": not bool(url),
    }
    if signal["missing"]:
        return "final_url 为空", signal
    if signal["auth"]:
        return "final_url 落到统一认证页", signal
    if signal["google_vignette"]:
        return "final_url 带有 #google_vignette 广告锚点", signal
    if signal["edge_new_tab"]:
        return "final_url 落到 Edge 新标签页", signal
    if signal["search"]:
        return "final_url 仍为搜索结果页", signal
    if signal["detail"]:
        return "final_url 仍为详情页", signal
    return "final_url 未显示明显认证或广告锚点", signal


def _confidence(*, high: bool = False, medium: bool = False) -> str:
    if high:
        return "高"
    if medium:
        return "中"
    return "低"


def _analysis_decision(record, signals) -> tuple[str, str, str, str]:
    dimension = record.get("dimension") or ""
    final = signals["final"]
    http = signals["http"]
    browser = signals["browser"]
    actual = signals["actual"]

    auth_signal = final["auth"] or http["auth"] or browser["auth"] or actual["auth_redirect"]
    ad_signal = final["google_vignette"] or browser["google_vignette"] or browser["ad_or_overlay"]
    route_back = "route_back" in dimension or actual["back_failed"]
    image_signal = actual["failed_images"] or "image_lazy_load" in dimension or http["resource_error"]
    result_signal = actual["result_count_zero"] or actual["image_count_zero"] or actual["empty_visible"]
    browser_context_signal = final["edge_new_tab"] or browser["edge_new_tab"]
    page_core_missing = actual["core_loaded_false"] or actual["body_empty"]
    element_missing = actual["not_visible"] or actual["entry_missing"]
    network_signal = http["strong_network"] or actual["browser_timeout"]

    if auth_signal:
        return (
            "认证重定向或访问策略影响",
            _confidence(high=final["auth"] and (browser["auth"] or http["auth"]), medium=final["auth"] or http["auth"]),
            "最终 URL、HTTP 复核或浏览器快照显示当次流程进入统一认证页。",
            "可表述为自动化访问场景下受认证重定向、会话状态或访问策略影响。",
        )
    if route_back and ad_signal:
        return (
            "返回历史恢复受广告锚点影响",
            _confidence(high=final["google_vignette"] or browser["google_vignette"], medium=True),
            "返回恢复失败同时出现广告锚点或遮挡信号，说明当次历史状态可能被插屏广告改变。",
            "可表述为失败时页面历史状态受到广告锚点影响；复访 URL 不一定复现广告。",
        )
    if result_signal and ad_signal:
        return (
            "搜索页失败时广告/浮层干扰",
            _confidence(high=browser["ad_or_overlay"] or final["google_vignette"], medium=True),
            "搜索页可达，但结果/图片计数为 0，且截图快照或 URL 出现广告/浮层信号。",
            "可表述为失败截图显示运行时可能受广告或浮层影响；复访 final_url 不一定复现。",
        )
    if "search" in dimension and ad_signal:
        return (
            "搜索页失败时广告/浮层干扰",
            _confidence(high=browser["ad_or_overlay"] or final["google_vignette"], medium=True),
            "搜索页 URL 可达，但失败快照记录到广告 iframe、浮层或广告锚点信号。",
            "可表述为失败发生时页面存在广告/浮层运行状态，需要与最终 URL 复访结果分开说明。",
        )
    if network_signal:
        return (
            "网络或第三方资源加载影响",
            _confidence(high=http["strong_network"] or actual["browser_timeout"], medium=True),
            "HTTP 复核、资源复核或浏览器异常信息显示存在网络、第三方资源或渲染超时信号。",
            "可表述为自动化运行环境中的网络或第三方资源加载影响，不直接证明网站业务缺陷。",
        )
    if image_signal:
        return (
            "图片资源真实加载或懒加载异常",
            _confidence(high=bool(_as_list(record.get("failed_images"))), medium=True),
            "图片加载断言或 failed_images 显示资源未满足真实加载条件；网络类强证据已优先单独归类。",
            "可表述为图片真实加载校验发现运行时资源加载风险，而不是只判断元素可见。",
        )
    if actual["detail_not_loaded"] or actual["detail_core_missing"]:
        return (
            "详情页核心内容未稳定加载",
            _confidence(medium=True),
            "详情页 URL 可达，但 detail_loaded 或 has_core_content 未达到稳定性断言。",
            "可表述为详情页运行时核心内容未稳定出现，需结合截图和 DOM 快照复核。",
        )
    if route_back:
        return (
            "其他稳定性断言未满足",
            _confidence(medium=True),
            "返回操作后页面未恢复到预期来源页。",
            "可表述为浏览器历史恢复状态在自动化运行时未满足稳定性断言。",
        )
    if browser_context_signal:
        return (
            "其他稳定性断言未满足",
            _confidence(medium=True),
            "失败时浏览器上下文落到新标签页或非目标页面，目标流程被中断。",
            "可表述为浏览器上下文异常导致当次稳定性断言未满足，不宜直接写成网站业务缺陷。",
        )
    if result_signal:
        return (
            "搜索结果区为空或未稳定渲染",
            _confidence(medium=True),
            "搜索页可达，但 trace 中结果卡片或图片计数为 0。",
            "可表述为自动化采集与页面运行时渲染状态不一致，需要结合截图和 DOM 证据复核。",
        )
    if page_core_missing:
        return (
            "页面核心区域未加载或空白状态",
            _confidence(medium=True),
            "页面 readyState 可能完成，但核心区域未加载或 body 文本为空。",
            "可表述为页面加载完成信号与核心内容可用状态不一致。",
        )
    if element_missing:
        return (
            "其他稳定性断言未满足",
            _confidence(medium=True),
            "目标入口或核心元素在采样窗口内不可见。",
            "可表述为元素时序稳定性未满足，不能直接等同于业务功能缺陷。",
        )
    if actual["detail_not_loaded"]:
        return (
            "详情页核心内容未稳定加载",
            _confidence(medium=True),
            "actual 中记录 detail_not_loaded，详情核心内容未达到断言条件。",
            "可表述为详情页运行时未满足核心内容稳定性断言。",
        )
    return (
        "其他稳定性断言未满足",
        _confidence(),
        "当前证据不足以归入认证、广告、图片或路由类别。",
        "应保留 actual、截图和 URL 作为可追溯证据，后续补充 DOM 或网络证据。",
    )


def analyze_failure(record: dict, http_records: list[dict], browser_record: dict, root_dir: Path) -> dict:
    actual = _parse_jsonish(record.get("actual"), {})
    if not isinstance(actual, dict):
        actual = {"value": actual}
    final_url = record.get("final_url") or ""
    final_evidence, final_signal = _final_url_evidence(final_url)
    http_evidence, http_signal = _http_evidence(http_records)
    browser_evidence, browser_signal = _browser_evidence(browser_record)
    actual_evidence, actual_signal = _actual_signals(record, actual)
    screenshot = screenshot_metadata(record.get("screenshot_path") or "", root_dir)
    screenshot_evidence = screenshot["evidence"]
    if browser_signal["ad_or_overlay"]:
        screenshot_evidence += "；浏览器快照记录到广告 iframe/浮层/弹窗信号"

    category, confidence, conclusion, wording = _analysis_decision(
        record,
        {
            "final": final_signal,
            "http": http_signal,
            "browser": browser_signal,
            "actual": actual_signal,
        },
    )
    next_action = _next_action(category)
    return {
        "case_id": record.get("case_id", ""),
        "dimension": record.get("dimension", ""),
        "category": category,
        "confidence": confidence,
        "final_url": final_url,
        "final_url_evidence": final_evidence,
        "http_evidence": http_evidence,
        "network_evidence": http_signal.get("network_evidence", ""),
        "screenshot_evidence": screenshot_evidence,
        "browser_evidence": browser_evidence,
        "actual_evidence": actual_evidence,
        "conclusion": conclusion,
        "paper_wording": wording,
        "next_action": next_action,
        "screenshot_path": record.get("screenshot_path", ""),
        "signals": {
            "final_url": final_signal,
            "http": http_signal,
            "browser": browser_signal,
            "actual": actual_signal,
            "screenshot": screenshot,
        },
    }


def _next_action(category: str) -> str:
    if "认证" in category:
        return "保留认证落点证据；论文中写为会话/访问策略影响，避免写成业务缺陷。"
    if "网络或第三方资源" in category:
        return "保留 HTTP 状态码、错误、Content-Type 和响应接收状态；论文中写为运行环境或第三方资源因素。"
    if "广告" in category:
        return "失败时记录 DOM 快照、iframe 数量和遮挡元素；区分真实无结果与被遮挡。"
    if "搜索结果区" in category:
        return "增强结果卡片定位规则，并记录空状态容器和 AI 搜图提示区域。"
    if "图片" in category:
        return "区分主图、非核心图片和浏览器上下文异常；保留 failed_images 与 HTTP 复核。"
    if "超时" in category:
        return "记录失败消息、页面负载和浏览器状态；必要时延长等待或隔离广告脚本影响。"
    if "核心区域" in category or "空白" in category:
        return "记录 readyState、body 长度和核心容器 DOM；区分页面可达与内容可用。"
    if "关键入口" in category or "元素" in category:
        return "增强元素等待与入口定位规则，并保留失败截图用于复核。"
    if "详情页核心内容" in category:
        return "补充详情页核心 DOM 快照，区分详情 URL 可达和内容稳定出现。"
    if "返回" in category:
        return "记录返回前后 URL 和窗口数量；新窗口详情页优先切回源窗口。"
    if "浏览器上下文" in category:
        return "记录窗口句柄和当前 URL；失败时避免直接归因为站点图片问题。"
    return "补充 DOM 快照、网络状态和更细的业务定位器。"


def analyze_failures(
    trace_records: list[dict],
    http_records: list[dict] | None = None,
    browser_records: list[dict] | None = None,
    root_dir: str | Path = ".",
) -> list[dict]:
    root = Path(root_dir)
    http_map = _http_by_case(http_records or [])
    browser_map = _browser_by_case(browser_records or [])
    analyses = []
    for record in trace_records:
        if (record.get("result") or "").lower() != "failed":
            continue
        case_id = record.get("case_id") or ""
        analyses.append(analyze_failure(record, http_map.get(case_id, []), browser_map.get(case_id, {}), root))
    return analyses


def analysis_by_case(analyses: list[dict]) -> dict[str, dict]:
    return {item.get("case_id", ""): item for item in analyses if item.get("case_id")}


def category_counts(analyses: list[dict]) -> Counter:
    return Counter(item.get("category", "未分类") for item in analyses)


def load_csv_records(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def write_failure_analysis_reports(analyses: list[dict], output_dir: str | Path) -> list[Path]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "failure_analysis.json"
    csv_path = output / "failure_analysis.csv"
    html_path = output / "failure_analysis_report.html"

    json_ready = []
    for item in analyses:
        row = dict(item)
        json_ready.append(row)
    json_path.write_text(json.dumps(json_ready, ensure_ascii=False, indent=2), encoding="utf-8")

    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FAILURE_ANALYSIS_FIELDS)
        writer.writeheader()
        for item in analyses:
            writer.writerow({field: item.get(field, "") for field in FAILURE_ANALYSIS_FIELDS})

    html_path.write_text(build_failure_analysis_html(analyses), encoding="utf-8")
    return [json_path, csv_path, html_path]


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _rows_html(analyses: list[dict]) -> str:
    if not analyses:
        return "<tr><td colspan='11' class='empty'>本次运行没有失败用例</td></tr>"
    rows = []
    for item in analyses:
        screenshot = item.get("screenshot_path") or ""
        screenshot_href = screenshot.replace("\\", "/")
        if screenshot_href.startswith("reports/"):
            screenshot_href = screenshot_href[len("reports/"):]
        screenshot_link = (
            f"<a href='{_escape(screenshot_href)}'>截图</a>"
            if screenshot
            else "<span class='muted'>无截图</span>"
        )
        rows.append(
            "<tr>"
            f"<td><strong>{_escape(item.get('case_id'))}</strong><br><span class='muted'>{_escape(item.get('dimension'))}</span></td>"
            f"<td>{_escape(item.get('category'))}<br><span class='muted'>置信度：{_escape(item.get('confidence'))}</span></td>"
            f"<td class='url-cell'>{_escape(item.get('final_url'))}</td>"
            f"<td>{_escape(item.get('final_url_evidence'))}</td>"
            f"<td>{_escape(item.get('http_evidence'))}</td>"
            f"<td>{_escape(item.get('network_evidence'))}</td>"
            f"<td>{_escape(item.get('screenshot_evidence'))}<br>{screenshot_link}</td>"
            f"<td>{_escape(item.get('browser_evidence'))}</td>"
            f"<td>{_escape(item.get('actual_evidence'))}</td>"
            f"<td>{_escape(item.get('paper_wording'))}</td>"
            f"<td>{_escape(item.get('next_action'))}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def build_failure_analysis_html(analyses: list[dict]) -> str:
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    counts = category_counts(analyses)
    count_rows = "".join(
        f"<tr><td>{_escape(category)}</td><td>{count}</td></tr>"
        for category, count in counts.most_common()
    ) or "<tr><td>无失败</td><td>0</td></tr>"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ColorHub 失败自动研判报告</title>
  <style>
    body {{ margin:0; background:#f6f7f9; color:#172033; font:14px/1.5 "Microsoft YaHei","Segoe UI",Arial,sans-serif; }}
    header {{ background:#172033; color:#fff; padding:28px 36px; border-bottom:4px solid #2f9f73; }}
    header h1 {{ margin:0 0 8px; font-size:28px; }}
    header p {{ margin:0; color:#c8d0dd; }}
    main {{ max-width:1600px; margin:0 auto; padding:24px 32px 48px; }}
    section {{ background:#fff; border:1px solid #dfe3ea; border-radius:8px; margin-top:16px; overflow:hidden; }}
    h2 {{ margin:0; padding:14px 16px; font-size:18px; border-bottom:1px solid #dfe3ea; background:#fbfcfd; }}
    .note {{ padding:14px 16px; color:#4d596b; border-bottom:1px solid #dfe3ea; }}
    .table-wrap {{ overflow-x:auto; }}
    table {{ width:100%; border-collapse:collapse; min-width:1500px; }}
    .summary table {{ min-width:720px; }}
    th,td {{ padding:10px 12px; border-bottom:1px solid #dfe3ea; vertical-align:top; text-align:left; overflow-wrap:anywhere; word-break:break-word; }}
    th {{ background:#fbfcfd; color:#4d596b; white-space:nowrap; }}
    a {{ color:#1d5f8f; text-decoration:none; }}
    a:hover {{ text-decoration:underline; }}
    .muted {{ color:#697386; font-size:12px; }}
    .url-cell {{ max-width:300px; }}
    .empty {{ color:#697386; text-align:center; padding:24px; }}
  </style>
</head>
<body>
  <header>
    <h1>ColorHub 失败自动研判报告</h1>
    <p>生成时间：{_escape(generated)} · 数据来源：trace + HTTP 诊断 + 浏览器快照 + 失败截图元数据</p>
  </header>
  <main>
    <section class="summary">
      <h2>归因统计</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>自动研判类型</th><th>数量</th></tr></thead>
          <tbody>{count_rows}</tbody>
        </table>
      </div>
    </section>
    <section>
      <h2>研判明细</h2>
      <div class="note">本报告记录失败发生时的证据链。广告/浮层具有瞬时性，复访 final_url 时不一定复现；网络或第三方资源加载影响属于运行环境/第三方因素，不直接证明网站业务缺陷。</div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>用例</th><th>自动研判</th><th>最终 URL</th><th>URL 证据</th><th>HTTP 证据</th><th>网络证据</th><th>截图证据</th><th>浏览器快照</th><th>actual 证据</th><th>论文口径</th><th>后续动作</th></tr></thead>
          <tbody>{_rows_html(analyses)}</tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""
