from handles.home_handle import HomeHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


home_cases = load_yaml("data/stability_data.yaml")["home_cases"]
cases_by_id = {case["case_id"]: case for case in home_cases}


def test_home_load_stability(driver, settings, case_context):
    case = cases_by_id["HOME-LOAD-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_home_load_stability(case)
    assert_stable(case_context, case, result)


def test_home_recommend_region_visible_stability(driver, settings, case_context):
    case = cases_by_id["HOME-REGION-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_recommend_region_visible_stability(case)
    assert_stable(case_context, case, result)


def test_home_recommend_card_count_stability(driver, settings, case_context):
    case = cases_by_id["HOME-CARD-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_recommend_render_stability(case)
    assert_stable(case_context, case, result)


def test_home_recommend_scroll_stability(driver, settings, case_context):
    case = cases_by_id["HOME-SCROLL-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_recommend_scroll_stability(case)
    assert_stable(case_context, case, result)


def test_home_recommend_image_lazy_load_stability(driver, settings, case_context):
    case = cases_by_id["HOME-IMG-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_recommend_lazy_image_stability(case)
    assert_stable(case_context, case, result)


def test_home_search_entry_timing_stability(driver, settings, case_context):
    case = cases_by_id["HOME-SEARCH-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_search_entry_stability(case)
    assert_stable(case_context, case, result)


def test_home_loading_or_empty_state_traceable(driver, settings, case_context):
    case = cases_by_id["HOME-STATE-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_home_state_traceable(case)
    assert_stable(case_context, case, result)


def test_home_snapshot_traceability(driver, settings, case_context):
    case = cases_by_id["HOME-SNAPSHOT-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_home_snapshot_traceability(case)
    assert_stable(case_context, case, result)


def test_home_recommend_card_href_traceability(driver, settings, case_context):
    case = cases_by_id["HOME-HREF-001"]
    case_context(case)
    result = HomeHandle(driver, settings["base_url"]).verify_recommend_card_href_stability(case)
    assert_stable(case_context, case, result)
