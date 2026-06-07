from __future__ import annotations

import csv
import json
import re
import zipfile
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SUMMARY_PATH = ROOT / "reports" / "latest_run_summary.json"
MODULE_SUMMARY_PATH = ROOT / "reports" / "excel_tables" / "source_csv" / "module_summary.csv"
FAILURE_PATH = ROOT / "reports" / "failure_analysis.csv"
MD_OUT = DOCS / "ColorHub项目论文修改总材料.md"
DOCX_OUT = DOCS / "ColorHub项目论文修改总材料.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def md_table(headers: list[str], rows: list[list[object]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        cells = []
        for cell in row:
            cells.append(str(cell).replace("\n", " ").replace("|", " / "))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def short_text(text: str, max_len: int = 88) -> str:
    value = re.sub(r"\s+", " ", text or "").strip()
    if len(value) <= max_len:
        return value
    return value[: max_len - 1] + "…"


def build_markdown() -> str:
    summary = read_json(SUMMARY_PATH)
    module_rows = read_csv(MODULE_SUMMARY_PATH)
    failure_rows = read_csv(FAILURE_PATH)

    result_counts = summary.get("result_counts", {})
    passed = int(result_counts.get("passed", 0))
    failed = int(result_counts.get("failed", 0))
    collected = int(summary.get("collected_count", passed + failed))
    pass_rate = f"{passed / collected * 100:.1f}%" if collected else "0.0%"

    category_counts = Counter(row.get("category", "未分类") for row in failure_rows)
    confidence_counts = Counter(row.get("confidence", "未标注") for row in failure_rows)

    artifact_rows = []
    artifact_names = {
        "console_log": "全量控制台日志",
        "html_report": "pytest HTML 报告",
        "dashboard_report": "稳定性 dashboard",
        "trace_csv": "trace 可追溯 CSV",
    }
    for key, item in summary.get("artifacts", {}).items():
        artifact_rows.append(
            [
                artifact_names.get(key, key),
                item.get("path", ""),
                "是" if item.get("exists") else "否",
                "是" if item.get("current_run") else "否",
                item.get("last_write_time", ""),
            ]
        )

    module_table_rows = [
        [row["模块"], row["用例数"], row["通过"], row["失败"], row["通过率"]]
        for row in module_rows
    ]

    failure_detail_rows = []
    for row in failure_rows:
        failure_detail_rows.append(
            [
                row.get("case_id", ""),
                row.get("dimension", ""),
                row.get("category", ""),
                row.get("confidence", ""),
                short_text(row.get("final_url", ""), 56),
                short_text(row.get("conclusion", ""), 82),
                short_text(row.get("paper_wording", ""), 88),
            ]
        )

    source_file_rows = [
        ["基础层", "base/base_page.py", "封装等待、元素查找、点击、输入、截图等浏览器通用能力"],
        ["页面对象层", "pages/*.py", "集中维护页面定位器和页面元素描述"],
        ["页面操作层", "handles/*.py", "把页面操作流程从测试断言中拆出，降低重复代码"],
        ["测试用例层", "tests/test_*_stability.py", "组织 55 条核心稳定性用例和 trace 自检"],
        ["数据层", "data/*.yaml", "维护搜索、详情、导航、登录、注册等测试数据"],
        ["配置层", "config/settings.yaml", "维护浏览器类型、驱动路径、基础 URL 和超时配置"],
        ["pytest 全局流程", "conftest.py", "管理 driver、trace、截图、HTTP 诊断、失败归因、dashboard 和 Excel 自动生成"],
        ["全量入口", "tools/run_full_stability_tests.py", "校验用例数量、清理旧产物、执行全量、写日志和最终摘要"],
        ["Excel 生成", "tools/build_excel_tables.py", "基于 trace 和模块统计生成最终 Excel 表格"],
        ["失败归因工具", "utils/failure_analyzer.py", "合并 trace、HTTP 诊断、浏览器快照和截图元数据进行自动归因"],
        ["HTTP 诊断工具", "utils/http_diagnostics.py", "复核 final_url、截图资源、状态码、重定向和网络异常"],
        ["浏览器快照工具", "utils/browser_state_recorder.py", "失败时采集浏览器运行环境状态"],
        ["稳定性仪表盘", "utils/stability_dashboard.py", "生成最终 dashboard 和报告入口"],
    ]

    major_artifacts = [
        ["最终运行摘要", "reports/latest_run_summary.json", "记录入口命令、运行时间、退出码、用例数量和产物新鲜度"],
        ["全量终端日志", "reports/full_run_console.log", "保存完整控制台输出，便于复核最终运行过程"],
        ["pytest HTML 报告", "reports/colorhub_stability_report.html", "pytest 原始测试结果和失败详情"],
        ["稳定性仪表盘", "reports/colorhub_stability_dashboard.html", "汇总模块结果、失败证据和报告入口"],
        ["trace 记录", "reports/trace/trace.csv", "用例级过程记录，支撑可追溯性分析"],
        ["失败归因", "reports/failure_analysis.csv", "输出失败类别、置信度、证据结论和论文口径"],
        ["HTTP 诊断", "reports/http_diagnostics.csv", "复核 final_url、状态码、重定向和资源异常"],
        ["浏览器状态快照", "reports/browser_state_snapshots.csv", "记录失败时 URL、标题、readyState、广告 iframe 和浮层信号"],
        ["全量测试用例表", "reports/excel_tables/ColorHub_全量测试用例表.xlsx", "用于论文附录或测试用例设计说明"],
        ["模块功能测试点表", "reports/excel_tables/ColorHub_模块功能测试点表.xlsx", "用于展示模块覆盖范围和通过率"],
    ]

    parts: list[str] = []
    parts.append("# ColorHub 自动化测试项目论文修改总材料")
    parts.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    parts.append("")
    parts.append("本文档用于上传给 ChatGPT，辅助修改本科毕业论文第四章和第五章。它不是普通运行报告，而是对整个项目的设计、实现、自动化链路、实验结果、失败证据和论文表述口径的完整总结。")

    parts.append("## 1. 项目一句话定位")
    parts.append("本项目是一个基于 Selenium、pytest 和 Page Object 模式实现的 ColorHub 网站 UI 自动化测试框架。项目的重点不只是执行测试脚本，而是搭建一套从用例执行、过程记录、失败截图、HTTP 诊断、浏览器状态快照、失败自动归因、HTML/Excel 报告生成到论文材料沉淀的完整自动化证据链。")

    parts.append("## 2. 本项目最值得体现的框架优点")
    parts.append("论文和答辩中应重点体现：这个项目不是零散 Selenium 脚本，而是一个经过分层设计、证据链设计和自动化收口的测试框架。")
    for item in [
        "分层细致：项目拆分为基础层、页面对象层、页面操作层、测试用例层、测试数据层、诊断工具层、报告生成层和全量运行入口层。",
        "执行细致：统一入口会先校验核心用例数量，再清理旧产物，之后执行全量测试并生成当前运行摘要。",
        "证据细致：失败时不只保存截图，还会记录 trace、final_url、HTTP 复核、浏览器状态快照、广告 iframe/浮层信号和截图元数据。",
        "归因细致：失败分析不会简单写 failed，而是自动输出归因类别、置信度、证据结论、论文建议口径和后续优化动作。",
        "报告细致：同一次运行会生成 pytest HTML、稳定性 dashboard、CSV/JSON 诊断文件、Excel 测试用例表和模块功能测试点表。",
        "防污染机制细致：局部 pytest 只用于调试，最终结果只认 tools/run_full_stability_tests.py，避免半更新报告混入论文数据。",
        "论文支撑细致：docs 目录专门整理第四章、第五章写法，reports 目录保留可复核的最终实验产物。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 3. 项目最终冻结状态")
    parts.append(
        md_table(
            ["指标", "结果"],
            [
                ["最终全量运行入口", "python tools/run_full_stability_tests.py"],
                ["运行开始时间", summary.get("start_time", "")],
                ["运行结束时间", summary.get("end_time", "")],
                ["总耗时", f"{summary.get('duration_seconds', '')} 秒"],
                ["预期核心用例数", summary.get("expected_count", "")],
                ["实际收集用例数", collected],
                ["通过用例数", passed],
                ["失败用例数", failed],
                ["通过率", pass_rate],
                ["pytest 退出码", summary.get("exit_code", "")],
                ["是否清理旧产物", "是" if summary.get("cleanup_enabled") else "否"],
            ],
        )
    )
    parts.append("说明：pytest 退出码为 1 是因为最终真实运行中存在失败用例，不代表框架执行失败。论文中应表述为：框架成功完成全流程自动化执行，并真实记录 43 条通过、12 条失败。")

    parts.append("## 4. 技术栈与设计模式")
    parts.append(
        md_table(
            ["技术/模式", "项目中的作用"],
            [
                ["Python", "项目主语言，负责测试脚本、报告生成、诊断分析和工具脚本"],
                ["Selenium WebDriver", "驱动真实浏览器执行 UI 自动化测试"],
                ["pytest", "组织测试用例、夹具、断言、会话级收尾流程和 HTML 报告生成"],
                ["Page Object", "把页面定位、页面操作和测试断言分层，降低维护成本"],
                ["YAML 数据驱动", "把测试输入数据从代码中拆出，便于扩展和维护"],
                ["CSV/JSON", "保存 trace、HTTP 诊断、失败归因和浏览器状态快照"],
                ["HTML Dashboard", "提供最终稳定性结果和证据入口"],
                ["openpyxl", "生成 Excel 全量测试用例表和模块功能测试点表"],
            ],
        )
    )

    parts.append("## 5. 项目目录与核心职责")
    parts.append(md_table(["层次/目录", "关键文件", "职责"], source_file_rows))

    parts.append("## 6. 核心自动化链路")
    parts.append("最终全量运行只推荐使用以下入口：")
    parts.append("```powershell\npython tools/run_full_stability_tests.py\n```")
    parts.append("这个入口的意义是保证最终证据链来自同一次完整运行，而不是被局部 pytest 调试结果污染。")
    for item in [
        "校验核心稳定性用例数量是否为 55 条。",
        "清理旧截图、旧 trace、旧 HTTP 诊断、旧失败归因、旧 dashboard 和旧摘要。",
        "执行首页、搜索、详情页、导航、登录入口、注册入口和 trace 自检等全量用例。",
        "运行过程中实时写入 reports/full_run_console.log。",
        "pytest 生成 reports/colorhub_stability_report.html。",
        "conftest.py 在 session 结束时汇总 trace、HTTP 诊断、浏览器快照、失败归因、dashboard 和 Excel 表格。",
        "tools/run_full_stability_tests.py 写入 reports/latest_run_summary.json，用于证明最终产物来自当前运行。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 7. 测试模块覆盖范围")
    parts.append(
        md_table(
            ["模块", "覆盖内容"],
            [
                ["首页", "首页加载、搜索入口、推荐区、首条推荐、推荐链接和图片懒加载"],
                ["搜索", "关键词搜索、数据驱动搜索、多关键词连续搜索、大小写兼容、搜索结果图片和详情跳转"],
                ["详情页", "详情页打开、核心内容展示、正文非空、返回恢复等"],
                ["导航", "顶部导航、图片页、专辑页、路由跳转和链接有效性"],
                ["登录入口", "登录入口可见性、跳转、认证页状态、返回首页"],
                ["注册入口", "注册入口可见性、跳转、页面可达性"],
                ["Trace", "trace 文件生成、字段完整性、结果可追溯性自检"],
            ],
        )
    )

    parts.append("## 8. 最终模块结果统计")
    parts.append(md_table(["模块", "用例数", "通过", "失败", "通过率"], module_table_rows))
    parts.append("结果解读：导航、注册和 Trace 模块全部通过；首页和登录入口仅有少量失败；搜索和详情页受目标网站认证重定向、广告/浮层、资源加载或页面状态变化影响较明显，是失败项主要集中区域。")

    parts.append("## 9. 最终报告与证据产物")
    parts.append(md_table(["产物", "路径", "说明"], major_artifacts))
    parts.append("latest_run_summary.json 中的当前运行产物校验：")
    parts.append(md_table(["产物", "路径", "存在", "属于当前运行", "最后更新时间"], artifact_rows))

    parts.append("## 10. 失败归因总体结论")
    parts.append("本项目没有回避失败用例，而是保留真实运行结果，并通过多源证据自动归因。失败结果不应写成“网站存在 12 个业务缺陷”，更适合写成“自动化运行中观测到的页面状态差异和运行环境影响”。")
    parts.append("失败类别统计：")
    parts.append(md_table(["失败归因类别", "数量"], [[cat, count] for cat, count in category_counts.most_common()]))
    parts.append("置信度统计：")
    parts.append(md_table(["置信度", "数量"], [[level or "未标注", count] for level, count in confidence_counts.most_common()]))

    parts.append("## 11. 失败用例逐条论文口径")
    parts.append(md_table(["Case ID", "维度", "归因类别", "置信度", "最终 URL", "证据结论", "论文建议口径"], failure_detail_rows))

    parts.append("## 12. 失败证据链设计")
    for item in [
        "trace.csv：记录 case_id、dimension、result、actual、final_url、screenshot_path 等字段。",
        "失败截图：保存失败发生时的页面视觉状态。",
        "HTTP 诊断：复核 final_url 和失败资源的 HTTP 状态、Content-Type、响应接收情况和网络异常。",
        "浏览器状态快照：记录失败时 URL、title、readyState、User-Agent、窗口大小、cookie/storage 数量、广告 iframe、浮层和弹窗信号。",
        "失败自动归因：合并 trace、HTTP、快照和截图元数据，输出归因类别、置信度、证据结论和论文建议口径。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 13. 论文中推荐的失败表述")
    parts.append("> 本次实验中，框架共执行 55 条核心稳定性测试用例，其中 43 条通过、12 条失败，通过率为 78.2%。失败项主要集中在搜索与详情链路，自动归因结果显示失败多与认证重定向、访问策略、广告或浮层干扰、第三方资源加载以及浏览器会话状态有关。框架对失败用例自动保存 trace 记录、失败截图、HTTP 复核结果和浏览器状态快照，因此失败原因能够被复核和解释。")
    parts.append("不推荐写法：")
    for item in [
        "ColorHub 网站有 12 个业务缺陷。",
        "失败全部由 Selenium 定位不稳定导致。",
        "失败结果证明目标网站持续不可用。",
        "失败截图中的广告或浮层可以在任何时间稳定复现。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 14. 第四章可写内容")
    parts.append("第四章建议写“系统设计与实现”，重点展示框架结构和工程实现。")
    parts.append(
        md_table(
            ["章节建议", "写作重点"],
            [
                ["4.1 需求分析", "说明为什么需要 UI 自动化、可追溯报告、失败证据和自动归因"],
                ["4.2 总体架构设计", "描述 base、pages、handles、tests、data、utils、tools、reports 的分层结构"],
                ["4.3 Page Object 设计", "说明页面定位层和页面操作层如何降低维护成本"],
                ["4.4 数据驱动设计", "说明 YAML 测试数据如何支撑搜索、导航、详情等模块"],
                ["4.5 trace 可追溯机制", "说明用例执行过程如何记录 case_id、输入、预期、实际、截图和 final_url"],
                ["4.6 失败诊断与自动归因", "说明 HTTP 诊断、浏览器状态快照和 failure_analyzer 的合并逻辑"],
                ["4.7 报告生成机制", "说明 pytest HTML、dashboard、CSV/JSON 和 Excel 表格的生成流程"],
                ["4.8 全量入口设计", "说明统一入口如何避免局部 pytest 运行污染最终结果"],
            ],
        )
    )

    parts.append("## 15. 第五章可写内容")
    parts.append("第五章建议写“实验设计与结果分析”，重点展示真实最终运行结果和证据链。")
    parts.append(
        md_table(
            ["章节建议", "写作重点"],
            [
                ["5.1 实验环境", "Python、Selenium、pytest、Edge/EdgeDriver、Windows 环境、目标网站 ColorHub"],
                ["5.2 实验用例设计", "说明 55 条用例覆盖首页、搜索、详情页、导航、登录、注册和 trace 自检"],
                ["5.3 实验执行过程", "说明统一入口、自动清理、执行、报告生成和摘要记录"],
                ["5.4 实验结果统计", "引用 55、43、12、78.2%、3348.558 秒和模块通过率表"],
                ["5.5 失败结果分析", "按认证重定向、广告/浮层干扰、网络或第三方资源加载影响进行分析"],
                ["5.6 可追溯性验证", "说明 trace、截图、HTTP 诊断、浏览器快照和 dashboard 如何互相印证"],
                ["5.7 实验总结", "总结框架已完成自动化执行与报告证据链，但外部网站状态会影响部分 UI 结果"],
            ],
        )
    )

    parts.append("## 16. 项目的本科毕设价值")
    for item in [
        "有清晰的分层架构，不是把所有操作写在一个脚本里。",
        "有真实全量运行结果，而不是只展示单个成功用例。",
        "有失败证据链，能解释失败，而不是简单停留在 failed 数量。",
        "有统一全量入口和产物新鲜度校验，避免实验数据混乱。",
        "有可用于论文的 Excel 表格、dashboard、HTML 报告和 docs 说明材料。",
        "有工程化意识，包括旧产物清理、日志保存、summary 记录、自动归因和可追溯自检。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 17. 项目边界与局限")
    for item in [
        "目标网站是第三方真实网站，认证策略、广告加载、第三方资源和页面路由可能随时间变化。",
        "UI 自动化依赖浏览器状态、网络环境、页面加载速度和运行时会话。",
        "失败归因属于基于证据的自动研判，不能等同于服务端内部根因分析。",
        "docs 是论文解释材料，不属于每次运行自动改写的报告目录；权威结果应以 reports 和 reports/excel_tables 为准。",
    ]:
        parts.append(f"- {item}")

    parts.append("## 18. 给 ChatGPT 修改论文时的建议提示词")
    parts.append("可以把本 Word 上传给 ChatGPT 后，使用下面这段提示：")
    parts.append(
        "```text\n"
        "你是一名本科毕业论文指导老师。请基于我上传的 ColorHub 自动化测试项目总结材料，帮我修改论文第四章“系统设计与实现”和第五章“实验设计与结果分析”。要求：\n"
        "1. 使用文档中的真实最终实验数据：55 条用例、43 条通过、12 条失败、通过率 78.2%、耗时 3348.558 秒。\n"
        "2. 不要把 12 条失败直接写成 ColorHub 网站业务缺陷，要按认证重定向、广告/浮层干扰、网络或第三方资源加载影响等证据化口径表述。\n"
        "3. 突出项目的 Selenium + pytest + Page Object 分层设计、数据驱动、trace 可追溯、HTTP 诊断、浏览器状态快照、失败自动归因、dashboard 和 Excel 报告生成。\n"
        "4. 重点体现框架搭建细致：统一入口、防止局部 pytest 污染最终数据、多源证据链、失败自动研判和论文材料沉淀。\n"
        "5. 论文语言要求正式、客观、符合本科毕业论文风格，不要夸大，不要写成产品宣传。\n"
        "6. 如果发现我论文中有旧数据或与本材料冲突的数据，请以本材料为准进行修正。\n"
        "```"
    )

    parts.append("## 19. 最终结论")
    parts.append("当前项目可以作为最终毕业设计项目提交。它已经实现测试执行与报告证据链的完整自动化，最终运行结果真实、产物完整、失败归因可复核。后续论文修改应围绕“自动化测试框架设计与实现”展开，把失败结果写成真实外部网站 UI 自动化运行中的可观测状态差异，而不是简单的业务缺陷判断。")

    return "\n\n".join(parts) + "\n"


def xml_text(text: object) -> str:
    return escape(str(text), quote=True)


def run_xml(text: str, *, bold: bool = False, code: bool = False) -> str:
    if not text:
        return ""
    font = "Consolas" if code else "Times New Roman"
    east_asia = "Consolas" if code else "宋体"
    props = [
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{east_asia}"/>',
        '<w:sz w:val="21"/>' if code else '<w:sz w:val="24"/>',
    ]
    if bold:
        props.append("<w:b/>")
    if code:
        props.append('<w:color w:val="333333"/>')
    preserve = ' xml:space="preserve"' if text[:1].isspace() or text[-1:].isspace() else ""
    return f"<w:r><w:rPr>{''.join(props)}</w:rPr><w:t{preserve}>{xml_text(text)}</w:t></w:r>"


def inline_runs(text: str, *, bold: bool = False) -> str:
    runs = []
    for part in re.split(r"(`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`"):
            runs.append(run_xml(part[1:-1], code=True))
        else:
            runs.append(run_xml(part, bold=bold))
    return "".join(runs)


def para_xml(text: str = "", *, style: str | None = None, bold: bool = False, code: bool = False) -> str:
    ppr = []
    if style:
        ppr.append(f'<w:pStyle w:val="{style}"/>')
    if code:
        ppr.append('<w:spacing w:before="80" w:after="80"/><w:shd w:fill="F6F7F9"/>')
    else:
        ppr.append('<w:spacing w:line="360" w:lineRule="auto"/>')
    content = run_xml(text, code=True) if code else inline_runs(text, bold=bold)
    return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{content}</w:p>"


def heading_xml(text: str, level: int) -> str:
    style = "Heading1" if level == 1 else "Heading2" if level == 2 else "Heading3"
    return para_xml(text, style=style)


def split_table_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def is_table_separator(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def table_xml(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    column_count = max(len(row) for row in rows)
    width = max(900, int(9200 / max(1, column_count)))
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for _ in range(column_count))
    trs = []
    for row_index, row in enumerate(rows):
        cells = []
        for col_index in range(column_count):
            text = row[col_index] if col_index < len(row) else ""
            shading = '<w:shd w:fill="EDEFF3"/>' if row_index == 0 else ""
            cells.append(
                "<w:tc>"
                "<w:tcPr>"
                f'<w:tcW w:w="{width}" w:type="dxa"/>'
                f"{shading}"
                '<w:vAlign w:val="top"/>'
                "</w:tcPr>"
                f'<w:p><w:pPr><w:spacing w:line="300" w:lineRule="auto"/></w:pPr>{inline_runs(text, bold=row_index == 0)}</w:p>'
                "</w:tc>"
            )
        trs.append(f"<w:tr>{''.join(cells)}</w:tr>")

    borders = (
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        "</w:tblBorders>"
    )
    props = (
        "<w:tblPr>"
        '<w:tblW w:w="0" w:type="auto"/>'
        "<w:tblCellMar>"
        '<w:top w:w="80" w:type="dxa"/>'
        '<w:left w:w="80" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/>'
        '<w:right w:w="80" w:type="dxa"/>'
        "</w:tblCellMar>"
        f"{borders}"
        "</w:tblPr>"
    )
    return f"<w:tbl>{props}<w:tblGrid>{grid}</w:tblGrid>{''.join(trs)}</w:tbl>"


def parse_markdown(md_text: str) -> list[str]:
    lines = md_text.splitlines()
    blocks = []
    index = 0
    in_code = False
    code_lines = []

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                blocks.append(para_xml("\n".join(code_lines), code=True))
                code_lines = []
                in_code = False
            else:
                in_code = True
            index += 1
            continue

        if in_code:
            code_lines.append(line)
            index += 1
            continue

        if not stripped:
            index += 1
            continue

        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            blocks.append(heading_xml(stripped[level:].strip(), level))
            index += 1
            continue

        if (
            index + 1 < len(lines)
            and stripped.startswith("|")
            and lines[index + 1].strip().startswith("|")
            and is_table_separator(lines[index + 1])
        ):
            rows = [split_table_row(lines[index])]
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(split_table_row(lines[index]))
                index += 1
            blocks.append(table_xml(rows))
            continue

        if stripped.startswith("- "):
            blocks.append(para_xml("• " + stripped[2:]))
            index += 1
            continue

        if stripped.startswith("> "):
            blocks.append(para_xml(stripped[2:]))
            index += 1
            continue

        blocks.append(para_xml(stripped))
        index += 1

    if code_lines:
        blocks.append(para_xml("\n".join(code_lines), code=True))

    return blocks


def styles_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W_NS}">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/>
      <w:sz w:val="24"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="280" w:after="140"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="34"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="220" w:after="110"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="29"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="180" w:after="90"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="25"/>
    </w:rPr>
  </w:style>
</w:styles>
"""


def document_xml(blocks: list[str]) -> str:
    sect = (
        '<w:sectPr>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1200" w:right="1000" w:bottom="1200" w:left="1000" w:header="720" w:footer="720" w:gutter="0"/>'
        "</w:sectPr>"
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">
  <w:body>
    {''.join(blocks)}
    {sect}
  </w:body>
</w:document>
"""


def write_docx(md_text: str, output: Path) -> None:
    blocks = parse_markdown(md_text)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as docx:
        docx.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
""",
        )
        docx.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
""",
        )
        docx.writestr("word/document.xml", document_xml(blocks))
        docx.writestr("word/styles.xml", styles_xml())


def main() -> int:
    md_text = build_markdown()
    DOCS.mkdir(parents=True, exist_ok=True)
    MD_OUT.write_text(md_text, encoding="utf-8-sig")
    write_docx(md_text, DOCX_OUT)
    print(MD_OUT)
    print(DOCX_OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
