from handles.detail_handle import DetailHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


detail_cases = load_yaml("data/detail_data.yaml")["detail_cases"]
cases_by_id = {case["case_id"]: case for case in detail_cases}


def test_detail_open_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-001"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_core_stability(case)
    assert_stable(case_context, case, result)


def test_detail_core_content_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-002"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_core_stability(case)
    assert_stable(case_context, case, result)


def test_detail_main_image_lazy_load_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-003"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_image_stability(case)
    assert_stable(case_context, case, result)


def test_detail_text_not_empty_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-004"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_core_stability(case)
    assert_stable(case_context, case, result)


def test_detail_hex_color_integrity_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-005"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_hex_color_integrity(case)
    assert_stable(case_context, case, result)


def test_detail_refresh_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-006"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_refresh_stability(case)
    assert_stable(case_context, case, result)


def test_detail_back_restore_stability(driver, settings, case_context):
    case = cases_by_id["DETAIL-007"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_back_restore(case)
    assert_stable(case_context, case, result)


def test_detail_snapshot_traceability(driver, settings, case_context):
    case = cases_by_id["DETAIL-008"]
    case_context(case)
    result = DetailHandle(driver, settings["base_url"]).verify_detail_core_stability(case)
    assert_stable(case_context, case, result)
