from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StageStatus:
    key: str
    title: str
    status: str
    summary: str


def build_stage_statuses(
    has_preview: bool,
    errors: list[str],
    warnings: list[str],
    apply_status: str = "not_started",
) -> list[StageStatus]:
    validation_status = "failed" if errors else "warning" if warnings else "passed"
    preview_status = "passed" if has_preview else "not_started"
    return [
        StageStatus("workspace", "Workspace", validation_status, "Путь, режим тестирования и имя ветки."),
        StageStatus("proxy-mart", "Proxy Mart and Attributes", validation_status, "Имя витрины, атрибуты и ключи."),
        StageStatus("filters", "Filters", validation_status, "Date/custom фильтры и SQL where-блок."),
        StageStatus("release", "Release", validation_status, "Версия, Developer и DevOps/DevSecOps поля."),
        StageStatus("validation", "Validation", validation_status, "Ошибки и предупреждения формы."),
        StageStatus("preview", "Preview", preview_status, "Сгенерированные SQL/YAML/JSON объекты."),
        StageStatus("create", "Apply", apply_status, "Запись файлов в выбранный Git clone path."),
    ]

