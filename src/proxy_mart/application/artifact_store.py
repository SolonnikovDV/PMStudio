from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from proxy_mart.domain.entities import GeneratedArtifact


DEFAULT_TARGET_SUBDIR = "greenplum/scripts/_srv_scripts/changelog"


@dataclass(frozen=True)
class StoredArtifact:
    file_name: str
    relative_path: str
    absolute_path: Path
    status: str


class ArtifactStore:
    def __init__(self, workspace_path: str, target_subdir: str = DEFAULT_TARGET_SUBDIR) -> None:
        if not workspace_path.strip():
            raise ValueError("Git clone path обязателен для Apply to project.")
        self.workspace_root = Path(workspace_path).expanduser().resolve()
        self.target_subdir = self._safe_relative_path(target_subdir or DEFAULT_TARGET_SUBDIR)

    def save(self, artifacts: list[GeneratedArtifact], overwrite: bool = False) -> list[StoredArtifact]:
        if not self.workspace_root.exists():
            raise ValueError("Git clone path не найден.")
        self._ensure_inside_workspace(self.workspace_root / self.target_subdir)
        target_root = self.workspace_root / self.target_subdir
        target_root.mkdir(parents=True, exist_ok=True)

        results: list[StoredArtifact] = []
        for artifact in artifacts:
            relative_path = self._safe_relative_path(artifact.relative_path)
            absolute_path = self.workspace_root / relative_path
            self._ensure_inside_workspace(absolute_path)
            absolute_path.parent.mkdir(parents=True, exist_ok=True)
            if absolute_path.exists() and not overwrite:
                results.append(StoredArtifact(artifact.file_name, str(relative_path), absolute_path, "skipped"))
                continue
            absolute_path.write_text(artifact.content, encoding="utf-8")
            results.append(StoredArtifact(artifact.file_name, str(relative_path), absolute_path, "saved"))
        return results

    def with_target_path(self, artifact: GeneratedArtifact) -> GeneratedArtifact:
        relative_path = self.target_subdir / artifact.file_name
        return GeneratedArtifact(
            artifact_type=artifact.artifact_type,
            file_name=artifact.file_name,
            relative_path=str(relative_path),
            content=artifact.content,
            changeset_order=artifact.changeset_order,
            editable=artifact.editable,
        )

    @staticmethod
    def _safe_relative_path(value: str) -> Path:
        path = Path(value.strip())
        if path.is_absolute():
            raise ValueError("Target folder должен быть относительным путем внутри Git clone path.")
        if any(part == ".." for part in path.parts):
            raise ValueError("Target folder не может указывать выше Git clone path.")
        return path

    def _ensure_inside_workspace(self, path: Path) -> None:
        try:
            path.resolve().relative_to(self.workspace_root)
        except ValueError as exc:
            raise ValueError("Target folder должен находиться внутри Git clone path.") from exc


def validate_project_paths(workspace_path: str, target_subdir: str, strict_project: bool = False) -> None:
    if not workspace_path.strip():
        if strict_project:
            raise ValueError("В normal mode нужно указать Git clone path.")
        return
    workspace_root = Path(workspace_path).expanduser().resolve()
    if not workspace_root.exists() or not workspace_root.is_dir():
        raise ValueError("Git clone path не найден.")
    if strict_project and workspace_root.name != "greenplum_releases":
        raise ValueError("В normal mode Git clone path должен указывать на проект greenplum_releases.")
    target_path = ArtifactStore._safe_relative_path(target_subdir or DEFAULT_TARGET_SUBDIR)
    resolved_target = (workspace_root / target_path).resolve()
    try:
        resolved_target.relative_to(workspace_root)
    except ValueError as exc:
        raise ValueError("Target folder должен находиться внутри Git clone path.") from exc
    if strict_project and workspace_root.name != "greenplum_releases":
        raise ValueError("В normal mode Target folder должен находиться внутри проекта greenplum_releases.")
