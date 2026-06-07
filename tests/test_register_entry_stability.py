from handles.register_handle import RegisterHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


register_cases = load_yaml("data/register_data.yaml")["register_cases"]
cases_by_id = {case["case_id"]: case for case in register_cases}


def test_register_entry_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-REG-001"]
    case_context(case)
    result = RegisterHandle(driver, settings["base_url"]).verify_register_entry_stability(case)
    assert_stable(case_context, case, result)


def test_register_unified_auth_page_load_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-REG-002"]
    case_context(case)
    result = RegisterHandle(driver, settings["base_url"]).verify_register_unified_auth_page_stability(case)
    assert_stable(case_context, case, result)


def test_register_auth_options_traceability(driver, settings, case_context):
    case = cases_by_id["AUTH-REG-003"]
    case_context(case)
    result = RegisterHandle(driver, settings["base_url"]).verify_register_auth_options_traceability(case)
    assert_stable(case_context, case, result)


def test_register_third_party_auth_state_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-REG-004"]
    case_context(case)
    result = RegisterHandle(driver, settings["base_url"]).verify_register_third_party_auth_state_stability(case)
    assert_stable(case_context, case, result)


def test_register_local_submit_skipped_stability(driver, settings, case_context):
    case = cases_by_id["AUTH-REG-005"]
    case_context(case)
    result = RegisterHandle(driver, settings["base_url"]).verify_register_local_submit_skipped_stability(case)
    assert_stable(case_context, case, result)
