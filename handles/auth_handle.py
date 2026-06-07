from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.auth_page import AuthPage
from pages.home_page import HomePage


class AuthHandle:
    def __init__(self, driver, base_url: str):
        self.home_page = HomePage(driver)
        self.auth_page = AuthPage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.home_page.open_home(self.base_url)
        self.home_page.page_ready()

    def _open_login_page(self) -> dict:
        self.go_home()
        old_url = self.home_page.driver.current_url
        old_windows = len(self.home_page.driver.window_handles)
        if self.auth_page.is_login_page():
            return {
                "entry_visible": self.auth_page.login_entry_visible(),
                "opened": False,
                "already_on_login_page": True,
                "login_page": True,
                "final_url": self.home_page.driver.current_url or "",
            }
        entry_visible = self.auth_page.login_entry_visible()
        if not entry_visible:
            return {
                "entry_visible": False,
                "opened": False,
                "already_on_login_page": False,
                "login_page": False,
                "final_url": self.home_page.driver.current_url or "",
            }
        self.home_page.open_login_entry()
        try:
            WebDriverWait(self.home_page.driver, 10).until(
                lambda d: d.current_url != old_url or len(d.window_handles) > old_windows
            )
        except Exception:
            pass

        if len(self.home_page.driver.window_handles) > old_windows:
            self.home_page.driver.switch_to.window(self.home_page.driver.window_handles[-1])
        return {
            "entry_visible": entry_visible,
            "opened": (self.home_page.driver.current_url or "") != old_url,
            "login_page": self.auth_page.is_login_page(),
            "final_url": self.home_page.driver.current_url or "",
        }

    def open_login_entry_success(self) -> bool:
        return self._open_login_page()["login_page"]

    def open_register_entry_success(self) -> bool:
        self.go_home()
        old_url = self.home_page.driver.current_url
        old_windows = len(self.home_page.driver.window_handles)
        self.home_page.open_register_entry()
        try:
            WebDriverWait(self.home_page.driver, 10).until(
                lambda d: d.current_url != old_url or len(d.window_handles) > old_windows
            )
        except Exception:
            return False

        if len(self.home_page.driver.window_handles) > old_windows:
            self.home_page.driver.switch_to.window(self.home_page.driver.window_handles[-1])
        return self.auth_page.is_register_page() or self.auth_page.is_login_page()

    def verify_login_entry_stability(self, case: dict) -> dict:
        self.go_home()
        actual = {
            "entry_visible": self.auth_page.login_entry_visible(),
            "snapshot": self.home_page.get_page_snapshot(),
        }
        return self.stability.build_result(case, actual, actual["entry_visible"])

    def verify_login_unified_auth_page_stability(self, case: dict) -> dict:
        open_state = self._open_login_page()
        actual = {
            **open_state,
            "auth_page_loaded": self.auth_page.login_auth_page_loaded() if open_state["login_page"] else False,
            "local_username_input_ready": self.auth_page.username_input_ready() if open_state["login_page"] else False,
            "local_password_input_ready": self.auth_page.password_input_ready() if open_state["login_page"] else False,
            "local_credential_form_available": self.auth_page.credential_form_available() if open_state["login_page"] else False,
            "auth_options": self.auth_page.auth_options_state() if open_state["login_page"] else {"count": 0, "options": []},
        }
        return self.stability.build_result(case, actual, actual["login_page"] and actual["auth_page_loaded"])

    def verify_login_auth_options_traceability(self, case: dict) -> dict:
        open_state = self._open_login_page()
        fill_state = self.auth_page.fill_login_form(case.get("username", ""), case.get("password", "")) if open_state["login_page"] else {
            "stable": False,
            "reason": "login_page_not_open",
        }
        actual = {**open_state, "fill_state": fill_state}
        return self.stability.build_result(case, actual, open_state["login_page"] and fill_state["stable"])

    def _verify_login_auth_page_state_after_local_submit_attempt(self, case: dict) -> dict:
        open_state = self._open_login_page()
        fill_state = self.auth_page.fill_login_form("", "") if open_state["login_page"] else {"stable": False}
        submit_state = self.auth_page.submit_login_form() if open_state["login_page"] else {
            "stable": False,
            "submitted": False,
            "reason": "login_page_not_open",
        }
        state = self.auth_page.login_error_or_stable_state() if submit_state.get("stable") else {"stable": False}
        actual = {
            **open_state,
            "scenario": case.get("scenario", "third_party_auth_page_state"),
            "fill_state": fill_state,
            "submitted": submit_state.get("submitted", False),
            "submit_state": submit_state,
            "state": state,
        }
        stable = open_state["login_page"] and fill_state.get("stable") and submit_state.get("stable") and state.get("stable")
        return self.stability.build_result(case, actual, stable)

    def verify_login_third_party_auth_state_stability(self, case: dict) -> dict:
        return self._verify_login_auth_page_state_after_local_submit_attempt(case)

    def verify_login_local_submit_skipped_stability(self, case: dict) -> dict:
        return self._verify_login_auth_page_state_after_local_submit_attempt(case)

    def verify_login_back_home_stability(self, case: dict) -> dict:
        open_state = self._open_login_page()
        back_state = self.auth_page.back_home_stable() if open_state["login_page"] else {"stable": False}
        actual = {**open_state, "back_state": back_state}
        return self.stability.build_result(case, actual, open_state["login_page"] and back_state["stable"])
