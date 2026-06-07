from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By

from base.base_page import BasePage


class NavPage(BasePage):
    ROUTE_PATHS = {
        "recommend": "/recommends",
        "photos": "/photos",
        "albums": "/albums",
    }
    NAV_LINKS = {
        "photos": (By.XPATH, "//a[@href='/photos' or contains(@href, '/photos')][contains(normalize-space(), '图片') or contains(normalize-space(), 'Photos')]"),
        "albums": (By.XPATH, "//a[@href='/albums' or contains(@href, '/albums')][contains(normalize-space(), '专辑') or contains(normalize-space(), 'Albums')]"),
        "recommend": (By.XPATH, "//a[contains(@href, '/recommends')][contains(normalize-space(), '推荐') or contains(normalize-space(), 'Recommend')]"),
    }
    PAGE_ROOT = (By.TAG_NAME, "body")
    ROUTE_HINTS = {
        "recommend": [
            (By.XPATH, "//*[contains(normalize-space(.), '智能图片推荐') or contains(normalize-space(.), '推荐')]"),
            (By.CSS_SELECTOR, "main"),
        ],
        "photos": [
            (By.XPATH, "//*[contains(normalize-space(.), '图片') or contains(normalize-space(.), 'Photos')]"),
            (By.CSS_SELECTOR, "main"),
        ],
        "albums": [
            (By.XPATH, "//*[contains(normalize-space(.), '专辑') or contains(normalize-space(.), 'Albums')]"),
            (By.CSS_SELECTOR, "main"),
        ],
    }

    def _safe_current_url(self) -> str:
        try:
            return self.driver.current_url or ""
        except (TimeoutException, WebDriverException):
            return ""

    def _safe_window_handles(self) -> list:
        try:
            return self.driver.window_handles
        except (TimeoutException, WebDriverException):
            return []

    def _exception_observation(self, exc: Exception) -> dict:
        message = str(exc).splitlines()[0] if str(exc) else ""
        return {
            "type": exc.__class__.__name__,
            "message": message[:240],
        }

    def page_loaded(self) -> bool:
        return self.wait_document_complete() and self.is_visible(self.PAGE_ROOT) and self.page_has_content()

    def route_loaded(self, name: str) -> bool:
        return self.route_core_loaded(name)

    def route_core_loaded(self, route_name: str) -> bool:
        if route_name not in self.ROUTE_PATHS:
            return False
        if not self.page_loaded():
            return False

        current_url = (self.driver.current_url or "").lower()
        expected_path = self.ROUTE_PATHS[route_name].lower()
        if expected_path not in current_url:
            return False

        return self.find_first_visible(self.ROUTE_HINTS[route_name]) is not None

    def auth_redirect_traceable(self) -> bool:
        url = (self.driver.current_url or "").lower()
        return ("/auth/" in url or "login" in url) and self.page_loaded()

    def route_snapshot(self, route_name: str) -> dict:
        snapshot = self.get_page_snapshot()
        core_loaded = self.route_core_loaded(route_name)
        auth_redirect = self.auth_redirect_traceable()
        snapshot["route_name"] = route_name
        snapshot["core_loaded"] = core_loaded
        snapshot["auth_redirect"] = auth_redirect
        snapshot["stable_state"] = core_loaded or auth_redirect
        return snapshot

    def open_route_url(self, base_url: str, name: str):
        if name not in self.ROUTE_PATHS:
            raise ValueError(f"Unsupported route name: {name}")

        origin = base_url.split("/recommends")[0].rstrip("/")
        self.open(f"{origin}{self.ROUTE_PATHS[name]}")

    def nav_link_visible(self, name: str) -> bool:
        locator = self.NAV_LINKS[name]
        return self.is_visible(locator)

    def nav_href(self, name: str) -> str:
        locator = self.NAV_LINKS[name]
        element = self.find_first_visible([locator])
        if not element:
            return ""
        return (element.get_attribute("href") or "").strip()

    def click_nav(self, name: str) -> bool:
        locator = self.NAV_LINKS[name]
        element = self.find_first_visible([locator])
        if not element:
            return False
        self.scroll_into_view(element)
        self.driver.execute_script("arguments[0].click();", element)
        return True

    def click_route_and_wait(self, route_name: str) -> dict:
        old_url = self._safe_current_url()
        old_windows = len(self._safe_window_handles())
        click_state = {"clicked": False}
        try:
            clicked = self.click_nav(route_name)
            click_state["clicked"] = clicked
        except (TimeoutException, WebDriverException) as exc:
            final_url_after_exception = self._safe_current_url()
            click_state.update(
                {
                    "clicked": bool(final_url_after_exception and final_url_after_exception != old_url),
                    "reason": "click_triggered_navigation_but_driver_timed_out"
                    if final_url_after_exception and final_url_after_exception != old_url
                    else "click_driver_timeout",
                    "exception": self._exception_observation(exc),
                    "final_url_after_exception": final_url_after_exception,
                }
            )

        clicked = click_state["clicked"]
        if not clicked:
            return {
                "stable": False,
                "clicked": False,
                "reason": "nav_link_not_found",
                "old_url": old_url,
                "final_url": self._safe_current_url(),
                "click": click_state,
            }

        try:
            route_result = self.wait_url_changed_and_stable(old_url)
        except (TimeoutException, WebDriverException) as exc:
            final_url = self._safe_current_url()
            route_result = {
                "stable": False,
                "changed": bool(final_url and final_url != old_url),
                "old_url": old_url,
                "final_url": final_url,
                "samples": [final_url] if final_url else [],
                "reason": "url_wait_driver_timeout",
                "exception": self._exception_observation(exc),
            }

        try:
            window_result = self.handle_new_window_if_opened(old_windows)
        except (TimeoutException, WebDriverException) as exc:
            window_result = {
                "new_window_opened": False,
                "window_count": len(self._safe_window_handles()),
                "current_url": self._safe_current_url(),
                "reason": "window_state_driver_timeout",
                "exception": self._exception_observation(exc),
            }

        try:
            core_loaded = self.route_core_loaded(route_name)
        except (TimeoutException, WebDriverException) as exc:
            core_loaded = False
            route_result["core_exception"] = self._exception_observation(exc)

        try:
            auth_redirect = self.auth_redirect_traceable()
        except (TimeoutException, WebDriverException) as exc:
            auth_redirect = False
            route_result["auth_redirect_exception"] = self._exception_observation(exc)

        final_url = route_result.get("final_url") or window_result.get("current_url") or self._safe_current_url()
        expected_path = self.ROUTE_PATHS.get(route_name, "").lower()
        url_reached = bool(expected_path and expected_path in final_url.lower())
        route_reached = bool(route_result["changed"] or window_result["new_window_opened"] or url_reached)
        return {
            "stable": route_reached and (core_loaded or auth_redirect),
            "clicked": clicked,
            "click": click_state,
            "route": route_result,
            "window": window_result,
            "core_loaded": core_loaded,
            "auth_redirect": auth_redirect,
            "url_reached": url_reached,
            "final_url": final_url,
        }

    def back_to_previous_and_wait(self, old_snapshot: dict) -> dict:
        expected_url = old_snapshot.get("url", "") if old_snapshot else ""
        result = self.back_and_wait_stable()
        result["expected_url"] = expected_url
        result["url_restored"] = bool(expected_url and expected_url in result.get("final_url", ""))
        result["stable"] = bool(result.get("stable") and self.page_loaded())
        return result

    def forward_and_wait(self, route_name: str) -> dict:
        result = self.forward_and_wait_stable(expected_url=self.ROUTE_PATHS.get(route_name, ""))
        result["core_loaded"] = self.route_core_loaded(route_name)
        result["auth_redirect"] = self.auth_redirect_traceable()
        result["stable"] = bool(result.get("stable") and (result["core_loaded"] or result["auth_redirect"]))
        return result

    def handle_new_window_if_opened(self, old_count: int = 1) -> dict:
        handles = self._safe_window_handles()
        opened = len(handles) > old_count
        if opened:
            self.driver.switch_to.window(handles[-1])
            self.wait_document_complete()
        return {
            "new_window_opened": opened,
            "window_count": len(handles),
            "current_url": self._safe_current_url(),
        }
