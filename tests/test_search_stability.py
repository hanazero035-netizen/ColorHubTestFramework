import pytest

from handles.search_handle import SearchHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


search_data = load_yaml("data/search_data.yaml")


@pytest.mark.parametrize("case", search_data["normal_cases"], ids=[case["case_id"] for case in search_data["normal_cases"]])
def test_search_normal_keyword_async_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_async_refresh(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["tolerance_cases"], ids=[case["case_id"] for case in search_data["tolerance_cases"]])
def test_search_input_tolerance_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_input_tolerance(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["sequence_cases"], ids=[case["case_id"] for case in search_data["sequence_cases"]])
def test_search_sequence_async_refresh_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_sequence_refresh(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["repeat_cases"], ids=[case["case_id"] for case in search_data["repeat_cases"]])
def test_search_repeat_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_repeat_stability(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["async_refresh_cases"], ids=[case["case_id"] for case in search_data["async_refresh_cases"]])
def test_search_result_region_refresh_not_old_result(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_async_refresh(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["image_cases"], ids=[case["case_id"] for case in search_data["image_cases"]])
def test_search_result_image_lazy_load_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_result_images(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", search_data["detail_cases"], ids=[case["case_id"] for case in search_data["detail_cases"]])
def test_search_result_to_detail_route_stability(driver, settings, case_context, case):
    case_context(case)
    result = SearchHandle(driver, settings["base_url"]).verify_search_result_to_detail(case)
    assert_stable(case_context, case, result)
