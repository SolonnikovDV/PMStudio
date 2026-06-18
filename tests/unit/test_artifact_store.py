from pathlib import Path

import pytest

from proxy_mart.application.artifact_store import ArtifactStore, validate_project_paths
from proxy_mart.domain.entities import ArtifactType, GeneratedArtifact


def make_artifact(relative_path: str = "greenplum/scripts/_srv_scripts/changelog/test.sql") -> GeneratedArtifact:
    return GeneratedArtifact(
        artifact_type=ArtifactType.FUNCTION,
        file_name="test.sql",
        relative_path=relative_path,
        content="select 1;\n",
    )


def test_artifact_store_writes_generated_file(tmp_path: Path) -> None:
    result = ArtifactStore(str(tmp_path)).save([make_artifact()])

    assert result[0].status == "saved"
    assert (tmp_path / "greenplum/scripts/_srv_scripts/changelog/test.sql").read_text() == "select 1;\n"


def test_artifact_store_writes_to_workspace_root_for_dot_target(tmp_path: Path) -> None:
    result = ArtifactStore(str(tmp_path), ".").save([make_artifact("test.sql")])

    assert result[0].status == "saved"
    assert (tmp_path / "test.sql").read_text() == "select 1;\n"


def test_artifact_store_skips_existing_file_without_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "greenplum/scripts/_srv_scripts/changelog/test.sql"
    target.parent.mkdir(parents=True)
    target.write_text("old\n")

    result = ArtifactStore(str(tmp_path)).save([make_artifact()], overwrite=False)

    assert result[0].status == "skipped"
    assert target.read_text() == "old\n"


def test_artifact_store_rejects_unsafe_relative_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="выше Git clone path"):
        ArtifactStore(str(tmp_path), "../outside")


def test_artifact_store_rejects_absolute_target_path(tmp_path: Path) -> None:
    absolute_target = Path(tmp_path.anchor) / "outside"

    with pytest.raises(ValueError, match="относительным"):
        ArtifactStore(str(tmp_path), str(absolute_target))


def test_artifact_store_rejects_artifact_path_above_workspace(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ArtifactStore(str(tmp_path)).save([make_artifact("../outside.sql")])


def test_validate_project_paths_requires_greenplum_releases_in_strict_mode(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        validate_project_paths(str(tmp_path), "greenplum/scripts/_srv_scripts/changelog", strict_project=True)


def test_validate_project_paths_rejects_nested_greenplum_releases_name_in_strict_mode(tmp_path: Path) -> None:
    nested = tmp_path / "greenplum_releases" / "other_project"
    nested.mkdir(parents=True)

    with pytest.raises(ValueError, match="greenplum_releases"):
        validate_project_paths(str(nested), "greenplum/scripts/_srv_scripts/changelog", strict_project=True)


def test_validate_project_paths_accepts_greenplum_releases_in_strict_mode(tmp_path: Path) -> None:
    project_root = tmp_path / "greenplum_releases"
    project_root.mkdir()

    validate_project_paths(str(project_root), "greenplum/scripts/_srv_scripts/changelog", strict_project=True)


def test_validate_project_paths_ignores_greenplum_name_in_testing_mode(tmp_path: Path) -> None:
    validate_project_paths(str(tmp_path), "greenplum/scripts/_srv_scripts/changelog", strict_project=False)


def test_validate_project_paths_rejects_target_escape_in_testing_mode(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        validate_project_paths(str(tmp_path), "../outside", strict_project=False)
