def assert_stable(case_context, case, result):
    case_context(case, actual=result.get("actual", {}), stable=result.get("stable", False))
    assert result.get("stable") is True, result
