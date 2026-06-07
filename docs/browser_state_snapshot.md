# 浏览器状态快照机制说明

浏览器状态快照用于记录失败发生时的浏览器上下文，是失败自动研判的重要证据来源。

## 1. 采集时机

该机制只在用例失败时触发，由 `conftest.py` 调用 `utils/browser_state_recorder.py` 自动采集，不需要手动操作。

## 2. 输出文件

```text
reports/browser_state_snapshots.json
reports/browser_state_snapshots.csv
reports/browser_state_snapshots_report.html
```

## 3. 主要字段

| 字段 | 说明 |
|---|---|
| case_id | 失败用例编号 |
| current_url | 失败时浏览器当前 URL |
| title | 页面标题 |
| navigator_webdriver | 是否检测到自动化 webdriver 标识 |
| cookie_count | Cookie 数量 |
| local_storage_key_count | localStorage key 数量 |
| iframe_count | iframe 总数 |
| ad_iframe_count | 疑似广告 iframe 数量 |
| fixed_overlay_count | 固定浮层数量 |
| url_hash | URL hash，例如 `#google_vignette` |
| top_center_element | 屏幕中心附近的顶层元素 |
| screenshot_path | 对应失败截图路径 |

## 4. 当前项目中的价值

本次最终运行中，多条失败记录显示登录页、广告 iframe、浮层或 `#google_vignette` 信号。浏览器状态快照能证明失败发生时的页面上下文，并帮助区分“页面不可达”“认证重定向”“搜索结果为空”“被广告或浮层干扰”等情况。

## 5. 论文写法

建议写成：

> 框架在用例失败时自动采集浏览器状态快照，包括当前 URL、页面标题、iframe 数量、疑似广告 iframe、固定浮层和 URL hash 等信息。该机制为失败归因提供运行时现场证据，能够弥补仅依赖断言错误信息和截图的不足。
