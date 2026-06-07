# ColorHubTestFramework Ultimate Final v8

本项目是一个基于 **Selenium + pytest + Page Object** 的 ColorHub 网站自动化测试框架，面向本科毕业设计《基于 ColorHub 网站的自动化测试框架设计与实现》的项目实现、实验验证和论文材料支撑。

当前版本已进入最终冻结状态。框架已经实现从测试执行、过程记录、失败截图、HTTP 诊断、浏览器状态快照、trace 可追溯记录、失败自动归因、HTML 报告、稳定性仪表盘到 Excel 测试表格生成的全流程自动化。

## 项目状态

最终全量运行入口：

```powershell
python tools/run_full_stability_tests.py
```

最终全量运行结果：

| 指标 | 结果 |
| --- | --- |
| 运行时间 | 2026-04-29 20:07:29 至 21:03:18 |
| 收集用例数 | 55 |
| 通过用例数 | 43 |
| 失败用例数 | 12 |
| 通过率 | 78.2% |
| 总耗时 | 3348.558 秒 |
| pytest 退出码 | 1 |

说明：退出码为 1 是因为本次真实运行中存在失败用例，不代表框架产物生成失败。`reports/latest_run_summary.json` 已记录 console log、pytest HTML、dashboard 和 trace 均来自同一次最终运行。

## 核心能力

- 使用 Selenium WebDriver 执行真实浏览器 UI 自动化测试。
- 使用 pytest 组织测试用例、夹具、断言和测试会话收尾流程。
- 使用 Page Object 分离页面定位、页面操作和测试逻辑。
- 支持首页、搜索、详情页、导航、登录入口、注册入口和 trace 可追溯性测试。
- 自动记录每条用例的模块、步骤、断言、最终 URL、截图路径和执行结果。
- 失败时自动保存截图、浏览器状态快照和 HTTP 诊断证据。
- 自动生成失败归因结果，包括归因类别、置信度、证据结论、论文建议口径和后续优化动作。
- 自动生成 pytest HTML 报告、稳定性 dashboard、CSV/JSON 诊断文件和 Excel 测试表格。
- 统一由全量入口脚本控制最终运行，避免局部 pytest 调试污染最终证据链。

## 目录结构

```text
ColorHubTestFramework_Ultimate_Final_v8/
├── base/                         # 基础页面能力封装
├── pages/                        # Page Object 页面定位层
├── handles/                      # 页面操作层
├── tests/                        # 稳定性测试用例
├── data/                         # YAML 测试数据
├── config/                       # 浏览器和驱动配置
├── utils/                        # 报告、诊断、归因、日志等工具
├── tools/                        # 全量运行、诊断检查、Excel 生成脚本
├── reports/                      # 自动生成的最终报告和证据链
├── docs/                         # 论文和答辩使用的说明材料
├── conftest.py                   # pytest 全局夹具和报告生成流程
├── pytest.ini                    # pytest 配置
├── requirements.txt              # Python 依赖
└── README.md                     # 项目说明
```

## 自动化运行机制

最终项目只推荐使用统一入口：

```powershell
python tools/run_full_stability_tests.py
```

该入口会自动完成：

1. 校验核心稳定性用例是否仍为 55 条。
2. 清理旧截图、旧 trace、旧诊断文件和旧报告。
3. 执行全量 Selenium UI 自动化测试。
4. 实时写入 `reports/full_run_console.log`。
5. 生成 pytest HTML 报告。
6. 生成 trace 可追溯记录。
7. 生成 HTTP 诊断结果。
8. 生成失败浏览器状态快照。
9. 生成失败自动归因报告。
10. 生成稳定性 dashboard。
11. 生成 Excel 测试用例表和模块功能测试点表。
12. 写入 `reports/latest_run_summary.json`，记录最终运行摘要和产物新鲜度。

直接运行 `pytest ...` 仅适合开发调试。局部 pytest 可以帮助排查单个模块，但不会被视为最终全量运行结果；最终提交和论文引用应以 `tools/run_full_stability_tests.py` 生成的产物为准。

## 安装依赖

```powershell
pip install -r requirements.txt
```

主要依赖：

| 依赖 | 用途 |
| --- | --- |
| selenium | 浏览器 UI 自动化 |
| pytest | 测试组织与执行 |
| pytest-html | HTML 测试报告 |
| pyyaml | YAML 测试数据读取 |
| openpyxl | Excel 测试表格生成 |

## 常用命令

最终全量运行：

```powershell
python tools/run_full_stability_tests.py
```

只检查用例收集数量：

```powershell
python tools/run_full_stability_tests.py --collect-only
```

保留旧报告并运行全量：

```powershell
python tools/run_full_stability_tests.py --no-clean
```

手动重建 Excel 表格：

```powershell
python tools/build_excel_tables.py
```

手动执行 HTTP 诊断自检：

```powershell
python tools/check_http_diagnostics.py
```

检查 EdgeDriver 是否能启动：

```powershell
python tools/check_edge_start.py
```

## 最终报告产物

| 文件 | 说明 |
| --- | --- |
| `reports/latest_run_summary.json` | 最终运行时间、命令、退出码、用例数量和产物新鲜度 |
| `reports/full_run_console.log` | 全量运行控制台日志 |
| `reports/colorhub_stability_report.html` | pytest HTML 原始报告 |
| `reports/colorhub_stability_dashboard.html` | 稳定性可视化 dashboard |
| `reports/trace/trace.csv` | 用例级 trace 可追溯记录 |
| `reports/failure_analysis.csv` | 失败自动归因结果 |
| `reports/http_diagnostics.csv` | HTTP 访问、重定向和资源诊断记录 |
| `reports/browser_state_snapshots.csv` | 失败时浏览器状态快照 |
| `reports/excel_tables/ColorHub_全量测试用例表.xlsx` | 全量测试用例表 |
| `reports/excel_tables/ColorHub_模块功能测试点表.xlsx` | 模块功能测试点表 |

## 测试模块

| 模块 | 覆盖内容 |
| --- | --- |
| 首页 | 首页加载、搜索入口、推荐区、首条推荐、推荐链接有效性 |
| 搜索 | 关键词搜索、数据驱动搜索、多关键词连续搜索、大小写搜索、重复执行稳定性 |
| 详情页 | 推荐项跳转详情、详情页核心内容、详情页可达性 |
| 导航 | 顶部导航、图片导航、专辑导航、页面跳转和返回链路 |
| 登录入口 | 登录入口可见性、跳转状态、认证重定向表现 |
| 注册入口 | 注册入口可见性、跳转状态、访问链路表现 |
| Trace | trace 文件生成、字段完整性、结果可追溯性自检 |

## 失败归因口径

本项目保留真实失败结果，并对失败项进行证据化归因。最新最终全量运行中的 12 条失败主要归为：

| 归因类别 | 数量 |
| --- | --- |
| 认证重定向或访问策略影响 | 9 |
| 搜索页失败时广告/浮层干扰 | 2 |
| 网络或第三方资源加载影响 | 1 |

论文中不建议把这些失败直接写成“ColorHub 网站存在 12 个业务缺陷”。更稳妥的表述是：自动化运行过程中观测到了认证重定向、广告或浮层干扰、页面空白、资源加载异常或历史路由恢复异常等状态差异，框架通过 trace、截图、HTTP 复核和浏览器状态快照对这些失败进行了可复核归因。

## 文档说明

`docs/` 目录是论文和答辩使用的解释性材料，不属于每次运行都自动改写的报告目录。最终数据仍以 `reports/` 和 `reports/excel_tables/` 为准。

| 文档 | 用途 |
| --- | --- |
| `docs/项目文档索引.md` | 项目文档入口和权威数据来源说明 |
| `docs/experiment_summary.md` | 第 5 章实验结果整理 |
| `docs/failure_analysis.md` | 失败归因和证据链说明 |
| `docs/http_diagnostics.md` | HTTP 诊断机制说明 |
| `docs/browser_state_snapshot.md` | 浏览器状态快照机制说明 |
| `docs/framework_comparison.md` | 技术选型和框架对比说明 |
| `docs/论文第四章第五章使用说明.md` | 论文第 4 章、第 5 章引用建议 |
| `docs/驱动问题快速修复说明.md` | EdgeDriver 问题排查说明 |

## 驱动配置

浏览器和驱动配置位于：

```text
config/settings.yaml
```

如果 Edge 浏览器版本和 EdgeDriver 不匹配，需要更新 `driver_path`，例如：

```yaml
browser: "edge"
driver_path: "drivers/edge/147.0.3912.72/msedgedriver.exe"
```

如果需要临时排查浏览器兼容性，也可以切换为 Chrome，并配置对应驱动。

## 项目冻结说明

当前版本已经完成最终自动化链路收口。后续若不重新运行全量测试，应保持 `reports/` 中现有最终产物不变；若重新运行全量测试，则应统一使用：

```powershell
python tools/run_full_stability_tests.py
```

论文、答辩和项目提交建议引用当前最终产物，不再混用历史报告或局部 pytest 调试结果。
