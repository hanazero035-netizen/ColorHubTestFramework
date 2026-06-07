import csv
import json
from pathlib import Path


BROWSER_STATE_FIELDS = [
    "case_id",
    "dimension",
    "nodeid",
    "result",
    "current_url",
    "title",
    "user_agent",
    "navigator_webdriver",
    "cookie_count",
    "local_storage_key_count",
    "session_storage_key_count",
    "window_width",
    "window_height",
    "device_pixel_ratio",
    "url_hash",
    "iframe_count",
    "ad_iframe_count",
    "fixed_overlay_count",
    "modal_count",
    "top_center_element",
    "overlay_candidates",
    "browser",
    "screenshot_path",
    "error",
]

BROWSER_STATE_RECORDS = []


def _safe_call(default, func):
    try:
        return func(), ""
    except Exception as exc:
        return default, f"{type(exc).__name__}: {exc}"


def _execute_script(driver, script, default=""):
    try:
        return driver.execute_script(script), ""
    except Exception as exc:
        return default, f"{type(exc).__name__}: {exc}"


def collect_browser_state_snapshot(driver) -> dict:
    if not driver:
        return {"error": "driver_not_available"}

    errors = []

    current_url, error = _safe_call("", lambda: driver.current_url or "")
    if error:
        errors.append(f"current_url={error}")

    title, error = _safe_call("", lambda: driver.title or "")
    if error:
        errors.append(f"title={error}")

    user_agent, error = _execute_script(driver, "return navigator.userAgent || ''")
    if error:
        errors.append(f"user_agent={error}")

    navigator_webdriver, error = _execute_script(driver, "return navigator.webdriver")
    if error:
        errors.append(f"navigator_webdriver={error}")

    cookie_count, error = _safe_call(0, lambda: len(driver.get_cookies()))
    if error:
        errors.append(f"cookie_count={error}")

    local_storage_key_count, error = _execute_script(
        driver,
        "try { return window.localStorage ? window.localStorage.length : 0; } catch (e) { return -1; }",
        0,
    )
    if error:
        errors.append(f"local_storage_key_count={error}")

    session_storage_key_count, error = _execute_script(
        driver,
        "try { return window.sessionStorage ? window.sessionStorage.length : 0; } catch (e) { return -1; }",
        0,
    )
    if error:
        errors.append(f"session_storage_key_count={error}")

    window_size, error = _safe_call({}, lambda: driver.get_window_size() or {})
    if error:
        errors.append(f"window_size={error}")

    device_pixel_ratio, error = _execute_script(driver, "return window.devicePixelRatio || 1", 1)
    if error:
        errors.append(f"device_pixel_ratio={error}")

    page_structure, error = _execute_script(
        driver,
        """
        return (function () {
          function isVisible(el) {
            if (!el) return false;
            var style = window.getComputedStyle(el);
            if (!style || style.visibility === 'hidden' || style.display === 'none' || Number(style.opacity || 1) === 0) return false;
            var rect = el.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
          }
          function shortElement(el) {
            if (!el) return '';
            var rect = el.getBoundingClientRect();
            var style = window.getComputedStyle(el);
            var text = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').replace(/\\s+/g, ' ').trim();
            return [
              el.tagName.toLowerCase(),
              el.id ? '#' + el.id : '',
              el.className && typeof el.className === 'string' ? '.' + el.className.trim().replace(/\\s+/g, '.') : '',
              'pos=' + style.position,
              'z=' + style.zIndex,
              'rect=' + Math.round(rect.left) + ',' + Math.round(rect.top) + ',' + Math.round(rect.width) + 'x' + Math.round(rect.height),
              text ? 'text=' + text.slice(0, 80) : ''
            ].filter(Boolean).join(' ');
          }
          var iframes = Array.prototype.slice.call(document.querySelectorAll('iframe'));
          var adPattern = /(ad|ads|doubleclick|googlesyndication|google_ads|googleads|google_vignette|aswift|vignette)/i;
          var adIframes = iframes.filter(function (el) {
            var text = [
              el.src || '',
              el.id || '',
              el.name || '',
              el.title || '',
              el.className || ''
            ].join(' ');
            return adPattern.test(text) && isVisible(el);
          });
          var viewportArea = Math.max(1, window.innerWidth * window.innerHeight);
          var candidates = Array.prototype.slice.call(document.querySelectorAll('body *')).filter(function (el) {
            if (!isVisible(el)) return false;
            var style = window.getComputedStyle(el);
            var z = parseInt(style.zIndex || '0', 10);
            if (isNaN(z)) z = 0;
            var rect = el.getBoundingClientRect();
            var area = Math.max(0, rect.width * rect.height);
            return (style.position === 'fixed' || style.position === 'sticky') && z >= 100 && area >= viewportArea * 0.12;
          }).slice(0, 8);
          var modals = Array.prototype.slice.call(document.querySelectorAll('[role="dialog"], [aria-modal="true"], .modal, .popup, .overlay')).filter(isVisible);
          var topCenter = document.elementFromPoint(Math.floor(window.innerWidth / 2), Math.floor(window.innerHeight / 2));
          return {
            url_hash: window.location.hash || '',
            iframe_count: iframes.length,
            ad_iframe_count: adIframes.length,
            fixed_overlay_count: candidates.length,
            modal_count: modals.length,
            top_center_element: shortElement(topCenter),
            overlay_candidates: candidates.map(shortElement)
          };
        })();
        """,
        {},
    )
    if error:
        errors.append(f"page_structure={error}")
    if not isinstance(page_structure, dict):
        page_structure = {}

    return {
        "current_url": current_url,
        "title": title,
        "user_agent": user_agent,
        "navigator_webdriver": navigator_webdriver,
        "cookie_count": cookie_count,
        "local_storage_key_count": local_storage_key_count,
        "session_storage_key_count": session_storage_key_count,
        "window_width": window_size.get("width", "") if isinstance(window_size, dict) else "",
        "window_height": window_size.get("height", "") if isinstance(window_size, dict) else "",
        "device_pixel_ratio": device_pixel_ratio,
        "url_hash": page_structure.get("url_hash", ""),
        "iframe_count": page_structure.get("iframe_count", ""),
        "ad_iframe_count": page_structure.get("ad_iframe_count", ""),
        "fixed_overlay_count": page_structure.get("fixed_overlay_count", ""),
        "modal_count": page_structure.get("modal_count", ""),
        "top_center_element": page_structure.get("top_center_element", ""),
        "overlay_candidates": page_structure.get("overlay_candidates", []),
        "error": "; ".join(errors),
    }


def normalize_browser_state_record(record: dict) -> dict:
    normalized = {}
    for field in BROWSER_STATE_FIELDS:
        value = record.get(field, "")
        if field == "overlay_candidates" and isinstance(value, (list, dict)):
            value = json.dumps(value, ensure_ascii=False)
        normalized[field] = value
    return normalized


def record_browser_state_snapshot(record: dict) -> dict:
    normalized = normalize_browser_state_record(record)
    BROWSER_STATE_RECORDS.append(normalized)
    return normalized


def write_browser_state_snapshots(records, json_path, csv_path) -> None:
    json_path = Path(json_path)
    csv_path = Path(csv_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    normalized = [normalize_browser_state_record(record) for record in records]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BROWSER_STATE_FIELDS)
        writer.writeheader()
        writer.writerows(normalized)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)
