from pathlib import Path

from proxy_mart.application.project_artifacts import build_release_note_record
from proxy_mart.application.release_conflict import (
    ReleaseConflictScenario,
    assess_release_conflict,
    build_release_conflict_warning,
    mart_files_exist,
    mart_relative_directory,
    should_show_release_conflict_warning,
)
from proxy_mart.domain.entities import ReleaseSpec
from proxy_mart.infrastructure.persistence.release_repository import ReleaseRepository


def test_mart_relative_directory_uses_target_subdir() -> None:
    assert mart_relative_directory("greenplum/scripts/_srv_scripts/changelog", "Test Mart!") == (
        "greenplum/scripts/_srv_scripts/changelog/test_mart"
    )


def test_mart_relative_directory_uses_root_for_dot_target() -> None:
    assert mart_relative_directory(".", "Test Mart!") == "test_mart"


def test_build_release_conflict_warning_for_both_scenario() -> None:
    warning = build_release_conflict_warning(
        ReleaseConflictScenario.BOTH,
        "D-00.000.00-01_test-mart",
        "D-00.000.00-02_test-mart",
        "greenplum/scripts/_srv_scripts/changelog/test_mart",
    )

    assert warning is not None
    assert "develops.db" in warning
    assert "overwrite" in warning
    assert "D-00.000.00-02_test-mart" in warning


def test_assess_release_conflict_detects_files_only(tmp_path: Path) -> None:
    workspace = tmp_path / "greenplum_releases"
    mart_dir = workspace / "greenplum/scripts/_srv_scripts/changelog/test_mart"
    mart_dir.mkdir(parents=True)
    (mart_dir / "t_stg_test_mart.sql").write_text("select 1;", encoding="utf-8")

    state = assess_release_conflict(
        str(workspace),
        "D-00.000.00-00",
        "test-mart",
        "greenplum/scripts/_srv_scripts/changelog",
        "test_mart",
    )

    assert state.scenario is ReleaseConflictScenario.FILES_ONLY
    assert not state.version_in_db
    assert state.files_exist
    assert state.warning is not None
    assert "overwrite" in state.warning


def test_assess_release_conflict_detects_version_only(tmp_path: Path) -> None:
    workspace = tmp_path / "greenplum_releases"
    workspace.mkdir()
    release = ReleaseSpec(
        version="D-00.000.00-00_test-mart",
        developer="Dev",
        dev_label="label",
        dev_comment="comment",
    )
    ReleaseRepository(workspace / "release_notes_db/develops.db").insert(build_release_note_record(release))

    state = assess_release_conflict(
        str(workspace),
        "D-00.000.00-00",
        "test-mart",
        "greenplum/scripts/_srv_scripts/changelog",
        "test_mart",
    )

    assert state.scenario is ReleaseConflictScenario.VERSION_ONLY
    assert state.version_in_db
    assert not state.files_exist
    assert state.warning is not None
    assert "ещё нет" in state.warning


def test_assess_release_conflict_detects_both(tmp_path: Path) -> None:
    workspace = tmp_path / "greenplum_releases"
    mart_dir = workspace / "greenplum/scripts/_srv_scripts/changelog/test_mart"
    mart_dir.mkdir(parents=True)
    (mart_dir / "t_stg_test_mart.sql").write_text("select 1;", encoding="utf-8")
    release = ReleaseSpec(
        version="D-00.000.00-00_test-mart",
        developer="Dev",
        dev_label="label",
        dev_comment="comment",
    )
    ReleaseRepository(workspace / "release_notes_db/develops.db").insert(build_release_note_record(release))

    state = assess_release_conflict(
        str(workspace),
        "D-00.000.00-00",
        "test-mart",
        "greenplum/scripts/_srv_scripts/changelog",
        "test_mart",
    )

    assert state.scenario is ReleaseConflictScenario.BOTH
    assert state.version_in_db
    assert state.files_exist


def test_mart_files_exist_ignores_empty_directory(tmp_path: Path) -> None:
    workspace = tmp_path / "greenplum_releases"
    mart_dir = workspace / "greenplum/scripts/_srv_scripts/changelog/test_mart"
    mart_dir.mkdir(parents=True)

    assert not mart_files_exist(str(workspace), "greenplum/scripts/_srv_scripts/changelog", "test_mart")


def test_should_show_release_conflict_warning_respects_overwrite_toggle(tmp_path: Path) -> None:
    workspace = tmp_path / "greenplum_releases"
    mart_dir = workspace / "test_mart"
    mart_dir.mkdir(parents=True)
    (mart_dir / "t_stg_test_mart.sql").write_text("select 1;", encoding="utf-8")
    state = assess_release_conflict(str(workspace), "D-00.000.00-00", "test-mart", ".", "test_mart")

    assert state.scenario is ReleaseConflictScenario.FILES_ONLY
    assert should_show_release_conflict_warning(state, overwrite_existing=False)
    assert not should_show_release_conflict_warning(state, overwrite_existing=True)
