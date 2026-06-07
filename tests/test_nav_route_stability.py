import pytest

from handles.nav_handle import NavHandle
from tests.stability_assertions import assert_stable
from utils.config_reader import load_yaml


nav_data = load_yaml("data/nav_data.yaml")


@pytest.mark.parametrize("case", nav_data["route_cases"], ids=[case["case_id"] for case in nav_data["route_cases"]])
def test_route_direct_load_stability(driver, settings, case_context, case):
    case_context(case)
    result = NavHandle(driver, settings["base_url"]).verify_route_load_stability(case)
    assert_stable(case_context, case, result)


@pytest.mark.parametrize("case", nav_data["jump_cases"], ids=[case["case_id"] for case in nav_data["jump_cases"]])
def test_nav_click_jump_stability(driver, settings, case_context, case):
    case_context(case)
    result = NavHandle(driver, settings["base_url"]).verify_route_jump_stability(case)
    assert_stable(case_context, case, result)


def test_nav_back_restore_stability(driver, settings, case_context):
    case = nav_data["history_cases"][0]
    case_context(case)
    result = NavHandle(driver, settings["base_url"]).verify_back_forward_stability(case)
    assert_stable(case_context, case, result)


def test_nav_forward_restore_stability(driver, settings, case_context):
    case = nav_data["history_cases"][1]
    case_context(case)
    result = NavHandle(driver, settings["base_url"]).verify_forward_stability(case)
    assert_stable(case_context, case, result)
