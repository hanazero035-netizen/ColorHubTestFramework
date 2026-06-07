from __future__ import annotations

import csv
import html
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "reports" / "excel_tables"
SOURCE_DIR = OUTPUT_DIR / "source_csv"


ALL_CASES = [
    ["1", "登录", "AUTH-LOGIN-001", "登录入口可见性", "auth_entry_stability", "空", "login_entry_visible"],
    ["2", "登录", "AUTH-LOGIN-002", "统一第三方认证页加载", "auth_page_stability", "third_party_auth_page", "unified_auth_page_or_oauth_options_loaded"],
    ["3", "登录", "AUTH-LOGIN-003", "第三方认证入口可追踪", "auth_page_stability", "oauth_options_traceability", "oauth_options_traceable_or_local_form_detected"],
    ["4", "登录", "AUTH-LOGIN-004", "无本地账号密码表单时认证页稳定", "auth_page_tolerance", "no_local_credential_form", "third_party_auth_options_visible_without_local_submit"],
    ["5", "登录", "AUTH-LOGIN-005", "无本地提交按钮时跳过提交并保持可追踪", "auth_page_tolerance", "no_local_submit_button", "local_submit_skipped_and_auth_options_traceable"],
    ["6", "登录", "AUTH-LOGIN-006", "登录页返回首页稳定性", "route_back_stability", "空", "home_restored"],
    ["7", "详情页", "DETAIL-001", "首页推荐进入详情页", "route_jump_stability", "空", "detail_opened"],
    ["8", "详情页", "DETAIL-002", "详情页核心内容可见", "detail_content_stability", "空", "core_content_visible"],
    ["9", "详情页", "DETAIL-003", "详情页主图真实加载", "image_lazy_load", "空", "main_image_loaded"],
    ["10", "详情页", "DETAIL-004", "详情页标题或描述非空", "detail_content_stability", "空", "text_not_empty"],
    ["11", "详情页", "DETAIL-005", "详情页 HEX 颜色值格式", "detail_data_integrity", "空", "hex_values_valid_if_present"],
    ["12", "详情页", "DETAIL-006", "详情页刷新后内容稳定", "detail_refresh_stability", "空", "core_content_visible_after_refresh"],
    ["13", "详情页", "DETAIL-007", "详情页返回来源页稳定", "route_back_stability", "空", "source_page_restored"],
    ["14", "详情页", "DETAIL-008", "详情页快照可追踪", "detail_content_stability", "空", "detail_snapshot_traceable"],
    ["15", "首页", "HOME-LOAD-001", "首页核心区域加载稳定", "page_load_stability", "空", "home_core_loaded"],
    ["16", "首页", "HOME-REGION-001", "推荐区域加载时序稳定", "element_timing_stability", "空", "recommend_region_visible_stable"],
    ["17", "首页", "HOME-CARD-001", "推荐卡片数量稳定", "dynamic_render_stability", "空", "recommend_count_stable"],
    ["18", "首页", "HOME-SCROLL-001", "滚动后推荐流不异常消失", "dynamic_render_stability", "空", "recommend_flow_not_disappear"],
    ["19", "首页", "HOME-IMG-001", "首页推荐图片真实加载", "image_lazy_load", "空", "recommend_images_loaded"],
    ["20", "首页", "HOME-SEARCH-001", "首页搜索入口加载稳定", "element_timing_stability", "空", "search_entry_visible_stable"],
    ["21", "首页", "HOME-STATE-001", "加载态或空状态可追踪", "dynamic_render_stability", "空", "loading_or_empty_state_traceable"],
    ["22", "首页", "HOME-SNAPSHOT-001", "首页快照字段可追踪", "page_load_stability", "空", "page_snapshot_traceable"],
    ["23", "首页", "HOME-HREF-001", "推荐卡片链接可追踪", "dynamic_render_stability", "空", "recommend_card_href_traceable"],
    ["24", "导航", "NAV-LOAD-001", "推荐路由直接加载", "route_load_stability", "空", "route_core_loaded"],
    ["25", "导航", "NAV-LOAD-002", "图片路由直接加载或认证重定向可追踪", "route_load_stability", "空", "route_core_loaded_or_auth_redirect_traceable"],
    ["26", "导航", "NAV-LOAD-003", "专辑路由直接加载或认证重定向可追踪", "route_load_stability", "空", "route_core_loaded_or_auth_redirect_traceable"],
    ["27", "导航", "NAV-JUMP-001", "点击图片导航跳转稳定", "route_jump_stability", "空", "url_changed_and_core_loaded_or_auth_redirect_traceable"],
    ["28", "导航", "NAV-JUMP-002", "点击专辑导航跳转稳定", "route_jump_stability", "空", "url_changed_and_core_loaded_or_auth_redirect_traceable"],
    ["29", "导航", "NAV-HISTORY-001", "导航跳转后 back 恢复稳定", "route_back_stability", "空", "back_restores_previous_page"],
    ["30", "导航", "NAV-HISTORY-002", "导航跳转后 forward 恢复稳定", "route_forward_stability", "空", "forward_restores_target_page"],
    ["31", "注册", "AUTH-REG-001", "注册入口可见性", "register_entry_stability", "空", "register_entry_visible"],
    ["32", "注册", "AUTH-REG-002", "注册入口进入统一第三方认证页", "register_auth_page_stability", "third_party_auth_page", "unified_auth_page_or_oauth_options_loaded"],
    ["33", "注册", "AUTH-REG-003", "注册第三方认证入口可追踪", "register_auth_page_stability", "oauth_options_traceability", "oauth_options_traceable_or_local_form_detected"],
    ["34", "注册", "AUTH-REG-004", "无本地注册表单时认证页稳定", "register_auth_page_tolerance", "no_local_register_form", "third_party_auth_options_visible_without_local_submit"],
    ["35", "注册", "AUTH-REG-005", "无本地提交按钮时跳过提交并保持可追踪", "register_auth_page_tolerance", "no_local_submit_button", "local_submit_skipped_and_auth_options_traceable"],
    ["36", "搜索", "SEARCH-NORMAL-001", "正常关键词搜索 blue", "search_async_stability", "blue", "results_or_stable_state"],
    ["37", "搜索", "SEARCH-NORMAL-002", "正常关键词搜索 green", "search_async_stability", "green", "results_or_stable_state"],
    ["38", "搜索", "SEARCH-NORMAL-003", "正常关键词搜索 pink", "search_async_stability", "pink", "results_or_stable_state"],
    ["39", "搜索", "SEARCH-NORMAL-004", "中文关键词搜索", "search_input_tolerance", "自然风光", "results_or_stable_state"],
    ["40", "搜索", "SEARCH-NORMAL-005", "大写关键词搜索 BLUE", "search_async_stability", "BLUE", "case_insensitive_or_stable_state"],
    ["41", "搜索", "SEARCH-NORMAL-006", "混合大小写关键词搜索 Green", "search_async_stability", "Green", "mixed_case_or_stable_state"],
    ["42", "搜索", "SEARCH-TOL-004", "大小写输入容错", "search_input_tolerance", "BLUE", "case_input_stable_state"],
    ["43", "搜索", "SEARCH-TOL-002", "空字符串搜索容错", "search_input_tolerance", "空", "stable_state"],
    ["44", "搜索", "SEARCH-TOL-003", "空格输入搜索容错", "search_input_tolerance", "空格", "stable_state"],
    ["45", "搜索", "SEARCH-TOL-005", "特殊字符输入容错", "search_input_tolerance", "!@#$%^&*()", "stable_state"],
    ["46", "搜索", "SEARCH-TOL-006", "超长输入容错", "search_input_tolerance", "blue 重复 20 次", "stable_state"],
    ["47", "搜索", "SEARCH-TOL-008", "不存在结果关键词容错", "search_input_tolerance", "zzzz_no_colorhub_result_987654", "empty_or_stable_state"],
    ["48", "搜索", "SEARCH-SEQ-001", "连续搜索 blue -> green -> pink", "search_async_refresh", "blue, green, pink", "signature_changes_or_state_stable"],
    ["49", "搜索", "SEARCH-REPEAT-001", "重复搜索稳定性", "search_repeat_stability", "blue", "repeatable_stable_state"],
    ["50", "搜索", "SEARCH-ASYNC-001", "搜索结果区刷新不是旧结果", "search_async_refresh", "green", "result_region_refreshed"],
    ["51", "搜索", "SEARCH-IMG-001", "搜索结果图片真实加载", "image_lazy_load", "green", "images_loaded"],
    ["52", "搜索", "SEARCH-DETAIL-001", "搜索结果进入详情页", "route_jump_stability", "blue", "detail_page_stable"],
    ["53", "Trace", "TRACE-SCHEMA-001", "trace 字段 schema 完整", "traceability", "空", "trace_fields_defined"],
    ["54", "Trace", "TRACE-JSON-001", "trace JSON 可读", "traceability", "空", "json_records_readable"],
    ["55", "Trace", "TRACE-CSV-001", "trace CSV 可读", "traceability", "空", "csv_records_readable"],
]


MODULE_TEST_POINTS = {
    "首页": [
        ["首页核心加载", "HOME-LOAD-001", "验证首页 URL、标题、readyState、body 内容和核心区域是否稳定出现", "证明页面加载稳定性验证能力", "通过"],
        ["推荐区域加载时序", "HOME-REGION-001", "推荐区域是否在合理时间内连续可见", "避免元素未加载就误判失败", "通过"],
        ["推荐卡片数量稳定", "HOME-CARD-001", "多次采样推荐卡片数量是否达到阈值并稳定", "验证动态内容渲染稳定性", "通过"],
        ["滚动后推荐流稳定", "HOME-SCROLL-001", "页面滚动后推荐流是否继续存在或不异常消失", "覆盖懒加载和滚动场景", "通过"],
        ["推荐图片真实加载", "HOME-IMG-001", "检查图片 complete、naturalWidth、naturalHeight", "验证图片不是只可见，而是真实加载", "通过"],
        ["搜索入口稳定", "HOME-SEARCH-001", "搜索框或搜索入口是否稳定可见", "支撑后续搜索流程入口", "通过"],
        ["加载态/空状态可追踪", "HOME-STATE-001", "页面出现加载、空白或失败状态时是否能识别", "支撑动态页面异常状态定位", "通过"],
        ["页面快照可追踪", "HOME-SNAPSHOT-001", "记录 title、url、readyState、body_text_length、page_load_time", "为论文第 5 章提供结构化证据", "通过"],
        ["推荐卡片链接可追踪", "HOME-HREF-001", "推荐卡片 href 是否可采集", "支撑详情页跳转稳定性测试", "通过"],
    ],
    "搜索": [
        ["正常关键词搜索", "SEARCH-NORMAL-001、SEARCH-NORMAL-002、SEARCH-NORMAL-003", "blue、green、pink 等关键词提交后页面状态是否稳定", "验证基础搜索流程和异步刷新", "部分失败"],
        ["中文关键词搜索", "SEARCH-NORMAL-004", "中文输入后 URL、页面状态和结果区是否可追踪", "覆盖中文输入与编码场景", "通过"],
        ["大小写关键词搜索", "SEARCH-NORMAL-005、SEARCH-NORMAL-006、SEARCH-TOL-004", "BLUE、Green 等输入是否导致页面失稳", "验证大小写容错和 URL 编码合理性", "部分失败"],
        ["空输入容错", "SEARCH-TOL-002", "空字符串提交后页面是否仍稳定", "验证异常输入不会导致页面崩溃", "通过"],
        ["空格输入容错", "SEARCH-TOL-003", "空格输入后页面是否仍可追踪", "验证输入清洗与页面状态稳定", "通过"],
        ["特殊字符容错", "SEARCH-TOL-005", "!@#$%^&*() 输入后页面是否稳定", "覆盖特殊字符异常输入", "失败"],
        ["超长输入容错", "SEARCH-TOL-006", "超长关键词提交后页面是否稳定", "覆盖边界输入", "通过"],
        ["不存在结果关键词", "SEARCH-TOL-008", "无结果关键词后是否出现空状态或稳定状态", "验证空结果状态可追踪", "失败"],
        ["连续搜索", "SEARCH-SEQ-001", "blue -> green -> pink 连续搜索签名是否可采集", "验证异步刷新与旧结果识别", "通过"],
        ["重复搜索", "SEARCH-REPEAT-001", "同一关键词重复搜索是否保持稳定", "验证重复操作稳定性", "通过"],
        ["搜索结果刷新识别", "SEARCH-ASYNC-001", "搜索前后 result signature 是否变化或状态稳定", "避免旧结果被误判为新结果", "通过"],
        ["搜索结果图片加载", "SEARCH-IMG-001", "搜索结果图片是否真实加载", "验证搜索页图片懒加载", "失败"],
        ["搜索结果进入详情页", "SEARCH-DETAIL-001", "从搜索结果点击进入详情页是否稳定", "验证搜索到详情的路由链路", "失败"],
    ],
    "详情页": [
        ["详情页打开", "DETAIL-001", "从首页推荐卡片进入详情页，检查 URL 和核心内容", "验证详情路由跳转稳定性", "失败"],
        ["核心内容可见", "DETAIL-002", "详情页主体、标题或描述等核心内容是否可见", "验证详情页内容稳定性", "通过"],
        ["主图真实加载", "DETAIL-003", "检查详情页图片资源是否真实加载", "发现图片懒加载或 CDN 资源问题", "失败"],
        ["标题或描述非空", "DETAIL-004", "标题、描述或 body 内容是否可追踪", "验证详情数据完整性", "通过"],
        ["HEX 色值格式", "DETAIL-005", "如果存在 HEX 色值，校验 #RRGGBB 格式", "验证颜色数据格式完整性", "通过"],
        ["刷新后稳定", "DETAIL-006", "详情页 refresh 后核心内容是否仍可见", "验证刷新稳定性", "通过"],
        ["返回来源页", "DETAIL-007", "从详情页返回首页或来源页是否稳定", "验证路由返回稳定性", "失败"],
        ["详情快照追踪", "DETAIL-008", "记录详情页 title、url、readyState、body_text_length", "为失败定位提供结构化证据", "失败"],
    ],
    "导航": [
        ["推荐路由直接加载", "NAV-LOAD-001", "/recommends 路由核心区域加载", "验证基础路由加载", "通过"],
        ["图片路由直接加载", "NAV-LOAD-002", "/photos 路由加载或认证重定向可追踪", "验证图片页路由状态", "通过"],
        ["专辑路由直接加载", "NAV-LOAD-003", "/albums 路由加载或认证重定向可追踪", "验证专辑页路由状态", "通过"],
        ["点击图片导航", "NAV-JUMP-001", "点击导航栏图片入口后 URL 和页面状态稳定", "验证点击跳转稳定性", "通过"],
        ["点击专辑导航", "NAV-JUMP-002", "点击导航栏专辑入口后 URL 和页面状态稳定", "验证 Selenium 超时兜底后的路由稳定性", "通过"],
        ["back 恢复", "NAV-HISTORY-001", "导航跳转后浏览器 back 是否恢复上一页", "验证历史记录返回", "通过"],
        ["forward 恢复", "NAV-HISTORY-002", "back 后再 forward 是否恢复目标页", "验证浏览器前进状态", "通过"],
    ],
    "登录": [
        ["登录入口可见", "AUTH-LOGIN-001", "首页登录入口是否可见", "验证认证入口稳定性", "通过"],
        ["统一认证页加载", "AUTH-LOGIN-002", "登录入口进入 /auth/login 后 QQ/微博/GitHub 第三方认证入口是否加载", "不依赖真实账号，验证统一认证页状态", "通过"],
        ["第三方认证入口追踪", "AUTH-LOGIN-003", "QQ/微博/GitHub 认证入口是否可采集、可追踪", "验证认证页结构可采集", "通过"],
        ["无本地表单状态稳定性", "AUTH-LOGIN-004", "无本地账号密码表单时认证页核心区域是否稳定", "验证框架能识别 third_party_auth_only 场景", "通过"],
        ["本地提交跳过可追踪", "AUTH-LOGIN-005", "无本地提交按钮时是否明确记录跳过提交并保持页面稳定", "避免把第三方认证页误写成本地表单提交", "通过"],
        ["返回首页稳定性", "AUTH-LOGIN-006", "从登录页返回首页是否稳定", "验证认证路由返回能力", "失败"],
    ],
    "注册": [
        ["注册入口可见", "AUTH-REG-001", "首页注册入口是否可见", "验证注册入口稳定性", "通过"],
        ["统一认证页加载", "AUTH-REG-002", "注册入口进入统一第三方认证页后是否稳定加载", "不做真实注册，只验证入口页面", "通过"],
        ["第三方认证入口追踪", "AUTH-REG-003", "QQ/微博/GitHub 认证入口是否可采集、可追踪", "验证认证页结构稳定性", "通过"],
        ["无本地注册表单状态稳定性", "AUTH-REG-004", "无本地注册表单时统一认证页核心区域是否稳定", "验证 third_party_auth_only 场景", "通过"],
        ["本地提交跳过可追踪", "AUTH-REG-005", "无本地提交按钮时是否明确记录跳过提交并保持页面稳定", "避免把统一认证页误写成注册表单提交", "通过"],
    ],
    "Trace": [
        ["trace 字段 schema", "TRACE-SCHEMA-001", "case_id、dimension、actual、final_url、failed_images 等字段是否定义", "保证结果结构统一", "通过"],
        ["trace JSON 可读", "TRACE-JSON-001", "JSON 文件是否存在并可读取", "支撑论文统计分析", "通过"],
        ["trace CSV 可读", "TRACE-CSV-001", "CSV 文件是否存在并可读取", "支撑 Excel/表格统计", "通过"],
    ],
}


MODULE_ORDER = ["首页", "搜索", "详情页", "导航", "登录", "注册", "Trace"]
MODULE_BY_NODE_KEYWORD = {
    "test_home_stability.py": "首页",
    "test_search_stability.py": "搜索",
    "test_detail_stability.py": "详情页",
    "test_nav_route_stability.py": "导航",
    "test_auth_entry_stability.py": "登录",
    "test_auth_form_stability.py": "登录",
    "test_register_entry_stability.py": "注册",
    "test_register_form_stability.py": "注册",
    "test_traceability.py": "Trace",
}


def load_results() -> dict[str, str]:
    trace_path = ROOT / "reports" / "trace" / "trace.csv"
    if not trace_path.exists():
        return {}
    with trace_path.open("r", encoding="utf-8-sig", newline="") as f:
        return {row["case_id"]: row["result"] for row in csv.DictReader(f)}


def load_trace_rows() -> list[dict]:
    trace_path = ROOT / "reports" / "trace" / "trace.csv"
    if not trace_path.exists():
        return []
    with trace_path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def module_for_nodeid(nodeid: str) -> str:
    for keyword, module_name in MODULE_BY_NODE_KEYWORD.items():
        if keyword in nodeid:
            return module_name
    return "其他"


def build_module_summary() -> list[list]:
    counters = defaultdict(Counter)
    for row in load_trace_rows():
        module_name = module_for_nodeid(row.get("nodeid", ""))
        counters[module_name][row.get("result", "")] += 1

    summary = []
    for module_name in MODULE_ORDER:
        counter = counters[module_name]
        total = sum(counter.values())
        passed = counter.get("passed", 0)
        failed = counter.get("failed", 0)
        pass_rate = f"{passed / total * 100:.1f}%" if total else ""
        summary.append([module_name, total, passed, failed, pass_rate])
    return summary


def case_ids_from_text(value: str) -> list[str]:
    return re.findall(r"[A-Z]+(?:-[A-Z]+)*-\d{3}", value or "")


def display_result_for_case_ids(case_ids: list[str], results: dict[str, str], fallback: str) -> str:
    if not case_ids:
        return fallback
    states = [results.get(case_id, "") for case_id in case_ids]
    if any(state == "failed" for state in states):
        return "失败"
    if states and all(state == "passed" for state in states):
        return "通过"
    if any(state == "passed" for state in states):
        return "部分通过"
    return fallback


def module_test_points_with_results() -> dict[str, list[list]]:
    results = load_results()
    modules = {}
    for module_name, rows in MODULE_TEST_POINTS.items():
        next_rows = []
        for row in rows:
            updated = list(row)
            case_ids = case_ids_from_text(updated[1])
            updated[-1] = display_result_for_case_ids(case_ids, results, updated[-1])
            next_rows.append(updated)
        modules[module_name] = next_rows
    return modules


def safe_xml(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def col_name(index: int) -> str:
    result = ""
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def sheet_xml(rows, title: str, widths: list[int], result_col: int | None = None) -> str:
    all_rows = [[title], [f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"], [], *rows]
    max_cols = max(len(row) for row in all_rows)
    merge_ref = f"A1:{col_name(max_cols)}1"
    header_row_idx = 4

    cols_xml = "".join(
        f'<col min="{idx}" max="{idx}" width="{width}" customWidth="1"/>'
        for idx, width in enumerate(widths, start=1)
    )

    row_xml = []
    for r_idx, row in enumerate(all_rows, start=1):
        cells = []
        for c_idx in range(1, max_cols + 1):
            value = row[c_idx - 1] if c_idx <= len(row) else ""
            ref = f"{col_name(c_idx)}{r_idx}"
            style = 6
            if r_idx == 1:
                style = 1
            elif r_idx == 2:
                style = 7
            elif r_idx == header_row_idx:
                style = 2
            elif result_col and c_idx == result_col and str(value).lower() in {"passed", "通过"}:
                style = 4
            elif result_col and c_idx == result_col and str(value).lower() in {"failed", "失败", "部分失败"}:
                style = 5
            elif isinstance(value, (int, float)):
                style = 8

            if isinstance(value, (int, float)):
                cells.append(f'<c r="{ref}" s="{style}"><v>{value}</v></c>')
            else:
                cells.append(
                    f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{safe_xml(value)}</t></is></c>'
                )
        row_height = 30 if r_idx == 1 else 24 if r_idx == header_row_idx else 36 if r_idx > header_row_idx else 22
        row_xml.append(f'<row r="{r_idx}" ht="{row_height}" customHeight="1">{"".join(cells)}</row>')

    data_end = len(all_rows)
    auto_filter = f'A{header_row_idx}:{col_name(max_cols)}{data_end}'
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheetViews>
    <sheetView showGridLines="0" workbookViewId="0">
      <pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/>
      <selection pane="bottomLeft" activeCell="A5" sqref="A5"/>
    </sheetView>
  </sheetViews>
  <cols>{cols_xml}</cols>
  <sheetData>{"".join(row_xml)}</sheetData>
  <mergeCells count="1"><mergeCell ref="{merge_ref}"/></mergeCells>
  <autoFilter ref="{auto_filter}"/>
</worksheet>'''


def styles_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="5">
    <font><sz val="11"/><name val="Microsoft YaHei"/></font>
    <font><b/><sz val="16"/><color rgb="FFFFFFFF"/><name val="Microsoft YaHei"/></font>
    <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Microsoft YaHei"/></font>
    <font><b/><sz val="11"/><color rgb="FF166534"/><name val="Microsoft YaHei"/></font>
    <font><b/><sz val="11"/><color rgb="FF991B1B"/><name val="Microsoft YaHei"/></font>
  </fonts>
  <fills count="8">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF172033"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF2F9F73"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF7F8FA"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE5F5ED"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFDEAEA"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFEFF6FF"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border><left style="thin"><color rgb="FFDDE3EA"/></left><right style="thin"><color rgb="FFDDE3EA"/></right><top style="thin"><color rgb="FFDDE3EA"/></top><bottom style="thin"><color rgb="FFDDE3EA"/></bottom><diagonal/></border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="9">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="3" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="7" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
  </cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>'''


def workbook_xml(sheet_names: list[str]) -> str:
    sheets = "".join(
        f'<sheet name="{safe_xml(name)}" sheetId="{idx}" r:id="rId{idx}"/>'
        for idx, name in enumerate(sheet_names, start=1)
    )
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>{sheets}</sheets>
</workbook>'''


def workbook_rels(sheet_count: int) -> str:
    rels = [
        f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
        for idx in range(1, sheet_count + 1)
    ]
    rels.append(
        f'<Relationship Id="rId{sheet_count + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(rels)}</Relationships>'''


def content_types(sheet_count: int) -> str:
    sheets = "".join(
        f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for idx in range(1, sheet_count + 1)
    )
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
  {sheets}
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>'''


def root_rels() -> str:
    return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>'''


def core_props() -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:creator>ColorHub 自动化测试框架</dc:creator>
  <cp:lastModifiedBy>ColorHub 自动化测试框架</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>
</cp:coreProperties>'''


def app_props(sheet_names: list[str]) -> str:
    titles = "".join(f"<vt:lpstr>{safe_xml(name)}</vt:lpstr>" for name in sheet_names)
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Microsoft Excel</Application>
  <DocSecurity>0</DocSecurity>
  <ScaleCrop>false</ScaleCrop>
  <HeadingPairs><vt:vector size="2" baseType="variant"><vt:variant><vt:lpstr>Worksheets</vt:lpstr></vt:variant><vt:variant><vt:i4>{len(sheet_names)}</vt:i4></vt:variant></vt:vector></HeadingPairs>
  <TitlesOfParts><vt:vector size="{len(sheet_names)}" baseType="lpstr">{titles}</vt:vector></TitlesOfParts>
</Properties>'''


def write_xlsx(path: Path, sheets: list[dict]):
    sheet_names = [sheet["name"] for sheet in sheets]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types(len(sheets)))
        zf.writestr("_rels/.rels", root_rels())
        zf.writestr("docProps/core.xml", core_props())
        zf.writestr("docProps/app.xml", app_props(sheet_names))
        zf.writestr("xl/workbook.xml", workbook_xml(sheet_names))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels(len(sheets)))
        zf.writestr("xl/styles.xml", styles_xml())
        for idx, sheet in enumerate(sheets, start=1):
            zf.writestr(
                f"xl/worksheets/sheet{idx}.xml",
                sheet_xml(sheet["rows"], sheet["title"], sheet["widths"], sheet.get("result_col")),
            )


def with_results():
    results = load_results()
    rows = [["序号", "模块", "case_id", "测试点", "dimension", "输入", "预期状态", "当前结果"]]
    for row in ALL_CASES:
        rows.append([*row, results.get(row[2], "")])
    return rows


def write_csv_sources():
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    module_summary = build_module_summary()
    module_points = module_test_points_with_results()

    def write_csv_file(path: Path, rows: list[list]):
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(rows)

    write_csv_file(SOURCE_DIR / "all_cases.csv", with_results())
    write_csv_file(SOURCE_DIR / "module_summary.csv", [["模块", "用例数", "通过", "失败", "通过率"], *module_summary])

    module_file_names = {
        "首页": "module_home.csv",
        "搜索": "module_search.csv",
        "详情页": "module_detail.csv",
        "导航": "module_nav.csv",
        "登录": "module_auth.csv",
        "注册": "module_register.csv",
        "Trace": "module_traceability.csv",
    }
    for module_name, rows in module_points.items():
        write_csv_file(
            SOURCE_DIR / module_file_names[module_name],
            [["测试点", "覆盖用例", "验证内容", "作用", "当前结果"], *rows],
        )


def style_openpyxl_sheet(ws, title: str, widths: list[int], result_col: int | None = None):
    max_row = ws.max_row
    max_col = ws.max_column
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    ws.auto_filter.ref = f"A4:{get_column_letter(max_col)}{max_row}"

    title_fill = PatternFill("solid", fgColor="172033")
    header_fill = PatternFill("solid", fgColor="2F9F73")
    meta_fill = PatternFill("solid", fgColor="EFF6FF")
    pass_fill = PatternFill("solid", fgColor="E5F5ED")
    fail_fill = PatternFill("solid", fgColor="FDEAEA")
    border = Border(
        left=Side(style="thin", color="DDE3EA"),
        right=Side(style="thin", color="DDE3EA"),
        top=Side(style="thin", color="DDE3EA"),
        bottom=Side(style="thin", color="DDE3EA"),
    )

    ws["A1"] = title
    ws["A1"].fill = title_fill
    ws["A1"].font = Font(name="Microsoft YaHei", size=16, bold=True, color="FFFFFF")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    for cell in ws[2]:
        cell.fill = meta_fill
        cell.font = Font(name="Microsoft YaHei", size=10, color="697386")

    for cell in ws[4]:
        cell.fill = header_fill
        cell.font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row in ws.iter_rows(min_row=1, max_row=max_row, max_col=max_col):
        for cell in row:
            cell.border = border
            if cell.row > 4:
                cell.font = Font(name="Microsoft YaHei", size=10)
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            elif cell.row not in (1, 4):
                cell.font = Font(name="Microsoft YaHei", size=10)
                cell.alignment = Alignment(vertical="center", wrap_text=True)

    if result_col:
        for row in range(5, max_row + 1):
            cell = ws.cell(row=row, column=result_col)
            value = str(cell.value or "").lower()
            if value in {"passed", "通过"}:
                cell.fill = pass_fill
                cell.font = Font(name="Microsoft YaHei", size=10, bold=True, color="166534")
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif value in {"failed", "失败", "部分失败"}:
                cell.fill = fail_fill
                cell.font = Font(name="Microsoft YaHei", size=10, bold=True, color="991B1B")
                cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    for row_idx in range(5, max_row + 1):
        ws.row_dimensions[row_idx].height = 38


def _save_workbook_with_fallback(wb: Workbook, path: Path) -> Path:
    try:
        wb.save(path)
        return path
    except PermissionError:
        fallback = path.with_name(f"{path.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{path.suffix}")
        wb.save(fallback)
        print(f"[excel tables] {path.name} is locked; wrote {fallback.name} instead")
        return fallback


def write_openpyxl_workbook(path: Path, sheets: list[dict]) -> Path:
    wb = Workbook()
    default = wb.active
    wb.remove(default)

    for spec in sheets:
        ws = wb.create_sheet(spec["name"])
        max_cols = max(len(row) for row in spec["rows"])
        ws.append([spec["title"]] + [""] * (max_cols - 1))
        ws.append([f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"] + [""] * (max_cols - 1))
        ws.append([""] * max_cols)
        for row in spec["rows"]:
            ws.append(row)
        style_openpyxl_sheet(ws, spec["title"], spec["widths"], spec.get("result_col"))

    actual_path = _save_workbook_with_fallback(wb, path)
    load_workbook(actual_path).close()
    return actual_path


def module_sheets():
    module_summary = build_module_summary()
    module_points = module_test_points_with_results()
    sheets = [
        {
            "name": "模块汇总",
            "title": "ColorHub 各模块测试结果汇总",
            "rows": [["模块", "用例数", "通过", "失败", "通过率"], *module_summary],
            "widths": [18, 12, 12, 12, 14],
            "result_col": None,
        }
    ]
    for name, rows in module_points.items():
        sheets.append(
            {
                "name": name,
                "title": f"ColorHub {name}模块功能测试点表",
                "rows": [["测试点", "覆盖用例", "验证内容", "作用", "当前结果"], *rows],
                "widths": [24, 36, 52, 46, 14],
                "result_col": 5,
            }
        )
    return sheets


def verify_xlsx(path: Path):
    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        required = {"[Content_Types].xml", "xl/workbook.xml", "xl/styles.xml"}
        missing = required - names
        if missing:
            raise RuntimeError(f"{path.name} missing parts: {sorted(missing)}")
        worksheet_count = len([name for name in names if name.startswith("xl/worksheets/sheet")])
        if worksheet_count == 0:
            raise RuntimeError(f"{path.name} has no worksheets")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv_sources()
    all_path = OUTPUT_DIR / "ColorHub_全量测试用例表.xlsx"
    module_path = OUTPUT_DIR / "ColorHub_模块功能测试点表.xlsx"

    actual_all_path = write_openpyxl_workbook(
        all_path,
        [
            {
                "name": "全量测试用例",
                "title": "ColorHub 全量测试用例表",
                "rows": with_results(),
                "widths": [8, 12, 22, 32, 28, 24, 44, 12],
                "result_col": 8,
            }
        ],
    )
    actual_module_path = write_openpyxl_workbook(module_path, module_sheets())

    print(actual_all_path)
    print(actual_module_path)


if __name__ == "__main__":
    main()
