# 失败用例自动研判说明

本文档说明当前项目如何分析失败用例。最新最终全量运行结果为 55 条用例、43 条通过、12 条失败，通过率 78.2%。失败分析数据来源于 `reports/failure_analysis.csv`，并结合 `reports/trace/trace.csv`、`reports/http_diagnostics.csv`、`reports/browser_state_snapshots.csv` 和失败截图。

## 1. 失败类别统计

| 自动研判类别 | 数量 | 说明 |
|---|---:|---|
| 认证重定向或访问策略影响 | 9 | 用例最终落到登录页或复核时出现认证重定向信号 |
| 搜索页失败时广告/浮层干扰 | 2 | 搜索页可达但结果/图片采集为 0，且浏览器快照记录广告 iframe 或浮层 |
| 网络或第三方资源加载影响 | 1 | 出现 `about:blank`、无 HTTP 响应或页面未成功导航等异常状态 |

## 2. 失败证据链

| 证据来源 | 文件 | 作用 |
|---|---|---|
| trace 结构化记录 | `reports/trace/trace.csv`、`reports/trace/trace.json` | 保存 case_id、dimension、actual、final_url、screenshot_path、failed_images |
| HTTP 复核 | `reports/http_diagnostics.csv`、`reports/http_diagnostics_report.html` | 复核失败 final_url 的状态码、重定向、Content-Type 和错误信息 |
| 浏览器状态快照 | `reports/browser_state_snapshots.csv`、`reports/browser_state_snapshots_report.html` | 记录失败时 URL、标题、iframe、广告 iframe、浮层、URL hash |
| 失败截图 | `reports/screenshots/` | 保存失败发生时的页面画面 |
| 自动研判报告 | `reports/failure_analysis_report.html`、`reports/failure_analysis.csv` | 输出归因类别、置信度、证据结论、论文建议口径和后续动作 |

## 3. 论文表述原则

失败结果不应写成“证明 ColorHub 网站本身持续不稳定”，也不应直接写成“系统存在 12 个业务缺陷”。更稳妥的表述是：

> 在自动化运行环境下，部分用例受到认证重定向、广告浮层、页面空白状态、搜索结果区域未稳定采集、详情页导航异常等因素影响。框架通过 trace、截图、HTTP 诊断和浏览器状态快照保留了失败发生时的证据链，并给出自动归因结果。

## 4. 需要谨慎说明的点

- `final_url` 记录的是失败结束时浏览器停留地址。
- 失败截图记录的是失败发生时的页面状态。
- 广告 iframe、插屏、`#google_vignette` 具有会话性和瞬时性，复访同一 URL 时不一定复现。
- HTTP 复核是辅助证据，不等同于完整接口测试。
- 对 `about:blank` 类结果，论文中应写为“详情窗口导航异常或空白页状态”，不要过度归因为网站业务缺陷。

## 5. 可引用表述

本项目在传统 Selenium UI 自动化测试结果之外增加了失败自动研判机制。该机制以 trace 记录为核心，结合失败用例的 final_url、HTTP 诊断结果、浏览器状态快照和失败截图元数据，自动生成失败归因类别和证据说明。实验中 12 条失败用例并不直接证明目标网站业务长期不稳定，而是说明自动化运行时存在认证重定向、广告或浮层干扰、页面空白和历史路由恢复异常等可观测状态。该机制提高了失败分析的可复核性，避免仅凭人工观察截图进行主观归因。
