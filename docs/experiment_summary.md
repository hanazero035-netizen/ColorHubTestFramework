# ColorHub 自动化测试实验总结

本文档基于当前最终全量运行结果整理，用于论文第 5 章“实验设计与结果分析”。本次最终全量运行时间为 2026-04-29 20:07:29 至 21:03:18，数据来源以 `reports/latest_run_summary.json`、`reports/trace/trace.csv`、`reports/colorhub_stability_dashboard.html` 为准。

## 1. 实验目标

本项目不是单纯验证 ColorHub 网站业务是否“全部正确”，而是构建并验证一个面向动态 Web 页面的稳定性自动化测试框架。实验关注以下能力：

- 能否自动加载测试数据并执行 55 条核心稳定性用例。
- 能否覆盖首页、搜索、详情页、导航、登录入口、注册入口和 trace 可追溯性。
- 能否自动记录失败截图、结构化 trace、浏览器状态快照和 HTTP 复核证据。
- 能否对失败项进行自动归因，避免只凭人工截图主观判断。
- 能否生成可用于论文和答辩的 HTML 报告、Excel 表格和控制台日志。

## 2. 实验环境

| 项目 | 内容 |
|---|---|
| 测试对象 | `https://colorhub.me/recommends` |
| 浏览器 | Microsoft Edge |
| 自动化工具 | Selenium + pytest |
| 设计模式 | Page Object + Handle 业务操作层 |
| 数据驱动 | YAML |
| 结构化结果 | JSON + CSV |
| 主要报告 | `reports/colorhub_stability_report.html`、`reports/colorhub_stability_dashboard.html` |
| 失败证据 | `reports/screenshots/`、`reports/failure_analysis.csv`、`reports/browser_state_snapshots.csv` |

## 3. 全量运行命令

最终推荐只使用统一入口运行全量测试：

```powershell
python tools/run_full_stability_tests.py
```

该入口会自动完成用例收集校验、旧产物清理、pytest 执行、控制台日志记录、trace 生成、HTTP 诊断、浏览器快照、失败自动研判、dashboard 生成和 Excel 表格刷新。

## 4. 总体结果

| 指标 | 数值 |
|---|---:|
| 收集用例数 | 55 |
| 通过用例数 | 43 |
| 失败用例数 | 12 |
| 跳过用例数 | 0 |
| 通过率 | 78.2% |
| 总耗时 | 3348.558 秒 |
| pytest 退出码 | 1 |

说明：pytest 退出码为 1 是因为存在失败用例，不代表框架产物生成失败。本次 `reports/latest_run_summary.json` 显示 console log、pytest HTML、dashboard 和 trace 均属于当前运行。

## 5. 模块结果

| 模块 | 用例数 | 通过 | 失败 | 通过率 |
|---|---:|---:|---:|---:|
| 首页 | 9 | 8 | 1 | 88.9% |
| 搜索 | 17 | 10 | 7 | 58.8% |
| 详情页 | 8 | 5 | 3 | 62.5% |
| 导航 | 7 | 7 | 0 | 100.0% |
| 登录 | 6 | 5 | 1 | 83.3% |
| 注册 | 5 | 5 | 0 | 100.0% |
| Trace | 3 | 3 | 0 | 100.0% |

## 6. 结果解读

本次失败主要集中在搜索和详情链路，导航、注册和 trace 可追溯性全部通过。失败项并不应直接写成“网站存在 12 个业务缺陷”，更适合写成自动化运行时观测到的页面状态差异，包括认证重定向、广告或浮层干扰、搜索结果为空、详情页未打开或空白页状态、返回历史恢复失败等。

实验价值不在于保证所有用例全绿，而在于框架能够自动保存失败证据并生成结构化分析材料，为论文第 5 章提供可复核的数据支撑。

## 7. 权威产物

| 产物 | 用途 |
|---|---|
| `reports/latest_run_summary.json` | 最终运行时间、命令、退出码、产物一致性 |
| `reports/full_run_console.log` | 全量运行控制台日志 |
| `reports/trace/trace.csv` | 每条用例结构化结果 |
| `reports/colorhub_stability_report.html` | pytest 原始 HTML 报告 |
| `reports/colorhub_stability_dashboard.html` | 自定义综合 dashboard |
| `reports/failure_analysis.csv` | 失败自动研判结果 |
| `reports/excel_tables/ColorHub_全量测试用例表.xlsx` | 论文用全量用例表 |
| `reports/excel_tables/ColorHub_模块功能测试点表.xlsx` | 论文用模块测试点表 |
