import time

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    def __init__(self, driver, timeout=12):
        self.driver = driver
        self.timeout = timeout
        self.wait = WebDriverWait(driver, timeout)

    def _timeout(self, timeout=None):
        return self.timeout if timeout is None else timeout

    def _locator_list(self, locators):
        if locators is None:
            return [None]
        if isinstance(locators, tuple) and len(locators) == 2:
            return [locators]
        return list(locators)

    def open(self, url: str):
        try:
            self.driver.get(url)
        except TimeoutException:
            try:
                self.driver.execute_script("window.stop();")
            except Exception:
                pass

    def click(self, locator):
        self.wait.until(EC.element_to_be_clickable(locator)).click()

    def js_click(self, locator):
        element = self.wait.until(EC.presence_of_element_located(locator))
        self.driver.execute_script("arguments[0].click();", element)

    def input_text(self, locator, text: str, clear_first: bool = True):
        element = self.wait.until(EC.presence_of_element_located(locator))
        if clear_first:
            element.clear()
        element.send_keys(text)

    def is_visible(self, locator) -> bool:
        try:
            self.wait.until(EC.visibility_of_element_located(locator))
            return True
        except Exception:
            return False

    def get_text(self, locator) -> str:
        return self.wait.until(EC.presence_of_element_located(locator)).text

    def get_elements(self, locator):
        self.wait.until(EC.presence_of_all_elements_located(locator))
        return self.driver.find_elements(*locator)

    def get_visible_elements(self, locator):
        elements = self.driver.find_elements(*locator)
        return [element for element in elements if element.is_displayed()]

    def visible_element_count(self, locators) -> int:
        for locator in self._locator_list(locators):
            try:
                if locator is None:
                    continue
                count = len(self.get_visible_elements(locator))
                if count > 0:
                    return count
            except Exception:
                continue
        return 0

    def wait_visible_count_stable(
        self,
        locators,
        min_count: int = 1,
        samples: int = 3,
        interval: float = 0.5,
    ) -> bool:
        return self.wait_count_stable(
            locators,
            min_count=min_count,
            samples=samples,
            interval=interval,
        )["stable"]

    def wait_count_stable(
        self,
        locators,
        min_count: int = 1,
        samples: int = 3,
        interval: float = 0.5,
        timeout=None,
    ) -> dict:
        sample_counts = []
        try:
            WebDriverWait(self.driver, self._timeout(timeout)).until(
                lambda _: self.visible_element_count(locators) >= min_count
            )
        except Exception:
            return {
                "stable": False,
                "count": 0,
                "samples": sample_counts,
                "min_count": min_count,
                "reason": "min_count_not_reached",
            }

        for _ in range(samples):
            sample_counts.append(self.visible_element_count(locators))
            time.sleep(interval)

        stable = (
            bool(sample_counts)
            and sample_counts[-1] >= min_count
            and len(set(sample_counts)) == 1
        )
        return {
            "stable": stable,
            "count": sample_counts[-1] if sample_counts else 0,
            "samples": sample_counts,
            "min_count": min_count,
            "reason": "" if stable else "count_changed",
        }

    def element_exists(self, locator) -> bool:
        try:
            self.wait.until(EC.presence_of_element_located(locator))
            return True
        except Exception:
            return False

    def wait_element_visible_stable(
        self,
        locator,
        samples: int = 3,
        interval: float = 0.5,
        timeout=None,
    ) -> dict:
        states = []
        try:
            element = WebDriverWait(self.driver, self._timeout(timeout)).until(
                EC.visibility_of_element_located(locator)
            )
        except Exception:
            return {"stable": False, "samples": states, "reason": "not_visible"}

        for _ in range(samples):
            try:
                states.append(bool(element.is_displayed()))
            except Exception:
                states.append(False)
            time.sleep(interval)

        stable = bool(states) and all(states)
        return {"stable": stable, "samples": states, "reason": "" if stable else "visibility_changed"}

    def find_first_visible(self, candidates):
        for locator in candidates:
            try:
                element = self.wait.until(EC.presence_of_element_located(locator))
                if element and element.is_displayed():
                    return element
            except Exception:
                continue
        return None

    def find_first_visible_now(self, candidates):
        for locator in candidates:
            try:
                elements = self.driver.find_elements(*locator)
            except Exception:
                continue
            for element in elements:
                try:
                    if element.is_displayed():
                        return element
                except Exception:
                    continue
        return None

    def any_visible_now(self, candidates) -> bool:
        return self.find_first_visible_now(candidates) is not None

    def wait_document_ready(self) -> bool:
        return self.wait_document_complete()

    def wait_document_complete(self, timeout=None) -> bool:
        try:
            WebDriverWait(self.driver, self._timeout(timeout)).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            return True
        except TimeoutException:
            return False

    def get_ready_state(self) -> str:
        try:
            return self.driver.execute_script("return document.readyState") or ""
        except Exception:
            return ""

    def wait_url_changed(self, old_url: str, timeout: int = 10) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: d.current_url != old_url)
            return True
        except Exception:
            return False

    def wait_url_changed_and_stable(
        self,
        old_url: str,
        timeout: int = 10,
        samples: int = 2,
        interval: float = 0.5,
    ) -> dict:
        changed = self.wait_url_changed(old_url, timeout=timeout)
        urls = []
        if changed:
            self.wait_document_complete(timeout=timeout)
            for _ in range(samples):
                try:
                    urls.append(self.driver.current_url or "")
                except Exception:
                    urls.append("")
                time.sleep(interval)
        stable = changed and bool(urls) and len(set(urls)) == 1
        return {
            "stable": stable,
            "changed": changed,
            "old_url": old_url,
            "final_url": urls[-1] if urls else "",
            "samples": urls,
        }

    def wait_window_count_greater_than(self, old_count: int, timeout: int = 10) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: len(d.window_handles) > old_count)
            return True
        except Exception:
            return False

    def back_and_wait_stable(self, expected_url=None, timeout: int = 10) -> dict:
        old_url = ""
        try:
            old_url = self.driver.current_url or ""
            self.driver.back()
            self.wait_document_complete(timeout=timeout)
            if expected_url:
                WebDriverWait(self.driver, timeout).until(lambda d: expected_url in (d.current_url or ""))
        except Exception:
            return {"stable": False, "old_url": old_url, "final_url": "", "reason": "back_failed"}
        return {"stable": self.page_has_content(), "old_url": old_url, "final_url": self.driver.current_url}

    def forward_and_wait_stable(self, expected_url=None, timeout: int = 10) -> dict:
        old_url = ""
        try:
            old_url = self.driver.current_url or ""
            self.driver.forward()
            self.wait_document_complete(timeout=timeout)
            if expected_url:
                WebDriverWait(self.driver, timeout).until(lambda d: expected_url in (d.current_url or ""))
        except Exception:
            return {"stable": False, "old_url": old_url, "final_url": "", "reason": "forward_failed"}
        return {"stable": self.page_has_content(), "old_url": old_url, "final_url": self.driver.current_url}

    def page_has_content(self) -> bool:
        try:
            return len((self.driver.find_element("tag name", "body").text or "").strip()) > 0
        except Exception:
            return False

    def get_page_load_time(self):
        script = """
            const nav = performance.getEntriesByType('navigation')[0];
            if (nav && typeof nav.duration === 'number') {
                return nav.duration;
            }

            const timing = performance.timing;
            if (timing && timing.loadEventEnd && timing.navigationStart) {
                return timing.loadEventEnd - timing.navigationStart;
            }

            return null;
        """
        try:
            value = self.driver.execute_script(script)
        except Exception:
            return None

        if value is None:
            return None

        try:
            value = float(value)
        except (TypeError, ValueError):
            return None

        if value < 0:
            return None
        return round(value, 2)

    def get_page_snapshot(self) -> dict:
        body_text_length = 0
        try:
            body_text_length = len((self.driver.find_element("tag name", "body").text or "").strip())
        except Exception:
            body_text_length = 0

        try:
            title = self.driver.title or ""
        except Exception:
            title = ""

        try:
            url = self.driver.current_url or ""
        except Exception:
            url = ""

        return {
            "title": title,
            "url": url,
            "ready_state": self.get_ready_state(),
            "body_text_length": body_text_length,
            "page_load_time": self.get_page_load_time(),
        }

    def scroll_into_view(self, element):
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)

    def scroll_to_bottom(self):
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")

    def scroll_by(self, y: int = 600):
        self.driver.execute_script("window.scrollBy(0, arguments[0]);", y)

    def collect_image_states(self, locators=None) -> list[dict]:
        script = """
            const img = arguments[0];
            const rect = img.getBoundingClientRect();
            return {
                src: img.currentSrc || img.src || img.getAttribute('src') || '',
                complete: Boolean(img.complete),
                naturalWidth: Number(img.naturalWidth || 0),
                naturalHeight: Number(img.naturalHeight || 0),
                displayed: Boolean(rect.width > 0 && rect.height > 0),
                loading: img.getAttribute('loading') || '',
                alt: img.getAttribute('alt') || ''
            };
        """
        images = []
        for locator in self._locator_list(locators):
            try:
                if locator is None:
                    images.extend(self.driver.find_elements("tag name", "img"))
                else:
                    images.extend(self.driver.find_elements(*locator))
            except Exception:
                continue

        states = []
        seen = set()
        for image in images:
            try:
                state = self.driver.execute_script(script, image)
            except Exception:
                continue
            key = (state.get("src", ""), state.get("alt", ""))
            if key in seen:
                continue
            seen.add(key)
            state["loaded"] = bool(
                state.get("complete")
                and state.get("naturalWidth", 0) > 0
                and state.get("naturalHeight", 0) > 0
            )
            states.append(state)
        return states

    def wait_images_loaded_stable(
        self,
        locators=None,
        min_count: int = 1,
        scroll: bool = True,
        samples: int = 2,
        interval: float = 0.5,
    ) -> dict:
        if scroll:
            for locator in self._locator_list(locators):
                try:
                    elements = self.driver.find_elements("tag name", "img") if locator is None else self.driver.find_elements(*locator)
                    for element in elements[: min_count + 3]:
                        self.scroll_into_view(element)
                        time.sleep(0.1)
                except Exception:
                    continue

        sample_states = []
        for _ in range(samples):
            states = self.collect_image_states(locators)
            sample_states.append(
                {
                    "total": len(states),
                    "loaded": len([state for state in states if state.get("loaded")]),
                    "failed": [state.get("src", "") for state in states if not state.get("loaded")],
                }
            )
            time.sleep(interval)

        final_states = self.collect_image_states(locators)
        loaded_count = len([state for state in final_states if state.get("loaded")])
        failed_urls = [state.get("src", "") for state in final_states if not state.get("loaded") and state.get("src", "")]
        stable = loaded_count >= min_count and not failed_urls
        return {
            "stable": stable,
            "total": len(final_states),
            "loaded_count": loaded_count,
            "failed_images": failed_urls,
            "samples": sample_states,
            "min_count": min_count,
        }

    def get_failed_image_urls(self, locators=None) -> list[str]:
        states = self.collect_image_states(locators)
        return [state.get("src", "") for state in states if not state.get("loaded") and state.get("src", "")]

    def get_failed_images(self):
        return self.get_failed_image_urls()

    def images_loaded(self, locators=None, min_count: int = 1) -> bool:
        return self.wait_images_loaded_stable(locators, min_count=min_count)["stable"]
