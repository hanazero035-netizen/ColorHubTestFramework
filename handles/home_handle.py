from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.home_page import HomePage


class HomeHandle:
    def __init__(self, driver, base_url: str):
        self.page = HomePage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.page.open_home(self.base_url)
        self.page.wait_document_complete()

    def home_loaded(self) -> bool:
        self.go_home()
        return self.page.home_core_loaded()

    def check_home_loaded(self) -> bool:
        return self.home_loaded()

    def recommend_section_visible(self) -> bool:
        self.go_home()
        return self.page.recommend_section_visible()

    def search_box_visible(self) -> bool:
        self.go_home()
        return self.page.search_box_visible()

    def check_search_box_visible(self) -> bool:
        return self.search_box_visible()

    def first_card_has_text(self) -> bool:
        self.go_home()
        text = self.page.first_card_text()
        return len(text.strip()) > 0

    def first_card_href_valid(self) -> bool:
        self.go_home()
        href = self.page.first_card_href().lower()
        return href.startswith("http") and ("colorhub" in href or "/photos/" in href or "tag=" in href)

    def recommend_cards_render_stable(self) -> bool:
        self.go_home()
        return self.page.recommend_cards_stable(min_count=1)

    def recommend_images_load_success(self) -> bool:
        self.go_home()
        return self.page.recommend_images_loaded(min_count=1)

    def open_first_card_success(self) -> bool:
        self.go_home()
        old = self.page.driver.current_url
        old_windows = len(self.page.driver.window_handles)
        ok = self.page.open_first_card()
        if not ok:
            return False

        try:
            WebDriverWait(self.page.driver, 10).until(
                lambda d: d.current_url != old or len(d.window_handles) > old_windows
            )
        except Exception:
            return False

        if len(self.page.driver.window_handles) > old_windows:
            self.page.driver.switch_to.window(self.page.driver.window_handles[-1])

        return self.page.driver.current_url != old

    def open_login_success(self) -> bool:
        self.go_home()
        old = self.page.driver.current_url
        self.page.open_login_entry()
        WebDriverWait(self.page.driver, 10).until(lambda d: d.current_url != old)
        return "login" in self.page.driver.current_url.lower() or "signin" in self.page.driver.current_url.lower()

    def open_register_success(self) -> bool:
        self.go_home()
        old = self.page.driver.current_url
        self.page.open_register_entry()
        WebDriverWait(self.page.driver, 10).until(lambda d: d.current_url != old)
        url = self.page.driver.current_url.lower()
        return any(k in url for k in ["register", "signup", "login"])

    def verify_home_load_stability(self, case: dict) -> dict:
        self.go_home()
        actual = self.stability.collect_common_observation(self.page)
        actual["core_loaded"] = self.page.home_core_loaded()
        return self.stability.build_result(case, actual, actual["core_loaded"])

    def verify_recommend_render_stability(self, case: dict) -> dict:
        self.go_home()
        min_count = int(case.get("min_card_count", 1))
        samples = int(case.get("samples", 3))
        interval = float(case.get("interval", 0.5))
        count_state = self.page.recommend_count_stable(min_count=min_count, samples=samples, interval=interval)
        actual = {
            "count_state": count_state,
            "cards": self.page.recommend_card_states(),
            "snapshot": self.page.get_page_snapshot(),
        }
        return self.stability.build_result(case, actual, count_state["stable"])

    def verify_recommend_lazy_image_stability(self, case: dict) -> dict:
        self.go_home()
        min_count = int(case.get("min_image_count", 1))
        image_state = self.page.recommend_images_loaded_stable(min_count=min_count)
        actual = self.stability.merge_image_observation({"snapshot": self.page.get_page_snapshot()}, image_state)
        return self.stability.build_result(case, actual, image_state["stable"])

    def verify_recommend_scroll_stability(self, case: dict) -> dict:
        self.go_home()
        scroll_times = int(case.get("scroll_times", 2))
        actual = self.page.scroll_recommend_and_collect(scroll_times=scroll_times)
        actual["snapshot"] = self.page.get_page_snapshot()
        return self.stability.build_result(case, actual, actual["stable"])

    def verify_recommend_region_visible_stability(self, case: dict) -> dict:
        self.go_home()
        actual = self.page.recommend_region_visible_stable()
        actual["snapshot"] = self.page.get_page_snapshot()
        return self.stability.build_result(case, actual, actual["stable"])

    def verify_search_entry_stability(self, case: dict) -> dict:
        self.go_home()
        actual = self.page.search_entry_visible_stable()
        actual["snapshot"] = self.page.get_page_snapshot()
        return self.stability.build_result(case, actual, actual["stable"])

    def verify_home_state_traceable(self, case: dict) -> dict:
        self.go_home()
        actual = self.page.loading_or_empty_state()
        return self.stability.build_result(case, actual, actual["traceable"])

    def verify_home_snapshot_traceability(self, case: dict) -> dict:
        self.go_home()
        snapshot = self.page.get_page_snapshot()
        actual = {
            "snapshot": snapshot,
            "has_url": bool(snapshot.get("url")),
            "ready_complete": snapshot.get("ready_state") == "complete",
            "has_body_content": snapshot.get("body_text_length", 0) > 0,
        }
        stable = actual["has_url"] and actual["ready_complete"] and actual["has_body_content"]
        return self.stability.build_result(case, actual, stable)

    def verify_recommend_card_href_stability(self, case: dict) -> dict:
        self.go_home()
        min_count = int(case.get("min_card_count", 1))
        card_state = self.page.recommend_card_states()
        hrefs = [card.get("href", "") for card in card_state.get("cards", []) if card.get("href")]
        valid_hrefs = [
            href
            for href in hrefs
            if href.startswith("http") or href.startswith("/") or "tag=" in href or "/photos/" in href
        ]
        actual = {
            "card_state": card_state,
            "href_count": len(hrefs),
            "valid_href_count": len(valid_hrefs),
            "sample_hrefs": valid_hrefs[:5],
            "snapshot": self.page.get_page_snapshot(),
        }
        stable = card_state["count"] >= min_count and len(valid_hrefs) >= min_count
        return self.stability.build_result(case, actual, stable)
