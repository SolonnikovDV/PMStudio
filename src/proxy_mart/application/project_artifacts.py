from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from proxy_mart.domain.entities import ArtifactType, GeneratedArtifact, ProxyMartSpec, ReleaseNoteRecord, ReleaseSpec


RELEASE_NOTES_DB_RELATIVE_PATH = "release_notes_db/develops.db"
README_RELATIVE_PATH = "README.md"
MASTER_CHANGELOG_RELATIVE_PATH = "master_changelog.xml"

README_HEADER = """## RELEASE NOTES: "Витрины для BI на GP"
|Dist version | Marts module |Comment| Author| Created at|
|:------------|:-------------|:------|:------|:----------|
"""


def build_release_note_record(release: ReleaseSpec, created_at: str | None = None) -> ReleaseNoteRecord:
    return ReleaseNoteRecord(
        dist_version=release.version,
        dev_label=release.dev_label.strip(),
        dev_comment=release.dev_comment.strip(),
        author=release.developer.strip(),
        created_at=created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        sm_name=release.sm_name,
    )


class ProjectArtifactGenerator:
    def render(
        self,
        spec: ProxyMartSpec,
        core_artifacts: list[GeneratedArtifact],
        workspace_path: str = "",
        release_note: ReleaseNoteRecord | None = None,
    ) -> list[GeneratedArtifact]:
        record = release_note or build_release_note_record(spec.release)
        return [
            self._master_changelog(spec, core_artifacts),
            self._release_notes_db_preview(record),
            self._readme(workspace_path, record),
        ]

    def _master_changelog(self, spec: ProxyMartSpec, core_artifacts: list[GeneratedArtifact]) -> GeneratedArtifact:
        ordered_artifacts = sorted(
            (artifact for artifact in core_artifacts if artifact.changeset_order is not None),
            key=lambda artifact: artifact.changeset_order or 0,
        )
        change_sets = []
        for index, artifact in enumerate(ordered_artifacts, start=1):
            change_sets.append(
                f"""    <changeSet
        id="{index}" author="{escape(spec.release.developer, quote=True)}" runAlways="true" runOnChange="true">
        <sqlFile path="{escape(artifact.relative_path, quote=True)}" splitStatements="false" relativeToChangelogFile="true"/>
    </changeSet>"""
            )
        content = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-3.1.xsd">

{change_sets}

</databaseChangeLog>""".format(change_sets="\n\n".join(change_sets))
        return GeneratedArtifact(
            artifact_type=ArtifactType.MASTER_CHANGELOG_XML,
            file_name=MASTER_CHANGELOG_RELATIVE_PATH,
            relative_path=MASTER_CHANGELOG_RELATIVE_PATH,
            content=content.rstrip() + "\n",
            editable=True,
        )

    def _readme(self, workspace_path: str, record: ReleaseNoteRecord) -> GeneratedArtifact:
        current_content = self._read_existing_readme(workspace_path)
        row = f"|{record.dist_version}|{record.sm_name}|{record.dev_comment}|{record.author}|{record.created_at}|"
        content = current_content.rstrip() + "\n" + row + "\n"
        return GeneratedArtifact(
            artifact_type=ArtifactType.README_MD,
            file_name=README_RELATIVE_PATH,
            relative_path=README_RELATIVE_PATH,
            content=content,
            editable=True,
        )

    def _release_notes_db_preview(self, record: ReleaseNoteRecord) -> GeneratedArtifact:
        content = f"""-- SQLite target: {RELEASE_NOTES_DB_RELATIVE_PATH}
create table if not exists release_notes (
    dist_version text,
    dev_label text,
    dev_comment text,
    author text,
    created_at text
);

insert into release_notes (dist_version, dev_label, dev_comment, author, created_at)
values (
    '{self._sql_literal(record.dist_version)}',
    '{self._sql_literal(record.dev_label)}',
    '{self._sql_literal(record.dev_comment)}',
    '{self._sql_literal(record.author)}',
    '{self._sql_literal(record.created_at)}'
);"""
        return GeneratedArtifact(
            artifact_type=ArtifactType.RELEASE_NOTES_DB,
            file_name="develops.db",
            relative_path=RELEASE_NOTES_DB_RELATIVE_PATH,
            content=content.rstrip() + "\n",
            editable=False,
        )

    @staticmethod
    def _read_existing_readme(workspace_path: str) -> str:
        if workspace_path.strip():
            readme_path = Path(workspace_path).expanduser() / README_RELATIVE_PATH
            if readme_path.exists() and readme_path.is_file():
                return readme_path.read_text(encoding="utf-8")
        return README_HEADER

    @staticmethod
    def _sql_literal(value: str) -> str:
        return value.replace("'", "''")
