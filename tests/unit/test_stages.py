from proxy_mart.application.stages import build_stage_statuses


def test_stage_statuses_mark_validation_failed_on_errors() -> None:
    stages = build_stage_statuses(False, ["error"], [])

    assert stages[0].status == "failed"
    assert stages[5].status == "not_started"


def test_stage_statuses_mark_preview_passed_when_artifacts_exist() -> None:
    stages = build_stage_statuses(True, [], [])

    assert stages[0].status == "passed"
    assert stages[5].status == "passed"


def test_stage_statuses_accept_apply_status() -> None:
    stages = build_stage_statuses(True, [], [], "warning")

    assert stages[6].title == "Apply"
    assert stages[6].status == "warning"

