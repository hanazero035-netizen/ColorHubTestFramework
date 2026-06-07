from pathlib import Path
import shutil
import tempfile
import traceback

import yaml
from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service as EdgeService


ROOT_DIR = Path(__file__).resolve().parents[1]
SETTINGS_PATH = ROOT_DIR / "config" / "settings.yaml"
TARGET_URL = "https://colorhub.me/recommends"


def load_settings():
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def resolve_driver_path(driver_path):
    if not driver_path:
        return None

    path = Path(driver_path).expanduser()
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path


def build_edge_options(headless, user_data_dir):
    options = EdgeOptions()
    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--disable-gpu")
    options.add_argument("--disable-crash-reporter")
    options.add_argument("--disable-crashpad")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument(f"--user-data-dir={user_data_dir}")
    return options


def format_exception(exc):
    return (
        f"exception_type: {type(exc).__name__}\n"
        f"exception_message: {exc}\n"
        f"traceback:\n{traceback.format_exc()}"
    )


def run_once(settings, headless):
    browser = (settings.get("browser") or "edge").lower()
    driver_path = resolve_driver_path(settings.get("driver_path"))
    user_data_dir = Path(tempfile.mkdtemp(prefix=f"colorhub-edge-headless-{headless}-"))

    result = {
        "headless": headless,
        "browser": browser,
        "driver_path": str(driver_path) if driver_path else "",
        "user_data_dir": str(user_data_dir),
        "driver_started": False,
        "page_opened": False,
        "quit_ok": False,
        "title": "",
        "current_url": "",
        "failure_stage": "",
        "error": "",
    }

    driver = None

    print(f"\n=== Edge start check: headless={headless} ===")
    print(f"browser: {browser}")
    print(f"driver_path: {result['driver_path']}")
    print(f"user_data_dir: {result['user_data_dir']}")

    if browser != "edge":
        result["failure_stage"] = "create_driver"
        result["error"] = f"Unsupported browser for this Edge check: {browser}"
        print(result["error"])
        return result

    if driver_path and not driver_path.exists():
        result["failure_stage"] = "create_driver"
        result["error"] = f"EdgeDriver path does not exist: {driver_path}"
        print(result["error"])
        return result

    try:
        options = build_edge_options(headless=headless, user_data_dir=user_data_dir)
        service = EdgeService(executable_path=str(driver_path)) if driver_path else EdgeService()
        driver = webdriver.Edge(service=service, options=options)
        result["driver_started"] = True
        print(f"driver_session_id: {driver.session_id}")
    except Exception as exc:
        result["failure_stage"] = "create_driver"
        result["error"] = format_exception(exc)
        print(result["error"])
        return result

    try:
        driver.get(TARGET_URL)
        result["page_opened"] = True
        result["title"] = driver.title or ""
        result["current_url"] = driver.current_url or ""
        print(f"title: {result['title']}")
        print(f"current_url: {result['current_url']}")
    except Exception as exc:
        result["failure_stage"] = "open_page"
        result["error"] = format_exception(exc)
        print(result["error"])
    finally:
        try:
            driver.quit()
            result["quit_ok"] = True
            print("quit: ok")
        except Exception as exc:
            if not result["failure_stage"]:
                result["failure_stage"] = "quit"
                result["error"] = format_exception(exc)
            print("quit: failed")
            print(format_exception(exc))

    try:
        shutil.rmtree(user_data_dir, ignore_errors=True)
    except Exception:
        pass

    if not result["failure_stage"]:
        result["failure_stage"] = "none"
    return result


def main():
    settings = load_settings()
    print(f"settings_path: {SETTINGS_PATH}")
    print(f"configured_headless: {settings.get('headless')}")

    results = [
        run_once(settings, headless=False),
        run_once(settings, headless=True),
    ]

    print("\n=== Summary ===")
    for result in results:
        print(
            "headless={headless} driver_started={driver_started} "
            "page_opened={page_opened} quit_ok={quit_ok} "
            "failure_stage={failure_stage}".format(**result)
        )
        if result["title"]:
            print(f"  title: {result['title']}")
        if result["current_url"]:
            print(f"  current_url: {result['current_url']}")


if __name__ == "__main__":
    main()
