from selenium.webdriver.common.by import By

from base.base_page import BasePage


class AuthPage(BasePage):
    PAGE_ROOT = (By.TAG_NAME, "body")
    LOGIN_LINK_CANDIDATES = [
        (By.XPATH, "//a[contains(@href,'login') or contains(.,'登录') or contains(.,'Login')]"),
    ]
    LOGIN_HEADING_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '用户登录') or contains(normalize-space(.), '登录') or contains(normalize-space(.), 'Login')]"),
        (By.XPATH, "//*[contains(@class, 'login') and string-length(normalize-space()) > 0]"),
    ]
    AUTH_OPTION_CANDIDATES = [
        (By.XPATH, "//a[contains(@href, 'qq') or contains(@href, 'weibo') or contains(@href, 'github') or contains(normalize-space(.), 'QQ') or contains(normalize-space(.), '微博') or contains(normalize-space(.), 'GitHub')]"),
        (By.CSS_SELECTOR, "a[href*='oauth'], a[href*='github'], a[href*='weibo'], a[href*='qq']"),
    ]
    USERNAME_INPUT_CANDIDATES = [
        (By.CSS_SELECTOR, "input[name*='user' i]"),
        (By.CSS_SELECTOR, "input[name*='email' i]"),
        (By.CSS_SELECTOR, "input[type='email']"),
        (By.CSS_SELECTOR, "input[type='text']"),
    ]
    PASSWORD_INPUT_CANDIDATES = [
        (By.CSS_SELECTOR, "input[type='password']"),
    ]
    SUBMIT_BUTTON_CANDIDATES = [
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.XPATH, "//button[contains(normalize-space(.), '登录') or contains(normalize-space(.), 'Login') or contains(normalize-space(.), '提交')]"),
    ]
    PROMPT_CANDIDATES = [
        (By.CSS_SELECTOR, "[class*='error'], [class*='alert'], [class*='message'], [role='alert']"),
        (By.XPATH, "//*[contains(normalize-space(.), '错误') or contains(normalize-space(.), '不能为空') or contains(normalize-space(.), 'invalid') or contains(normalize-space(.), 'Invalid')]"),
    ]

    def page_loaded(self) -> bool:
        return self.wait_document_complete() and self.is_visible(self.PAGE_ROOT)

    def login_entry_visible(self) -> bool:
        return self.find_first_visible(self.LOGIN_LINK_CANDIDATES) is not None

    def is_login_page(self) -> bool:
        if not self.page_loaded():
            return False
        url = (self.driver.current_url or "").lower()
        title = (self.driver.title or "").lower()
        if "login" in url or "signin" in url or "登录" in title:
            return True
        heading_visible = self.find_first_visible_now(self.LOGIN_HEADING_CANDIDATES) is not None
        return heading_visible and (self.credential_form_available() or self.auth_options_visible())

    def login_auth_page_loaded(self) -> bool:
        return self.is_login_page() and (self.credential_form_available() or self.auth_options_visible())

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
        return self.username_input_ready() and self.password_input_ready()

    def username_input_ready(self) -> bool:
        element = self.find_first_visible_now(self.USERNAME_INPUT_CANDIDATES)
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

    def fill_login_form(self, username: str, password: str) -> dict:
        username_el = self.find_first_visible(self.USERNAME_INPUT_CANDIDATES)
        password_el = self.find_first_visible(self.PASSWORD_INPUT_CANDIDATES)
        if not username_el or not password_el:
            auth_options = self.auth_options_state()
            return {
                "stable": auth_options["count"] > 0,
                "credential_form_available": False,
                "auth_options": auth_options,
                "reason": "third_party_auth_only",
            }

        try:
            username_el.clear()
            username_el.send_keys(username)
            password_el.clear()
            password_el.send_keys(password)
        except Exception:
            return {"stable": False, "reason": "login_input_failed"}

        return {
            "stable": True,
            "credential_form_available": True,
            "username_value_length": len(username_el.get_attribute("value") or ""),
            "password_value_length": len(password_el.get_attribute("value") or ""),
        }

    def submit_login_form(self) -> dict:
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

    def login_error_or_stable_state(self) -> dict:
        snapshot = self.get_page_snapshot()
        prompt_visible = self.any_visible_now(self.PROMPT_CANDIDATES)
        auth_options = self.auth_options_state()
        return {
            "stable": snapshot["body_text_length"] > 0 and (self.is_login_page() or prompt_visible or auth_options["count"] > 0),
            "prompt_visible": prompt_visible,
            "auth_options": auth_options,
            "snapshot": snapshot,
        }

    def back_home_stable(self) -> dict:
        return self.back_and_wait_stable(expected_url="/recommends")

    def is_register_page(self) -> bool:
        url = (self.driver.current_url or "").lower()
        title = (self.driver.title or "").lower()
        return any(k in url for k in ["register", "signup", "sign-up"]) or "注册" in title
