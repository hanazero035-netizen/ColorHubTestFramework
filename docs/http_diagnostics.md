# HTTP 诊断机制说明

HTTP 诊断是本项目的辅助证据层，用于对 Selenium 失败后的 URL 和资源状态进行复核。它不是独立接口测试体系，也不替代 UI 自动化测试。

## 1. 作用定位

HTTP 诊断主要用于回答以下问题：

- 失败用例最终 URL 是否仍可访问。
- 是否出现认证重定向。
- 是否收到 HTTP 响应。
- Content-Type 是否符合预期。
- 是否存在连接、URL、SSL、超时或 5xx 等强网络异常信号。

## 2. 自动生成时机

全量运行结束时，`conftest.py` 会调用 `utils/http_diagnostics.py`，基于当前 `TRACE_RECORDS` 中的失败用例自动生成：

```text
reports/http_diagnostics.json
reports/http_diagnostics.csv
reports/http_diagnostics_report.html
```

不需要手动运行。

## 3. 当前最终运行观察

本次最终全量运行中，HTTP 诊断为部分失败 URL 提供复核证据。多数失败 URL 能收到 200 响应，但其中一些 URL 复核时显示进入登录页，说明失败更适合归因为认证重定向或访问策略影响，而不是简单网络不可达。

## 4. 论文写法

建议这样写：

> 框架在 Selenium UI 自动化结果之外增加 HTTP 复核层，对失败用例的 final_url 进行状态码、重定向和响应类型检查。该层用于辅助判断失败是否与认证重定向、网络异常或资源加载状态有关，但不作为完整接口测试结果统计。

避免写成：

- “本项目完成了完整接口自动化测试。”
- “HTTP 200 即证明 UI 功能正常。”
- “HTTP 失败必然说明网站业务存在缺陷。”
