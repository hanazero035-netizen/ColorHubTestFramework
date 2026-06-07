from selenium.webdriver.support.ui import WebDriverWait

from handles.stability_handle import StabilityHandle
from pages.detail_page import DetailPage
from pages.search_page import SearchPage


class SearchHandle:
    def __init__(self, driver, base_url: str):
        self.page = SearchPage(driver)
        self.detail_page = DetailPage(driver)
        self.base_url = base_url
        self.stability = StabilityHandle()

    def go_home(self):
        self.page.open(self.base_url)
        self.page.wait_document_complete()

    def search_keyword(self, keyword: str) -> bool:
        self.go_home()
        if not self.page.submit_search(keyword):
            return False
        if not self.page.results_loaded():
            return False

        keyword = keyword.lower().strip()
        current_value = self.page.current_keyword_value()
        url = (self.page.driver.current_url or "").lower()
        title = (self.page.driver.title or "").lower()
        return (
            current_value == keyword
            or keyword in url
            or keyword in title
            or self.page.has_any_result_card()
            or self.page.result_empty_state_visible()
        )

    def search_results_render_stable(self, keyword: str) -> bool:
        self.go_home()
        if not self.page.submit_search(keyword):
            return False
        if not self.page.results_loaded():
            return False
        return self.page.result_count_stable(min_count=1)

    def search_result_images_load_success(self, keyword: str) -> bool:
        self.go_home()
        if not self.page.submit_search(keyword):
            return False
        if not self.page.results_loaded():
            return False
        if self.page.result_card_count() < 1:
            return False
        return self.page.result_images_loaded(min_count=1)

    def search_input_tolerance_stable(self, case: dict) -> bool:
        return self.verify_search_input_tolerance(case)["stable"]

    def continuous_search(self, keywords) -> bool:
        for keyword in keywords:
            if not self.search_keyword(keyword):
                return False
        return True

    def repeated_search_stable(self, keyword: str, times: int = 3) -> bool:
        for _ in range(times):
            if not self.search_keyword(keyword):
                return False
        return True

    def _submit_and_collect(self, keyword: str) -> dict:
        old_signature = self.page.result_region_signature()
        submitted = self.page.submit_search(keyword)
        refresh_state = self.page.wait_result_refreshed(old_signature, keyword) if submitted else {
            "stable": False,
            "refreshed": False,
            "signature_before": old_signature,
            "signature_after": old_signature,
        }
        cards = self.page.result_cards_state()
        fallback_used = False
        if keyword.strip() and cards["count"] == 0 and not refresh_state.get("empty_visible"):
            fallback_used = self.page.open_search_url(keyword)
            if fallback_used:
                refresh_state = self.page.wait_result_refreshed(old_signature, keyword)
                cards = self.page.result_cards_state()
        actual = {
            "submitted": submitted,
            "fallback_search_url_used": fallback_used,
            "refresh_state": refresh_state,
            "result_count": cards["count"],
            "cards": cards,
            "input_value": self.page.search_input_value(),
            "url_reasonable": self.page.url_keyword_encoded_reasonable(keyword),
            "final_url": self.page.driver.current_url or "",
        }
        actual["stable_page"] = self.page.page_stable_after_search()
        return actual

    def verify_search_input_tolerance(self, case: dict) -> dict:
        self.go_home()
        keyword = str(case.get("keyword", case.get("input", "")))
        actual = self._submit_and_collect(keyword)
        expected_state = case.get("expected_state", case.get("expected", ""))
        positive_expected = "results" in expected_state or "case" in expected_state or "mixed" in expected_state
        stable = actual["submitted"] and actual["stable_page"] and actual["url_reasonable"]
        if positive_expected:
            stable = stable and (actual["result_count"] > 0 or actual["refresh_state"].get("empty_visible"))
        return self.stability.build_result(case, actual, stable)

    def verify_search_async_refresh(self, case: dict) -> dict:
        self.go_home()
        keyword = str(case.get("keyword", ""))
        actual = self._submit_and_collect(keyword)
        stable = actual["submitted"] and actual["stable_page"] and actual["url_reasonable"] and (
            actual["result_count"] > 0 or actual["refresh_state"].get("empty_visible")
        )
        return self.stability.build_result(case, actual, stable)

    def verify_search_sequence_refresh(self, case: dict) -> dict:
        self.go_home()
        keyword_results = []
        stable = True
        for keyword in case.get("keywords", []):
            actual = self._submit_and_collect(str(keyword))
            keyword_results.append({"keyword": keyword, "actual": actual})
            stable = stable and actual["submitted"] and actual["stable_page"] and actual["url_reasonable"] and (
                actual["result_count"] > 0 or actual["refresh_state"].get("empty_visible")
            )
        return self.stability.build_result(case, {"sequence": keyword_results}, stable)

    def verify_search_repeat_stability(self, case: dict) -> dict:
        self.go_home()
        keyword = str(case.get("keyword", ""))
        times = int(case.get("times", 2))
        runs = []
        stable = True
        for _ in range(times):
            actual = self._submit_and_collect(keyword)
            runs.append(actual)
            stable = stable and actual["submitted"] and actual["stable_page"] and (
                actual["result_count"] > 0 or actual["refresh_state"].get("empty_visible")
            )
        return self.stability.build_result(case, {"runs": runs}, stable)

    def verify_search_result_images(self, case: dict) -> dict:
        self.go_home()
        keyword = str(case.get("keyword", ""))
        search_actual = self._submit_and_collect(keyword)
        min_count = int(case.get("min_image_count", 1))
        image_state = self.page.result_images_loaded_stable(min_count=min_count)
        actual = self.stability.merge_image_observation(search_actual, image_state)
        return self.stability.build_result(
            case,
            actual,
            search_actual["stable_page"] and search_actual["result_count"] > 0 and image_state["stable"],
        )

    def verify_search_result_to_detail(self, case: dict) -> dict:
        self.go_home()
        keyword = str(case.get("keyword", ""))
        search_actual = self._submit_and_collect(keyword)
        old_url = self.page.driver.current_url
        old_windows = len(self.page.driver.window_handles)
        opened = self.page.open_result_card_by_index(0)
        if opened:
            try:
                WebDriverWait(self.page.driver, 10).until(
                    lambda d: d.current_url != old_url or len(d.window_handles) > old_windows
                )
            except Exception:
                pass
            if len(self.page.driver.window_handles) > old_windows:
                self.page.driver.switch_to.window(self.page.driver.window_handles[-1])
        detail_loaded = opened and self.detail_page.detail_core_loaded()
        actual = {
            "search": search_actual,
            "opened": opened,
            "detail_loaded": detail_loaded,
            "final_url": self.page.driver.current_url or "",
        }
        return self.stability.build_result(case, actual, search_actual["result_count"] > 0 and detail_loaded)
