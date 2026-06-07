from handles.auth_handle import AuthHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


login_cases = load_yaml("data/auth_data.yaml")["login_cases"]
cases_by_id = {case["case_id"]: case for case in login_cases}


def test_login_entry_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-001"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_entry_stability(case)
    assert_stable(case_context, case, result)


def test_login_unified_auth_page_load_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-002"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_unified_auth_page_stability(case)
    assert_stable(case_context, case, result)


def test_login_auth_options_traceability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-003"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_auth_options_traceability(case)
    assert_stable(case_context, case, result)


def test_login_third_party_auth_state_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-004"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_third_party_auth_state_stability(case)
    assert_stable(case_context, case, result)


def test_login_local_submit_skipped_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-005"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_local_submit_skipped_stability(case)
    assert_stable(case_context, case, result)


def test_login_back_home_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-LOGIN-006"]
    case_context(case)
    result = AuthHandle(driver, settings["base_url"]).verify_login_back_home_stability(case)
    assert_stable(case_context, case, result)
