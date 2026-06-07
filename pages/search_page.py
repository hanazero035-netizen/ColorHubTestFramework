from urllib.parse import quote, urlparse

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from base.base_page import BasePage


class SearchPage(BasePage):
    SEARCH_BOX_CANDIDATES = [
        (By.CSS_SELECTOR, "input[type='search']"),
        (By.CSS_SELECTOR, "input[placeholder*='搜']"),
        (By.CSS_SELECTOR, "input[placeholder*='Search']"),
        (By.CSS_SELECTOR, "form input[type='text']"),
        (By.CSS_SELECTOR, "input[type='text']"),
    ]
    SEARCH_BUTTON_CANDIDATES = [
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.XPATH, "//button[contains(normalize-space(.), '搜索') or contains(normalize-space(.), 'Search')]"),
    ]
    PAGE_ROOT = (By.TAG_NAME, "body")
    RESULT_HINT_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '搜索结果') or contains(normalize-space(.), '结果')]"),
        (By.CSS_SELECTOR, "main"),
        (By.CSS_SELECTOR, "body"),
    ]
    RESULT_CARD_CANDIDATES = [
        (By.CSS_SELECTOR, "main a[href*='/photos/']"),
        (By.CSS_SELECTOR, "main a[href*='/photo/']"),
        (By.CSS_SELECTOR, "main a[href*='search?ref=card&tag=']"),
        (By.CSS_SELECTOR, "main a[href]"),
        (By.CSS_SELECTOR, "article a[href]"),
        (By.CSS_SELECTOR, "figure a[href]"),
    ]
    RESULT_IMAGE_CANDIDATES = [
        (By.CSS_SELECTOR, "main img"),
        (By.CSS_SELECTOR, "article img"),
        (By.CSS_SELECTOR, "figure img"),
    ]
    EMPTY_STATE_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '暂无') or contains(normalize-space(.), '没有') or contains(normalize-space(.), '无结果')]"),
        (By.XPATH, "//*[contains(normalize-space(.), 'No result') or contains(normalize-space(.), 'No Result')]"),
        (By.CSS_SELECTOR, "[class*='empty'], [class*='no-result']"),
    ]
    LOADING_STATE_CANDIDATES = [
        (By.XPATH, "//*[contains(normalize-space(.), '加载') or contains(normalize-space(.), 'Loading')]"),
        (By.CSS_SELECTOR, "[class*='loading'], [class*='skeleton'], [aria-busy='true']"),
    ]

    def _search_box(self):
        return self.find_first_visible(self.SEARCH_BOX_CANDIDATES)

    def search_box_visible(self) -> bool:
        return self._search_box() is not None

    def search_input_ready(self) -> bool:
        box = self._search_box()
        try:
            return bool(box and box.is_displayed() and box.is_enabled())
        except Exception:
            return False

    def search_input_value(self) -> str:
        box = self._search_box()
        if not box:
            return ""
        return (box.get_attribute("value") or "").strip()

    def submit_search(self, keyword: str) -> bool:
        box = self._search_box()
        if not box:
            return False

        try:
            box.clear()
        except Exception:
            pass

        box.send_keys(keyword)

        button = self.find_first_visible(self.SEARCH_BUTTON_CANDIDATES)
        if button:
            self.scroll_into_view(button)
            self.driver.execute_script("arguments[0].click();", button)
        else:
            box.send_keys(Keys.ENTER)

        self.wait_document_complete()
        return True

    def open_search_url(self, keyword: str) -> bool:
        keyword = keyword.strip()
        if not keyword:
            return False
        current = self.driver.current_url or ""
        parsed = urlparse(current)
        origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else "https://colorhub.me"
        self.open(f"{origin}/search?ref=framework&tag={quote(keyword)}")
        return self.wait_document_complete()

    def search(self, keyword: str) -> bool:
        return self.submit_search(keyword)

    def current_keyword_value(self) -> str:
        return self.search_input_value().lower()

    def results_loaded(self) -> bool:
        self.wait_document_complete()
        return self.find_first_visible(self.RESULT_HINT_CANDIDATES) is not None

    def result_cards_state(self) -> dict:
        self.wait_document_complete()
        cards = []
        seen = set()
        for locator in self.RESULT_CARD_CANDIDATES:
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
        image_states = self.collect_image_states(self.RESULT_IMAGE_CANDIDATES)
        return {
            "count": len(cards),
            "cards": cards[:10],
            "image_count": len(image_states),
            "loaded_image_count": len([image for image in image_states if image.get("loaded")]),
        }

    def result_region_signature(self) -> dict:
        state = self.result_cards_state()
        return {
            "url": self.driver.current_url or "",
            "count": state["count"],
            "items": [
                {"text": card.get("text", "")[:80], "href": card.get("href", "")}
                for card in state["cards"][:5]
            ],
        }

    def wait_result_refreshed(self, old_signature: dict, keyword: str, timeout: int = 10) -> dict:
        def refreshed(_):
            signature = self.result_region_signature()
            return (
                signature != old_signature
                or self.result_empty_state_visible()
                or self.loading_state_visible()
                or keyword.strip().lower() in (self.driver.current_url or "").lower()
            )

        try:
            WebDriverWait(self.driver, timeout).until(refreshed)
        except Exception:
            pass

        self.wait_document_complete()
        final_signature = self.result_region_signature()
        empty_visible = self.result_empty_state_visible()
        stable_state = self.page_stable_after_search()
        return {
            "stable": stable_state and (final_signature["count"] > 0 or empty_visible),
            "refreshed": final_signature != old_signature,
            "signature_before": old_signature,
            "signature_after": final_signature,
            "empty_visible": empty_visible,
            "loading_visible": self.loading_state_visible(),
        }

    def result_card_count(self) -> int:
        return self.result_cards_state()["count"]

    def result_count_stable(self, min_count: int = 1, samples: int = 3, interval: float = 0.5) -> bool:
        self.wait_document_complete()
        return self.wait_count_stable(
            self.RESULT_CARD_CANDIDATES,
            min_count=min_count,
            samples=samples,
            interval=interval,
        )["stable"]

    def result_images_loaded_stable(self, min_count: int = 1) -> dict:
        self.wait_document_complete()
        return self.wait_images_loaded_stable(self.RESULT_IMAGE_CANDIDATES, min_count=min_count, scroll=True)

    def result_images_loaded(self, min_count: int = 1) -> bool:
        return self.result_images_loaded_stable(min_count=min_count)["stable"]

    def result_empty_state_visible(self) -> bool:
        return self.any_visible_now(self.EMPTY_STATE_CANDIDATES)

    def empty_state_visible(self) -> bool:
        return self.result_empty_state_visible()

    def loading_state_visible(self) -> bool:
        return self.any_visible_now(self.LOADING_STATE_CANDIDATES)

    def page_stable_after_search(self) -> bool:
        if not self.wait_document_complete():
            return False
        if not self.is_visible(self.PAGE_ROOT):
            return False
        if not (self.driver.current_url or ""):
            return False
        return self.search_box_visible() or self.result_card_count() > 0 or self.result_empty_state_visible()

    def body_has_content(self) -> bool:
        try:
            text = self.driver.find_element(*self.PAGE_ROOT).text or ""
        except Exception:
            return False
        return len(text.strip()) > 0

    def has_any_result_card(self) -> bool:
        return self.result_card_count() > 0

    def url_keyword_encoded_reasonable(self, keyword: str) -> bool:
        normalized = keyword.strip().lower()
        if not normalized:
            return self.page_stable_after_search()
        url = (self.driver.current_url or "").lower()
        encoded = quote(keyword.strip()).lower()
        return normalized in url or encoded in url or self.current_keyword_value().lower() == normalized

    def open_result_card_by_index(self, index: int = 0) -> bool:
        cards = []
        for locator in self.RESULT_CARD_CANDIDATES:
            try:
                cards.extend([element for element in self.driver.find_elements(*locator) if element.is_displayed()])
            except Exception:
                continue
        if len(cards) <= index:
            return False
        element = cards[index]
        href = (element.get_attribute("href") or "").strip()
        if not href or href.lower().startswith("javascript:"):
            return False
        self.scroll_into_view(element)
        self.driver.execute_script("arguments[0].click();", element)
        return True
