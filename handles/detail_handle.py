from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.detail_page import DetailPage
from pages.home_page import HomePage


class DetailHandle:
    def __init__(self, driver, base_url: str):
        self.home_page = HomePage(driver)
        self.detail_page = DetailPage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.home_page.open_home(self.base_url)
        self.home_page.page_ready()

    def open_first_detail_success(self) -> bool:
        return self._open_first_detail()["detail_loaded"]

    def _open_first_detail(self) -> dict:
        self.go_home()
        source_url = self.home_page.driver.current_url
        old_windows = len(self.home_page.driver.window_handles)
        opened = self.home_page.open_first_card()
        if not opened:
            return {"opened": False, "detail_loaded": False, "source_url": source_url}
        try:
            WebDriverWait(self.home_page.driver, 10).until(
                lambda d: d.current_url != source_url or len(d.window_handles) > old_windows
            )
        except Exception:
            pass

        opened_new_window = len(self.home_page.driver.window_handles) > old_windows
        if opened_new_window:
            self.home_page.driver.switch_to.window(self.home_page.driver.window_handles[-1])

        return {
            "opened": opened,
            "opened_new_window": opened_new_window,
            "detail_loaded": self.detail_page.detail_core_loaded(),
            "source_url": source_url,
            "final_url": self.detail_page.driver.current_url or "",
        }

    def detail_content_visible(self) -> bool:
        if not self.open_first_detail_success():
            return False
        return self.detail_page.has_core_content()

    def detail_images_load_success(self) -> bool:
        if not self.open_first_detail_success():
            return False
        return self.detail_page.detail_images_loaded(min_count=1)

    def verify_detail_core_stability(self, case: dict) -> dict:
        open_state = self._open_first_detail()
        title = self.detail_page.detail_title_text() if open_state["detail_loaded"] else ""
        description = self.detail_page.detail_description_text() if open_state["detail_loaded"] else ""
        actual = {
            **open_state,
            "has_core_content": self.detail_page.has_core_content() if open_state["detail_loaded"] else False,
            "title": title,
            "description": description,
            "snapshot": self.detail_page.get_page_snapshot(),
        }
        stable = actual["detail_loaded"] and actual["has_core_content"]
        if "title_or_description" in case.get("expected_fields", []):
            stable = stable and bool(title or description or actual["snapshot"]["body_text_length"] > 0)
        return self.stability.build_result(case, actual, stable)

    def verify_detail_image_stability(self, case: dict) -> dict:
        open_state = self._open_first_detail()
        min_count = int(case.get("min_image_count", 1))
        image_state = self.detail_page.main_image_loaded_stable(min_count=min_count) if open_state["detail_loaded"] else {
            "stable": False,
            "failed_images": [],
            "reason": "detail_not_loaded",
        }
        actual = self.stability.merge_image_observation(open_state, image_state)
        return self.stability.build_result(case, actual, open_state["detail_loaded"] and image_state["stable"])

    def verify_detail_hex_color_integrity(self, case: dict) -> dict:
        open_state = self._open_first_detail()
        hex_state = self.detail_page.hex_colors_valid() if open_state["detail_loaded"] else {
            "stable": False,
            "colors": [],
            "invalid": [],
        }
        actual = {**open_state, "hex_state": hex_state}
        return self.stability.build_result(case, actual, open_state["detail_loaded"] and hex_state["stable"])

    def verify_detail_refresh_stability(self, case: dict) -> dict:
        open_state = self._open_first_detail()
        refresh_state = self.detail_page.refresh_and_detail_stable() if open_state["detail_loaded"] else {
            "stable": False,
            "reason": "detail_not_loaded",
        }
        actual = {**open_state, "refresh_state": refresh_state}
        return self.stability.build_result(case, actual, open_state["detail_loaded"] and refresh_state["stable"])

    def verify_detail_back_restore(self, case: dict) -> dict:
        open_state = self._open_first_detail()
        back_state = self.detail_page.source_page_restored_after_back(open_state.get("source_url", "")) if open_state["detail_loaded"] else {
            "stable": False,
            "reason": "detail_not_loaded",
        }
        actual = {**open_state, "back_state": back_state}
        return self.stability.build_result(case, actual, open_state["detail_loaded"] and back_state["stable"])
