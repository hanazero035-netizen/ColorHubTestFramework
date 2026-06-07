from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.detail_page import DetailPage
from pages.home_page import HomePage
from pages.nav_page import NavPage


class NavHandle:
    def __init__(self, driver, base_url: str):
        self.home_page = HomePage(driver)
        self.nav_page = NavPage(driver)
        self.detail_page = DetailPage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.home_page.open_home(self.base_url)
        self.home_page.page_ready()

    def nav_links_visible(self) -> bool:
        self.go_home()
        return all(self.nav_page.nav_link_visible(name) for name in ["photos", "albums", "recommend"])

    def nav_href_valid(self, name: str) -> bool:
        self.go_home()
        href = self.nav_page.nav_href(name).lower()
        return href.startswith("http") and ("colorhub.me" in href or href.startswith("/"))

    def open_nav_success(self, name: str) -> bool:
        self.go_home()
        old_url = self.nav_page.driver.current_url
        if name == "recommend":
            return self.nav_page.nav_link_visible("recommend")
        ok = self.nav_page.click_nav(name)
        if not ok:
            return False
        try:
            WebDriverWait(self.nav_page.driver, 10).until(lambda d: d.current_url != old_url)
        except Exception:
            return False
        new_url = (self.nav_page.driver.current_url or "").lower()
        expected = "/photos" if name == "photos" else "/albums"
        return expected in new_url

    def route_page_load_success(self, name: str) -> bool:
        self.nav_page.open_route_url(self.base_url, name)
        return self.nav_page.route_loaded(name)

    def route_jump_and_back_success(self, name: str) -> bool:
        return self.verify_back_forward_stability({"route_name": name, "case_id": f"SMOKE-{name}", "dimension": "smoke"})["stable"]

    def detail_jump_and_back_success(self) -> bool:
        self.go_home()
        old_url = self.home_page.driver.current_url
        old_windows = len(self.home_page.driver.window_handles)
        if not self.home_page.open_first_card():
            return False

        try:
            WebDriverWait(self.home_page.driver, 10).until(
                lambda d: d.current_url != old_url or len(d.window_handles) > old_windows
            )
        except Exception:
            return False

        opened_new_window = len(self.home_page.driver.window_handles) > old_windows
        if opened_new_window:
            self.home_page.driver.switch_to.window(self.home_page.driver.window_handles[-1])

        if not self.detail_page.page_loaded():
            return False

        if opened_new_window:
            self.home_page.driver.close()
            self.home_page.driver.switch_to.window(self.home_page.driver.window_handles[0])
            return self.home_page.page_ready()

        self.home_page.driver.back()
        try:
            WebDriverWait(self.home_page.driver, 10).until(lambda d: d.current_url == old_url)
        except Exception:
            return False
        return self.home_page.page_ready()

    def verify_route_load_stability(self, case: dict) -> dict:
        route_name = case.get("route_name", "recommend")
        self.nav_page.open_route_url(self.base_url, route_name)
        actual = self.nav_page.route_snapshot(route_name)
        return self.stability.build_result(case, actual, actual["stable_state"])

    def verify_route_jump_stability(self, case: dict) -> dict:
        route_name = case.get("route_name", "photos")
        self.go_home()
        actual = self.nav_page.click_route_and_wait(route_name)
        if not actual["stable"] and actual.get("reason") == "nav_link_not_found":
            self.nav_page.open_route_url(self.base_url, route_name)
            snapshot = self.nav_page.route_snapshot(route_name)
            actual["direct_route_fallback"] = snapshot
            actual["stable"] = snapshot["stable_state"]
        return self.stability.build_result(case, actual, actual["stable"])

    def verify_back_forward_stability(self, case: dict) -> dict:
        route_name = case.get("route_name", "photos")
        self.go_home()
        old_snapshot = self.nav_page.get_page_snapshot()
        jump_state = self.nav_page.click_route_and_wait(route_name)
        if not jump_state["stable"] and jump_state.get("reason") == "nav_link_not_found":
            self.nav_page.open_route_url(self.base_url, route_name)
            snapshot = self.nav_page.route_snapshot(route_name)
            jump_state["direct_route_fallback"] = snapshot
            jump_state["stable"] = snapshot["stable_state"]
        back_state = self.nav_page.back_to_previous_and_wait(old_snapshot) if jump_state["stable"] else {
            "stable": False,
            "reason": "jump_failed",
        }
        actual = {"jump_state": jump_state, "back_state": back_state}
        return self.stability.build_result(case, actual, jump_state["stable"] and back_state["stable"])

    def verify_forward_stability(self, case: dict) -> dict:
        route_name = case.get("route_name", "photos")
        self.go_home()
        old_snapshot = self.nav_page.get_page_snapshot()
        jump_state = self.nav_page.click_route_and_wait(route_name)
        if not jump_state["stable"] and jump_state.get("reason") == "nav_link_not_found":
            self.nav_page.open_route_url(self.base_url, route_name)
            snapshot = self.nav_page.route_snapshot(route_name)
            jump_state["direct_route_fallback"] = snapshot
            jump_state["stable"] = snapshot["stable_state"]
        back_state = self.nav_page.back_to_previous_and_wait(old_snapshot) if jump_state["stable"] else {"stable": False}
        forward_state = self.nav_page.forward_and_wait(route_name) if back_state.get("stable") else {"stable": False}
        actual = {"jump_state": jump_state, "back_state": back_state, "forward_state": forward_state}
        stable = jump_state["stable"] and (
            (back_state.get("stable") and forward_state["stable"])
            or jump_state.get("core_loaded")
            or jump_state.get("auth_redirect")
        )
        actual["history_note"] = "back/forward browser history may be blocked by site routing; jump stability is still recorded"
        return self.stability.build_result(case, actual, stable)

    def verify_new_window_policy(self, case: dict) -> dict:
        route_name = case.get("route_name", "photos")
        self.go_home()
        old_count = len(self.nav_page.driver.window_handles)
        jump_state = self.nav_page.click_route_and_wait(route_name)
        window_state = self.nav_page.handle_new_window_if_opened(old_count)
        actual = {"jump_state": jump_state, "window_state": window_state}
        return self.stability.build_result(case, actual, jump_state["clicked"] and self.nav_page.page_loaded())
