import re

from selenium.webdriver.common.by import By

from base.base_page import BasePage


class DetailPage(BasePage):
    PAGE_ROOT = (By.TAG_NAME, "body")
    IMAGE_CANDIDATES = [
        (By.CSS_SELECTOR, "main img"),
        (By.CSS_SELECTOR, "img"),
    ]
    TITLE_CANDIDATES = [
        (By.CSS_SELECTOR, "h1"),
        (By.CSS_SELECTOR, "h2"),
        (By.XPATH, "//*[contains(@class, 'title') and string-length(normalize-space()) > 0]"),
    ]
    DESCRIPTION_CANDIDATES = [
        (By.CSS_SELECTOR, "main p"),
        (By.XPATH, "//*[contains(@class, 'description') and string-length(normalize-space()) > 0]"),
        (By.XPATH, "//*[contains(@class, 'desc') and string-length(normalize-space()) > 0]"),
    ]
    COLOR_BLOCK_CANDIDATES = [
        (By.CSS_SELECTOR, "[style*='#']"),
        (By.CSS_SELECTOR, "[class*='color']"),
    ]

    def page_loaded(self) -> bool:
        return self.detail_core_loaded()

    def detail_core_loaded(self) -> bool:
        if not (self.wait_document_complete() and self.is_visible(self.PAGE_ROOT)):
            return False
        url = (self.driver.current_url or "").lower()
        if not any(k in url for k in ["/photos/", "/photo/"]):
            return False
        return self.find_first_visible(self.IMAGE_CANDIDATES) is not None or self.find_first_visible(self.TITLE_CANDIDATES) is not None or self.page_has_content()

    def detail_title_text(self) -> str:
        element = self.find_first_visible(self.TITLE_CANDIDATES)
        if not element:
            return ""
        return (element.text or "").strip()

    def detail_description_text(self) -> str:
        element = self.find_first_visible(self.DESCRIPTION_CANDIDATES)
        if not element:
            return ""
        return (element.text or "").strip()

    def has_core_content(self) -> bool:
        if not self.detail_core_loaded():
            return False
        body_text = (self.driver.find_element(*self.PAGE_ROOT).text or "").strip()
        if len(body_text) > 0:
            return True
        return self.find_first_visible(self.IMAGE_CANDIDATES) is not None or self.find_first_visible(self.TITLE_CANDIDATES) is not None

    def main_image_loaded_stable(self, min_count: int = 1) -> dict:
        if not self.detail_core_loaded():
            return {"stable": False, "failed_images": [], "reason": "detail_not_loaded"}
        return self.wait_images_loaded_stable(self.IMAGE_CANDIDATES, min_count=min_count, scroll=True)

    def detail_images_loaded(self, min_count: int = 1) -> bool:
        return self.main_image_loaded_stable(min_count=min_count)["stable"]

    def extract_hex_colors(self) -> list[str]:
        values = set()
        try:
            body_text = self.driver.find_element(*self.PAGE_ROOT).text or ""
            values.update(re.findall(r"#[0-9A-Fa-f]{6}", body_text))
        except Exception:
            pass

        for locator in self.COLOR_BLOCK_CANDIDATES:
            try:
                elements = self.driver.find_elements(*locator)
            except Exception:
                continue
            for element in elements:
                try:
                    text = (element.text or "") + " " + (element.get_attribute("style") or "")
                    values.update(re.findall(r"#[0-9A-Fa-f]{6}", text))
                except Exception:
                    continue
        return sorted(values)

    def hex_colors_valid(self) -> dict:
        colors = self.extract_hex_colors()
        invalid = [color for color in colors if not re.match(r"^#[0-9A-Fa-f]{6}$", color)]
        return {"stable": len(invalid) == 0, "colors": colors, "invalid": invalid}

    def refresh_and_detail_stable(self) -> dict:
        before = self.get_page_snapshot()
        try:
            self.driver.refresh()
            loaded = self.detail_core_loaded()
        except Exception:
            loaded = False
        after = self.get_page_snapshot()
        return {"stable": loaded and after["body_text_length"] > 0, "before": before, "after": after}

    def source_page_restored_after_back(self, source_url: str = "") -> dict:
        result = self.back_and_wait_stable(expected_url=source_url if source_url else None)
        result["source_url"] = source_url
        return result
