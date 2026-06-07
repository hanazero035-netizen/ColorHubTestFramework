class StabilityHandle:
    def build_result(self, case: dict, actual: dict, stable: bool) -> dict:
        return {
            "stable": bool(stable),
            "case_id": case.get("case_id") or case.get("id", ""),
            "dimension": case.get("dimension", "smoke"),
            "input": case.get("input", case.get("keyword", case.get("keywords", ""))),
            "expected": case.get("expected", case.get("expected_state", "")),
            "actual": actual,
        }

    def collect_common_observation(self, page) -> dict:
        return {
            "snapshot": page.get_page_snapshot(),
            "failed_images": page.get_failed_image_urls(),
        }

    def merge_image_observation(self, actual: dict, image_state: dict) -> dict:
        merged = dict(actual)
        merged["image_state"] = image_state
        merged["failed_images"] = image_state.get("failed_images", [])
        return merged
