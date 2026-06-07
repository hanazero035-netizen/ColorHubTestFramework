from selenium.webdriver.common.by import By

from base.base_page import BasePage


class RegisterPage(BasePage):
    PAGE_ROOT = (By.TAG_NAME, "body")
    REGISTER_LINK_CANDIDATES = [
        (By.XPATH, "//a[contains(@href,'register') or contains(@href,'signup') or contains(.,'注册') or contains(.,'Register')]"),
    ]
    REGISTER_HEADING_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '注册') or contains(normalize-space(.), 'Register') or contains(normalize-space(.), 'Sign up')]"),
        (By.XPATH, "//*[contains(@class, 'register') and string-length(normalize-space()) > 0]"),
    ]
    AUTH_OPTION_CANDIDATES = [
        (By.XPATH, "//a[contains(@href, 'qq') or contains(@href, 'weibo') or contains(@href, 'github') or contains(normalize-space(.), 'QQ') or contains(normalize-space(.), '微博') or contains(normalize-space(.), 'GitHub')]"),
        (By.CSS_SELECTOR, "a[href*='oauth'], a[href*='github'], a[href*='weibo'], a[href*='qq']"),
    ]
    EMAIL_OR_PHONE_INPUT_CANDIDATES = [
        (By.CSS_SELECTOR, "input[type='email']"),
        (By.CSS_SELECTOR, "input[name*='email' i]"),
        (By.CSS_SELECTOR, "input[name*='phone' i]"),
        (By.CSS_SELECTOR, "input[type='tel']"),
        (By.CSS_SELECTOR, "input[type='text']"),
    ]
    PASSWORD_INPUT_CANDIDATES = [
        (By.CSS_SELECTOR, "input[type='password']"),
    ]
    SUBMIT_BUTTON_CANDIDATES = [
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.XPATH, "//button[contains(normalize-space(.), '注册') or contains(normalize-space(.), 'Register') or contains(normalize-space(.), '提交')]"),
    ]
    PROMPT_CANDIDATES = [
        (By.CSS_SELECTOR, "[class*='error'], [class*='alert'], [class*='message'], [role='alert']"),
        (By.XPATH, "//*[contains(normalize-space(.), '错误') or contains(normalize-space(.), '不能为空') or contains(normalize-space(.), 'invalid') or contains(normalize-space(.), 'Invalid')]"),
    ]

    def page_loaded(self) -> bool:
        return self.wait_document_complete() and self.is_visible(self.PAGE_ROOT)

    def register_entry_visible(self) -> bool:
        return self.find_first_visible(self.REGISTER_LINK_CANDIDATES) is not None

    def is_register_page(self) -> bool:
        if not self.page_loaded():
            return False
        url = (self.driver.current_url or "").lower()
        title = (self.driver.title or "").lower()
        if any(k in url for k in ["register", "signup", "sign-up"]):
            return True
        if "注册" in title:
            return True
        heading_visible = self.find_first_visible_now(self.REGISTER_HEADING_CANDIDATES) is not None
        return heading_visible and (self.credential_form_available() or self.auth_options_visible())

    def is_unified_auth_page(self) -> bool:
        url = (self.driver.current_url or "").lower()
        return ("login" in url or "auth" in url) and self.auth_options_visible()

    def register_auth_page_loaded(self) -> bool:
        return (self.is_register_page() and (self.credential_form_available() or self.auth_options_visible())) or self.is_unified_auth_page()

    def auth_options_visible(self) -> bool:
        return self.any_visible_now(self.AUTH_OPTION_CANDIDATES)

    def auth_options_state(self) -> dict:
        options = []
        for locator in self.AUTH_OPTION_CANDIDATES:
            try:
                elements = self.driver.find_elements(*locator)
            except Exception:
                continue
            for element in elements:
                try:
                    if not element.is_displayed():
                        continue
                    options.append({
                        "text": (element.text or "").strip(),
                        "href": (element.get_attribute("href") or "").strip(),
                    })
                except Exception:
                    continue
        return {"count": len(options), "options": options[:10]}

    def credential_form_available(self) -> bool:
        return self.email_or_phone_input_ready() and self.password_input_ready()

    def email_or_phone_input_ready(self) -> bool:
        element = self.find_first_visible_now(self.EMAIL_OR_PHONE_INPUT_CANDIDATES)
        try:
            return bool(element and element.is_enabled())
        except Exception:
            return False

    def password_input_ready(self) -> bool:
        element = self.find_first_visible_now(self.PASSWORD_INPUT_CANDIDATES)
        try:
            return bool(element and element.is_enabled())
        except Exception:
            return False

    def confirm_password_input_ready(self) -> bool:
        try:
            elements = self.driver.find_elements(*self.PASSWORD_INPUT_CANDIDATES[0])
        except Exception:
            elements = []
        return len([element for element in elements if element.is_displayed() and element.is_enabled()]) >= 2

    def fill_register_form(self, data: dict) -> dict:
        identity_el = self.find_first_visible(self.EMAIL_OR_PHONE_INPUT_CANDIDATES)
        try:
            password_inputs = [
                element
                for element in self.driver.find_elements(*self.PASSWORD_INPUT_CANDIDATES[0])
                if element.is_displayed() and element.is_enabled()
            ]
        except Exception:
            password_inputs = []

        if not identity_el or not password_inputs:
            auth_options = self.auth_options_state()
            return {
                "stable": auth_options["count"] > 0,
                "credential_form_available": False,
                "auth_options": auth_options,
                "reason": "third_party_auth_only",
            }

        identity = data.get("email") or data.get("phone") or ""
        password = data.get("password", "")
        confirm_password = data.get("confirm_password", password)

        try:
            identity_el.clear()
            identity_el.send_keys(identity)
            password_inputs[0].clear()
            password_inputs[0].send_keys(password)
            if len(password_inputs) > 1:
                password_inputs[1].clear()
                password_inputs[1].send_keys(confirm_password)
        except Exception:
            return {"stable": False, "reason": "register_input_failed"}

        return {
            "stable": True,
            "credential_form_available": True,
            "identity_value_length": len(identity_el.get_attribute("value") or ""),
            "password_input_count": len(password_inputs),
        }

    def submit_register_form(self) -> dict:
        button = self.find_first_visible(self.SUBMIT_BUTTON_CANDIDATES)
        if button:
            try:
                self.scroll_into_view(button)
                self.driver.execute_script("arguments[0].click();", button)
                self.wait_document_complete()
            except Exception:
                return {
                    "stable": False,
                    "submitted": False,
                    "submit_skipped": False,
                    "submit_mode": "local_form",
                    "reason": "local_submit_failed",
                }
            return {
                "stable": True,
                "submitted": True,
                "submit_skipped": False,
                "submit_mode": "local_form",
                "reason": "local_submit_clicked",
            }

        auth_options = self.auth_options_state()
        return {
            "stable": auth_options["count"] > 0,
            "submitted": False,
            "submit_skipped": True,
            "submit_mode": "third_party_auth_only",
            "submit_skipped_reason": "no_local_submit_button",
            "auth_options": auth_options,
            "reason": "third_party_auth_only",
        }

    def register_error_or_stable_state(self) -> dict:
        snapshot = self.get_page_snapshot()
        prompt_visible = self.any_visible_now(self.PROMPT_CANDIDATES)
        auth_options = self.auth_options_state()
        return {
            "stable": snapshot["body_text_length"] > 0 and (self.is_register_page() or self.is_unified_auth_page() or prompt_visible or auth_options["count"] > 0),
            "prompt_visible": prompt_visible,
            "auth_options": auth_options,
            "snapshot": snapshot,
        }

    def back_home_stable(self) -> dict:
        return self.back_and_wait_stable(expected_url="/recommends")
