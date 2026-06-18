from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from proxy_mart.application.artifact_store import DEFAULT_TARGET_SUBDIR
from proxy_mart.application.project_artifacts import RELEASE_NOTES_DB_RELATIVE_PATH
from proxy_mart.application.validators import bump_version, build_release_version
from proxy_mart.domain.policies import NamingPolicy
from proxy_mart.infrastructure.persistence.release_repository import ReleaseRepository


class ReleaseConflictScenario(str, Enum):
    NONE = "none"
    BOTH = "both"
    VERSION_ONLY = "version_only"
    FILES_ONLY = "files_only"


@dataclass(frozen=True)
class ReleaseConflictState:
    scenario: ReleaseConflictScenario
    version_in_db: bool
    files_exist: bool
    release_version: str
    suggested_version: str
    mart_relative_path: str
    warning: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "scenario": self.scenario.value,
            "versionInDb": self.version_in_db,
            "filesExist": self.files_exist,
            "releaseVersion": self.release_version,
            "suggestedVersion": self.suggested_version,
            "martRelativePath": self.mart_relative_path,
            "warning": self.warning,
        }


def mart_relative_directory(target_subdir: str, table_name: str) -> str:
    mart_dir = NamingPolicy.normalize_table_name(table_name)
    target = (target_subdir or DEFAULT_TARGET_SUBDIR).strip() or DEFAULT_TARGET_SUBDIR
    if target == ".":
        return mart_dir
    return str(Path(target) / mart_dir)


def mart_files_exist(workspace_path: str, target_subdir: str, table_name: str) -> bool:
    if not workspace_path.strip() or not table_name.strip():
        return False
    root = Path(workspace_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return False
    mart_path = root / mart_relative_directory(target_subdir, table_name)
    if not mart_path.exists() or not mart_path.is_dir():
        return False
    return any(path.is_file() for path in mart_path.rglob("*"))


def build_release_conflict_warning(
    scenario: ReleaseConflictScenario,
    release_version: str,
    suggested_version: str,
    mart_relative_path: str,
) -> str | None:
    if scenario is ReleaseConflictScenario.BOTH:
        return (
            f"Версия `{release_version}` уже есть в develops.db, а объекты витрины уже существуют "
            f"в `{mart_relative_path}`. Включите overwrite для перезаписи версии и файлов "
            f"или поднимите/измените Version, например `{suggested_version}`, и включите overwrite."
        )
    if scenario is ReleaseConflictScenario.VERSION_ONLY:
        return (
            f"Версия `{release_version}` уже есть в develops.db, но файлов витрины в `{mart_relative_path}` ещё нет. "
            f"Поднимите версию, например `{suggested_version}`, или измените Version вручную и включите overwrite."
        )
    if scenario is ReleaseConflictScenario.FILES_ONLY:
        return (
            f"Объекты витрины уже существуют в `{mart_relative_path}`, но версия `{release_version}` "
            f"в develops.db свободна. Включите overwrite для перезаписи файлов."
        )
    return None


def assess_release_conflict(
    workspace_path: str,
    version_mask: str,
    branch_suffix: str,
    target_subdir: str,
    table_name: str,
) -> ReleaseConflictState:
    release_version, _ = build_release_version(version_mask, branch_suffix)
    suggested_version, _ = build_release_version(bump_version(version_mask), branch_suffix)
    mart_path = mart_relative_directory(target_subdir, table_name)

    version_in_db = False
    if workspace_path.strip():
        db_path = Path(workspace_path).expanduser() / RELEASE_NOTES_DB_RELATIVE_PATH
        version_in_db = ReleaseRepository(db_path).version_exists(release_version)

    files_exist = mart_files_exist(workspace_path, target_subdir, table_name)

    if version_in_db and files_exist:
        scenario = ReleaseConflictScenario.BOTH
    elif version_in_db:
        scenario = ReleaseConflictScenario.VERSION_ONLY
    elif files_exist:
        scenario = ReleaseConflictScenario.FILES_ONLY
    else:
        scenario = ReleaseConflictScenario.NONE

    warning = build_release_conflict_warning(scenario, release_version, suggested_version, mart_path)
    return ReleaseConflictState(
        scenario=scenario,
        version_in_db=version_in_db,
        files_exist=files_exist,
        release_version=release_version,
        suggested_version=suggested_version,
        mart_relative_path=mart_path,
        warning=warning,
    )


def should_show_release_conflict_warning(state: ReleaseConflictState, overwrite_existing: bool) -> bool:
    if state.scenario is ReleaseConflictScenario.NONE:
        return False
    return not overwrite_existing
