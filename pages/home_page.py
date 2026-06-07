from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from base.base_page import BasePage


class HomePage(BasePage):
    SEARCH_BOX_CANDIDATES = [
        (By.CSS_SELECTOR, "input[type='search']"),
        (By.CSS_SELECTOR, "input[placeholder*='搜']"),
        (By.CSS_SELECTOR, "input[placeholder*='Search']"),
        (By.CSS_SELECTOR, "form input[type='text']"),
        (By.CSS_SELECTOR, "input[type='text']"),
    ]
    RECOMMEND_HEADING = (By.XPATH, "//*[contains(normalize-space(.), '智能图片推荐') or contains(normalize-space(.), '推荐')]")
    FIRST_CARD_TEXT_CANDIDATES = [
        (By.XPATH, "(//*[contains(normalize-space(.), '智能图片推荐') or contains(normalize-space(.), '推荐')]/following::a[string-length(normalize-space())>0])[1]"),
        (By.XPATH, "(//a[contains(@href, 'search?ref=card&tag=') and string-length(normalize-space())>0])[1]"),
        (By.XPATH, "(//a[string-length(normalize-space())>0])[1]"),
    ]
    FIRST_CARD_LINK_CANDIDATES = [
        (By.XPATH, "(//a[contains(@href, '/photos/')])[1]"),
        (By.XPATH, "(//a[contains(@href, '/photo/')])[1]"),
        (By.XPATH, "(//*[contains(normalize-space(.), '智能图片推荐') or contains(normalize-space(.), '推荐')]/following::a[contains(@href, '/photos/') or contains(@href, '/photo/')][1])"),
        (By.XPATH, "(//a[contains(@href, 'search?ref=card&tag=')])[1]"),
    ]
    RECOMMEND_CARD_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '智能图片推荐') or contains(normalize-space(.), '推荐')]/following::a[contains(@href, '/photos/') or contains(@href, 'tag=')]"),
        (By.CSS_SELECTOR, "main article"),
        (By.CSS_SELECTOR, "main figure"),
        (By.CSS_SELECTOR, "main a[href]"),
    ]
    RECOMMEND_IMAGE_CANDIDATES = [
        (By.CSS_SELECTOR, "main img"),
        (By.CSS_SELECTOR, "img"),
    ]
    LOADING_STATE_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '加载') or contains(normalize-space(.), 'Loading')]"),
        (By.CSS_SELECTOR, "[class*='loading'], [class*='skeleton'], [aria-busy='true']"),
    ]
    EMPTY_STATE_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '暂无') or contains(normalize-space(.), '没有') or contains(normalize-space(.), 'No result')]"),
        (By.CSS_SELECTOR, "[class*='empty'], [class*='error']"),
    ]
    LOGIN_LINK = (By.XPATH, "//a[contains(@href,'login') or contains(.,'登录')]")
    REGISTER_LINK = (By.XPATH, "//a[contains(@href,'register') or contains(@href,'signup') or contains(.,'注册')]")

    def open_home(self, base_url: str):
        self.open(base_url)

    def page_ready(self) -> bool:
        try:
            self.wait_document_complete()
            self.wait.until(EC.presence_of_element_located(self.RECOMMEND_HEADING))
            return True
        except Exception:
            return False

    def home_core_loaded(self) -> bool:
        self.wait_document_complete()
        snapshot = self.get_page_snapshot()
        return (
            snapshot["ready_state"] == "complete"
            and snapshot["body_text_length"] > 0
            and ("colorhub" in snapshot["title"].lower() or "colorhub" in snapshot["url"].lower() or "/recommends" in snapshot["url"].lower())
            and self.recommend_section_visible()
        )

    def recommend_section_visible(self) -> bool:
        self.page_ready()
        return self.is_visible(self.RECOMMEND_HEADING)

    def recommend_region_visible_stable(self, samples: int = 3, interval: float = 0.5) -> dict:
        self.page_ready()
        return self.wait_element_visible_stable(self.RECOMMEND_HEADING, samples=samples, interval=interval)

    def search_box_visible(self) -> bool:
        self.page_ready()
        for locator in self.SEARCH_BOX_CANDIDATES:
            if self.is_visible(locator):
                return True
        return False

    def search_entry_visible_stable(self, samples: int = 3, interval: float = 0.5) -> dict:
        self.page_ready()
        for locator in self.SEARCH_BOX_CANDIDATES:
            result = self.wait_element_visible_stable(locator, samples=samples, interval=interval)
            if result["stable"]:
                return result
        return {"stable": False, "samples": [], "reason": "search_entry_not_stable"}

    def _first_visible_element(self, candidates):
        return self.find_first_visible(candidates)

    def first_card_text(self) -> str:
        self.page_ready()
        el = self._first_visible_element(self.FIRST_CARD_TEXT_CANDIDATES)
        if not el:
            return ""
        return (el.text or "").strip()

    def first_card_href(self) -> str:
        self.page_ready()
        element = self._first_visible_element(self.FIRST_CARD_LINK_CANDIDATES)
        if not element:
            return ""
        return (element.get_attribute("href") or "").strip()

    def recommend_card_states(self) -> dict:
        self.page_ready()
        cards = []
        seen = set()
        for locator in self.RECOMMEND_CARD_CANDIDATES:
            try:
                elements = self.driver.find_elements(*locator)
            except Exception:
                continue
            for element in elements:
                try:
                    if not element.is_displayed():
                        continue
                    text = (element.text or "").strip()
                    href = (element.get_attribute("href") or "").strip()
                    key = href or text
                    if not key or key in seen:
                        continue
                    seen.add(key)
                    cards.append({"text": text, "href": href})
                except Exception:
                    continue
        return {"count": len(cards), "cards": cards}

    def recommend_card_count(self) -> int:
        return self.recommend_card_states()["count"]

    def recommend_count_stable(self, min_count: int = 1, samples: int = 3, interval: float = 0.5) -> dict:
        self.page_ready()
        return self.wait_count_stable(
            self.RECOMMEND_CARD_CANDIDATES,
            min_count=min_count,
            samples=samples,
            interval=interval,
        )

    def recommend_cards_stable(self, min_count: int = 1) -> bool:
        return self.recommend_count_stable(min_count=min_count)["stable"]

    def scroll_recommend_and_collect(self, scroll_times: int = 2) -> dict:
        before = self.recommend_card_states()
        for _ in range(scroll_times):
            self.scroll_by(700)
            self.wait_document_complete()
        after = self.recommend_card_states()
        return {
            "stable": before["count"] > 0 and after["count"] > 0,
            "before_count": before["count"],
            "after_count": after["count"],
            "before": before,
            "after": after,
        }

    def recommend_images_loaded_stable(self, min_count: int = 1) -> dict:
        self.page_ready()
        return self.wait_images_loaded_stable(self.RECOMMEND_IMAGE_CANDIDATES, min_count=min_count, scroll=True)

    def recommend_images_loaded(self, min_count: int = 1) -> bool:
        return self.recommend_images_loaded_stable(min_count=min_count)["stable"]

    def loading_or_empty_state(self) -> dict:
        snapshot = self.get_page_snapshot()
        loading_visible = self.find_first_visible(self.LOADING_STATE_CANDIDATES) is not None
        empty_visible = self.find_first_visible(self.EMPTY_STATE_CANDIDATES) is not None
        card_count = self.recommend_card_count()
        return {
            "traceable": snapshot["body_text_length"] > 0 or loading_visible or empty_visible or card_count > 0,
            "loading_visible": loading_visible,
            "empty_visible": empty_visible,
            "card_count": card_count,
            "snapshot": snapshot,
        }

    def open_recommend_card_by_index(self, index: int = 0) -> bool:
        self.page_ready()
        candidates = []
        detail_locators = [
            (By.CSS_SELECTOR, "main a[href*='/photos/']"),
            (By.CSS_SELECTOR, "main a[href*='/photo/']"),
            (By.CSS_SELECTOR, "a[href*='/photos/']"),
            (By.CSS_SELECTOR, "a[href*='/photo/']"),
        ]
        for locator in detail_locators + self.FIRST_CARD_LINK_CANDIDATES:
            try:
                candidates.extend([element for element in self.driver.find_elements(*locator) if element.is_displayed()])
            except Exception:
                continue
        if len(candidates) <= index:
            return False
        element = candidates[index]
        href = (element.get_attribute("href") or "").strip()
        if not href or href.lower().startswith("javascript:"):
            return False
        if "/photos/" not in href and "/photo/" not in href:
            return False
        self.scroll_into_view(element)
        self.driver.execute_script("arguments[0].click();", element)
        return True

    def open_first_card(self) -> bool:
        return self.open_recommend_card_by_index(0)

    def open_login_entry(self):
        self.js_click(self.LOGIN_LINK)

    def open_register_entry(self):
        self.js_click(self.REGISTER_LINK)
