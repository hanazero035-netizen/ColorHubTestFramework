from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from utils.failure_analyzer import analyze_failure


def _record(**overrides):
    base = {
        "case_id": "CASE-001",
        "dimension": "search_input_tolerance",
        "result": "failed",
        "actual": '{"result_count": 0}',
        "failed_images": "",
        "final_url": "https://colorhub.me/search?tag=blue",
        "screenshot_path": "",
    }
    base.update(overrides)
    return base


def _network_http_record(**overrides):
    base = {
        "source_case_id": "CASE-001",
        "target_type": "trace_final_url",
        "status_code": "",
        "response_received": "false",
        "resource_ok": "false",
        "content_type": "",
        "error": "TimeoutError: timed out",
        "final_url": "https://colorhub.me/search?tag=blue",
    }
    base.update(overrides)
    return base


def main():
    network = analyze_failure(_record(), [_network_http_record()], {}, Path("."))
    assert network["category"] == "网络或第三方资源加载影响"
    assert "未收到 HTTP 响应" in network["network_evidence"]
    assert "不直接证明网站业务缺陷" in network["paper_wording"]

    image = analyze_failure(
        _record(
            case_id="IMG-001",
            dimension="image_lazy_load",
            actual='{"loaded_image_count": 0}',
            failed_images='["https://cdn.example.test/image.jpg"]',
            final_url="https://colorhub.me/photos/demo",
        ),
        [
            {
                "source_case_id": "IMG-001",
                "target_type": "image",
                "status_code": "200",
                "response_received": "true",
                "resource_ok": "true",
                "content_type": "image/jpeg",
                "error": "",
                "final_url": "https://cdn.example.test/image.jpg",
            }
        ],
        {},
        Path("."),
    )
    assert image["category"] == "图片资源真实加载或懒加载异常"
    assert image["network_evidence"] == "未发现明确网络/第三方资源错误"

    auth = analyze_failure(
        _record(final_url="https://colorhub.me/auth/login"),
        [
            _network_http_record(
                error="URLError: connection refused",
                final_url="https://colorhub.me/auth/login",
                redirected_to_auth="true",
            )
        ],
        {"current_url": "https://colorhub.me/auth/login", "title": "login"},
        Path("."),
    )
    assert auth["category"] == "认证重定向或访问策略影响"

    ad = analyze_failure(
        _record(),
        [_network_http_record()],
        {
            "current_url": "https://colorhub.me/search?tag=blue",
            "title": "blue",
            "ad_iframe_count": "1",
            "fixed_overlay_count": "0",
            "modal_count": "0",
        },
        Path("."),
    )
    assert ad["category"] == "搜索页失败时广告/浮层干扰"

    print("failure analyzer rule checks passed")


if __name__ == "__main__":
    main()
