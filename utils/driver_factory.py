from pathlib import Path
import tempfile

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service as EdgeService

ROOT_DIR = Path(__file__).resolve().parents[1]
PROFILE_ROOT = ROOT_DIR / ".browser-profiles"


def _new_user_data_dir(prefix: str) -> str:
    PROFILE_ROOT.mkdir(parents=True, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefix, dir=str(PROFILE_ROOT))


def _build_edge_options(headless: bool = False):
    options = EdgeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-crash-reporter")
    options.add_argument("--disable-crashpad")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    user_data_dir = _new_user_data_dir("colorhub-edge-")
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options._colorhub_user_data_dir = user_data_dir
    return options


def _build_chrome_options(headless: bool = False):
    options = ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    user_data_dir = _new_user_data_dir("colorhub-chrome-")
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options._colorhub_user_data_dir = user_data_dir
    return options


def _resolve_driver_path(driver_path: str | None):
    if not driver_path:
        return None
    p = Path(driver_path).expanduser()
    if not p.is_absolute():
        p = ROOT_DIR / p
    return str(p) if p.exists() else None


def get_driver(browser="edge", headless=False, driver_path=None):
    browser = (browser or "edge").lower()
    resolved_driver_path = _resolve_driver_path(driver_path)

    if browser == "chrome":
        options = _build_chrome_options(headless=headless)
        if resolved_driver_path:
            driver = webdriver.Chrome(service=ChromeService(executable_path=resolved_driver_path), options=options)
        else:
            driver = webdriver.Chrome(options=options)
        driver._colorhub_user_data_dir = getattr(options, "_colorhub_user_data_dir", None)
        return driver

    options = _build_edge_options(headless=headless)
    if resolved_driver_path:
        driver = webdriver.Edge(service=EdgeService(executable_path=resolved_driver_path), options=options)
    else:
        driver = webdriver.Edge(options=options)
    driver._colorhub_user_data_dir = getattr(options, "_colorhub_user_data_dir", None)
    return driver
