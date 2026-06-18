import sqlite3
from pathlib import Path

import pytest

from proxy_mart.application.generator import ProxyMartGenerator
from proxy_mart.application.project_artifacts import (
    RELEASE_NOTES_DB_RELATIVE_PATH,
    ProjectArtifactGenerator,
    build_release_note_record,
)
from proxy_mart.domain.entities import ArtifactType, ColumnSpec, ProxyMartSpec, ReleaseSpec
from proxy_mart.infrastructure.persistence.release_repository import ReleaseRepository
from proxy_mart.web.routes.pages import apply_artifacts


def make_spec() -> ProxyMartSpec:
    return ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        release=ReleaseSpec(
            version="D-01.000.00-01_proxy-mart",
            developer="Solonnikov-DV",
            dev_label="[прокси] Issue status",
            dev_comment="[прокси] Release issue status",
        ),
    )


def test_project_artifacts_include_root_changelog_readme_and_db_preview(tmp_path: Path) -> None:
    spec = make_spec()
    core_artifacts = ProxyMartGenerator().render(spec)
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")

    artifacts = ProjectArtifactGenerator().render(spec, core_artifacts, str(tmp_path), record)
    by_type = {artifact.artifact_type: artifact for artifact in artifacts}

    assert by_type[ArtifactType.MASTER_CHANGELOG_XML].relative_path == "master_changelog.xml"
    assert by_type[ArtifactType.README_MD].relative_path == "README.md"
    assert by_type[ArtifactType.RELEASE_NOTES_DB].relative_path == RELEASE_NOTES_DB_RELATIVE_PATH
    assert '<sqlFile path="greenplum/scripts/_srv_scripts/changelog/issue_status/t_stg_issue_status.sql"' in by_type[
        ArtifactType.MASTER_CHANGELOG_XML
    ].content
    assert "ctl/ctl_stg_issue_status.yaml" not in by_type[ArtifactType.MASTER_CHANGELOG_XML].content
    assert "devops.json" not in by_type[ArtifactType.MASTER_CHANGELOG_XML].content
    assert "devsecops.yaml" not in by_type[ArtifactType.MASTER_CHANGELOG_XML].content
    assert "|D-01.000.00-01_proxy-mart|Расчет источников|[прокси] Release issue status|Solonnikov-DV|2026-06-17 15:00:00|" in by_type[
        ArtifactType.README_MD
    ].content
    assert "insert into release_notes" in by_type[ArtifactType.RELEASE_NOTES_DB].content


def test_project_readme_preview_appends_existing_content(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("header\n|old|row|\n", encoding="utf-8")
    spec = make_spec()
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")

    readme = next(
        artifact
        for artifact in ProjectArtifactGenerator().render(spec, ProxyMartGenerator().render(spec), str(tmp_path), record)
        if artifact.artifact_type is ArtifactType.README_MD
    )

    assert readme.content.startswith("header\n|old|row|")
    assert readme.content.endswith(
        "|D-01.000.00-01_proxy-mart|Расчет источников|[прокси] Release issue status|Solonnikov-DV|2026-06-17 15:00:00|\n"
    )


def test_release_repository_inserts_develops_db_record(tmp_path: Path) -> None:
    spec = make_spec()
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")
    db_path = tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH

    ReleaseRepository(db_path).insert(record)

    with sqlite3.connect(db_path) as connection:
        row = connection.execute("select dist_version, dev_label, dev_comment, author, created_at from release_notes").fetchone()
    assert row == (
        "D-01.000.00-01_proxy-mart",
        "[прокси] Issue status",
        "[прокси] Release issue status",
        "Solonnikov-DV",
        "2026-06-17 15:00:00",
    )


def test_release_repository_rejects_duplicate_dist_version(tmp_path: Path) -> None:
    record = build_release_note_record(make_spec().release, "2026-06-17 15:00:00")
    repository = ReleaseRepository(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH)

    repository.insert(record)

    with pytest.raises(ValueError, match="уже есть"):
        repository.insert(record)


def test_release_repository_overwrites_duplicate_dist_version(tmp_path: Path) -> None:
    original = build_release_note_record(make_spec().release, "2026-06-17 15:00:00")
    updated = build_release_note_record(
        make_spec().release.__class__(
            version=make_spec().release.version,
            developer="Updated-Author",
            dev_label="[прокси] Updated label",
            dev_comment="[прокси] Updated comment",
        ),
        "2026-06-17 16:00:00",
    )
    repository = ReleaseRepository(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH)

    repository.insert(original)
    repository.insert(updated, overwrite=True)

    with sqlite3.connect(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH) as connection:
        rows = connection.execute(
            "select dist_version, dev_label, dev_comment, author, created_at from release_notes"
        ).fetchall()
    assert rows == [
        (
            "D-01.000.00-01_proxy-mart",
            "[прокси] Updated label",
            "[прокси] Updated comment",
            "Updated-Author",
            "2026-06-17 16:00:00",
        )
    ]


def test_apply_artifacts_writes_core_project_files_and_release_db(tmp_path: Path) -> None:
    spec = make_spec()
    core_artifacts = ProxyMartGenerator().render(spec)
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")
    artifacts = core_artifacts + ProjectArtifactGenerator().render(spec, core_artifacts, str(tmp_path), record)

    results, completed, status, errors, warnings = apply_artifacts(
        True,
        str(tmp_path),
        "greenplum/scripts/_srv_scripts/changelog",
        artifacts,
        record,
        overwrite_existing=False,
    )

    assert completed is True
    assert status == "passed"
    assert errors == []
    assert warnings == []
    assert {result.relative_path for result in results} >= {
        "master_changelog.xml",
        "README.md",
        RELEASE_NOTES_DB_RELATIVE_PATH,
        "greenplum/scripts/_srv_scripts/changelog/issue_status/t_stg_issue_status.sql",
        "ctl/ctl_stg_issue_status.yaml",
        "devops.json",
        "devsecops.yaml",
    }
    assert (tmp_path / "master_changelog.xml").exists()
    assert (tmp_path / "README.md").exists()
    assert (tmp_path / "ctl/ctl_stg_issue_status.yaml").exists()
    assert (tmp_path / "devops.json").exists()
    assert (tmp_path / "devsecops.yaml").exists()
    with sqlite3.connect(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH) as connection:
        count = connection.execute("select count(*) from release_notes").fetchone()[0]
    assert count == 1


def test_apply_artifacts_overwrites_release_db_when_checkbox_enabled(tmp_path: Path) -> None:
    spec = make_spec()
    core_artifacts = ProxyMartGenerator().render(spec)
    first_record = build_release_note_record(spec.release, "2026-06-17 15:00:00")
    second_record = build_release_note_record(
        ReleaseSpec(
            version=spec.release.version,
            developer="Updated-Author",
            dev_label="[прокси] Updated label",
            dev_comment="[прокси] Updated comment",
        ),
        "2026-06-17 16:00:00",
    )
    artifacts = core_artifacts + ProjectArtifactGenerator().render(spec, core_artifacts, str(tmp_path), second_record)

    ReleaseRepository(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH).insert(first_record)
    _results, completed, status, errors, warnings = apply_artifacts(
        True,
        str(tmp_path),
        "greenplum/scripts/_srv_scripts/changelog",
        artifacts,
        second_record,
        overwrite_existing=True,
    )

    assert completed is True
    assert status == "passed"
    assert errors == []
    assert warnings == []
    with sqlite3.connect(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH) as connection:
        rows = connection.execute("select dev_label, dev_comment, author from release_notes").fetchall()
    assert rows == [("[прокси] Updated label", "[прокси] Updated comment", "Updated-Author")]


def test_apply_artifacts_does_not_write_db_or_project_files_when_text_files_are_skipped(tmp_path: Path) -> None:
    spec = make_spec()
    core_artifacts = ProxyMartGenerator().render(spec)
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")
    artifacts = core_artifacts + ProjectArtifactGenerator().render(spec, core_artifacts, str(tmp_path), record)
    existing_sql = tmp_path / "greenplum/scripts/_srv_scripts/changelog/issue_status/t_stg_issue_status.sql"
    existing_sql.parent.mkdir(parents=True)
    existing_sql.write_text("stable sql\n", encoding="utf-8")

    results, completed, status, errors, warnings = apply_artifacts(
        True,
        str(tmp_path),
        "greenplum/scripts/_srv_scripts/changelog",
        artifacts,
        record,
        overwrite_existing=False,
    )

    assert completed is True
    assert status == "warning"
    assert errors == []
    assert warnings == [
        "Apply не выполнен: часть файлов уже существует. Включите overwrite для перезаписи или измените версию/путь."
    ]
    assert [(result.status, result.relative_path) for result in results] == [
        ("skipped", "greenplum/scripts/_srv_scripts/changelog/issue_status/t_stg_issue_status.sql")
    ]
    assert existing_sql.read_text(encoding="utf-8") == "stable sql\n"
    assert not (tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH).exists()
    assert not (tmp_path / "master_changelog.xml").exists()
    assert not (tmp_path / "README.md").exists()


def test_apply_artifacts_rolls_back_files_when_release_db_write_fails(tmp_path: Path) -> None:
    spec = make_spec()
    core_artifacts = ProxyMartGenerator().render(spec)
    record = build_release_note_record(spec.release, "2026-06-17 15:00:00")
    artifacts = core_artifacts + ProjectArtifactGenerator().render(spec, core_artifacts, str(tmp_path), record)
    generated_sql = tmp_path / "greenplum/scripts/_srv_scripts/changelog/issue_status/t_stg_issue_status.sql"
    generated_readme = tmp_path / "README.md"
    ReleaseRepository(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH).insert(record)

    _results, completed, status, errors, warnings = apply_artifacts(
        True,
        str(tmp_path),
        "greenplum/scripts/_srv_scripts/changelog",
        artifacts,
        record,
        overwrite_existing=False,
    )

    assert completed is True
    assert status == "failed"
    assert errors == ["Версия `D-01.000.00-01_proxy-mart` уже есть в release_notes_db/develops.db."]
    assert warnings == []
    assert not generated_sql.exists()
    assert not generated_readme.exists()
    with sqlite3.connect(tmp_path / RELEASE_NOTES_DB_RELATIVE_PATH) as connection:
        assert connection.execute("select count(*) from release_notes").fetchone()[0] == 1
