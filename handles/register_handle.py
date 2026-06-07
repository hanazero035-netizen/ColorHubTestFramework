from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.home_page import HomePage
from pages.register_page import RegisterPage


class RegisterHandle:
    def __init__(self, driver, base_url: str):
        self.home_page = HomePage(driver)
        self.register_page = RegisterPage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.home_page.open_home(self.base_url)
        self.home_page.page_ready()

    def _open_register_page(self) -> dict:
        self.go_home()
        old_url = self.home_page.driver.current_url
        old_windows = len(self.home_page.driver.window_handles)
        if self.register_page.is_register_page() or self.register_page.is_unified_auth_page():
            return {
                "entry_visible": self.register_page.register_entry_visible(),
                "opened": False,
                "already_on_auth_page": True,
                "register_page": True,
                "final_url": self.home_page.driver.current_url or "",
            }
        entry_visible = self.register_page.register_entry_visible()
        if not entry_visible:
            return {
                "entry_visible": False,
                "opened": False,
                "already_on_auth_page": False,
                "register_page": False,
                "final_url": self.home_page.driver.current_url or "",
            }
        self.home_page.open_register_entry()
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
            "register_page": self.register_page.is_register_page() or self.register_page.is_unified_auth_page(),
            "final_url": self.home_page.driver.current_url or "",
        }

    def verify_register_entry_stability(self, case: dict) -> dict:
        self.go_home()
        actual = {
            "entry_visible": self.register_page.register_entry_visible(),
            "snapshot": self.home_page.get_page_snapshot(),
        }
        return self.stability.build_result(case, actual, actual["entry_visible"])

    def verify_register_unified_auth_page_stability(self, case: dict) -> dict:
        open_state = self._open_register_page()
        actual = {
            **open_state,
            "auth_page_loaded": self.register_page.register_auth_page_loaded() if open_state["register_page"] else False,
            "local_identity_input_ready": self.register_page.email_or_phone_input_ready() if open_state["register_page"] else False,
            "local_password_input_ready": self.register_page.password_input_ready() if open_state["register_page"] else False,
            "local_credential_form_available": self.register_page.credential_form_available() if open_state["register_page"] else False,
            "auth_options": self.register_page.auth_options_state() if open_state["register_page"] else {"count": 0, "options": []},
        }
        return self.stability.build_result(case, actual, actual["register_page"] and actual["auth_page_loaded"])

    def verify_register_auth_options_traceability(self, case: dict) -> dict:
        open_state = self._open_register_page()
        fill_state = self.register_page.fill_register_form(case) if open_state["register_page"] else {
            "stable": False,
            "reason": "register_page_not_open",
        }
        actual = {**open_state, "fill_state": fill_state}
        return self.stability.build_result(case, actual, open_state["register_page"] and fill_state["stable"])

    def _verify_register_auth_page_state_after_local_submit_attempt(self, case: dict) -> dict:
        open_state = self._open_register_page()
        fill_state = self.register_page.fill_register_form(case) if open_state["register_page"] else {"stable": False}
        submit_state = self.register_page.submit_register_form() if open_state["register_page"] else {
            "stable": False,
            "submitted": False,
            "reason": "register_page_not_open",
        }
        state = self.register_page.register_error_or_stable_state() if submit_state.get("stable") else {"stable": False}
        actual = {
            **open_state,
            "scenario": case.get("scenario", "third_party_auth_page_state"),
            "fill_state": fill_state,
            "submitted": submit_state.get("submitted", False),
            "submit_state": submit_state,
            "state": state,
        }
        stable = open_state["register_page"] and fill_state.get("stable") and submit_state.get("stable") and state.get("stable")
        return self.stability.build_result(case, actual, stable)

    def verify_register_third_party_auth_state_stability(self, case: dict) -> dict:
        return self._verify_register_auth_page_state_after_local_submit_attempt(case)

    def verify_register_local_submit_skipped_stability(self, case: dict) -> dict:
        return self._verify_register_auth_page_state_after_local_submit_attempt(case)

    def verify_register_back_home_stability(self, case: dict) -> dict:
        open_state = self._open_register_page()
        back_state = self.register_page.back_home_stable() if open_state["register_page"] else {"stable": False}
        actual = {**open_state, "back_state": back_state}
        return self.stability.build_result(case, actual, open_state["register_page"] and back_state["stable"])
