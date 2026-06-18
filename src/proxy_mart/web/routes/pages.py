from __future__ import annotations

from pathlib import Path

from dataclasses import dataclass

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.datastructures import FormData

from proxy_mart.application.about_content import build_about_page_content
from proxy_mart.application.artifact_store import (
    DEFAULT_TARGET_SUBDIR,
    ArtifactStore,
    StoredArtifact,
    validate_project_paths,
)
from proxy_mart.application.directory_scanner import DirectoryScanner
from proxy_mart.application.generator import ProxyMartGenerator
from proxy_mart.application.project_artifacts import (
    RELEASE_NOTES_DB_RELATIVE_PATH,
    ProjectArtifactGenerator,
    build_release_note_record,
)
from proxy_mart.application.release_conflict import (
    assess_release_conflict,
    should_show_release_conflict_warning,
)
from proxy_mart.application.stages import build_stage_statuses
from proxy_mart.application.ui_defaults import UI_DEFAULTS
from proxy_mart.application.validators import (
    AttributeParser,
    build_branch_name,
    build_release_version,
    normalize_filters,
    validate_emails,
    validate_pxf_subscription,
)
from proxy_mart.domain.entities import (
    ArtifactType,
    DateFilterOperator,
    LoadMode,
    ProxyMartSpec,
    ReleaseNoteRecord,
    ReleaseSpec,
    WorkspaceMode,
    WorkspaceSpec,
)
from proxy_mart.infrastructure.persistence.release_repository import ReleaseRepository

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).parents[1] / "templates")


EXAMPLE_COLUMNS = """id string,
name string,
"key" string,
"owner" string,
created_on timestamp"""
HIVE_TYPES = [
    "bigint",
    "bool",
    "boolean",
    "char",
    "date",
    "decimal",
    "double",
    "float",
    "int",
    "integer",
    "smallint",
    "string",
    "timestamp",
    "tinyint",
    "varchar",
]


@dataclass(frozen=True)
class GenerationForm:
    table_name: str
    workspace_mode: str
    workspace_path: str
    target_subdir: str
    branch_suffix: str
    load_mode: str
    distribution_key: str
    subscription: str
    external_prefix: str
    columns_text: str
    date_filter_column: str
    date_filter_operator: str
    custom_filters: list[str]
    version: str
    developer: str
    dev_label: str
    dev_comment: str
    mus_po_mail: str
    cron_expression: str
    bump_version_on_apply: bool
    overwrite_existing: bool

    @classmethod
    def from_form_data(cls, form_data: FormData) -> "GenerationForm":
        return cls(
            table_name=form_text(form_data, "table_name"),
            workspace_mode=form_text(form_data, "workspace_mode", WorkspaceMode.TESTING.value),
            workspace_path=form_text(form_data, "workspace_path"),
            target_subdir=form_text(form_data, "target_subdir", UI_DEFAULTS.target_subdir),
            branch_suffix=form_text(form_data, "branch_suffix", UI_DEFAULTS.branch_suffix),
            load_mode=form_text(form_data, "load_mode", LoadMode.REPLACE_ALL.value),
            distribution_key=form_text(form_data, "distribution_key", "id"),
            subscription=form_text(form_data, "subscription", UI_DEFAULTS.subscription),
            external_prefix=form_text(form_data, "external_prefix", UI_DEFAULTS.external_prefix),
            columns_text=form_text(form_data, "columns_text", EXAMPLE_COLUMNS),
            date_filter_column=form_text(form_data, "date_filter_column"),
            date_filter_operator=form_text(form_data, "date_filter_operator", DateFilterOperator.BETWEEN.value),
            custom_filters=[str(value) for value in form_data.getlist("custom_filters")],
            version=form_text(form_data, "version", UI_DEFAULTS.version),
            developer=form_text(form_data, "developer", UI_DEFAULTS.developer),
            dev_label=form_text(form_data, "dev_label", UI_DEFAULTS.dev_label),
            dev_comment=form_text(form_data, "dev_comment", UI_DEFAULTS.dev_comment),
            mus_po_mail=form_text(form_data, "mus_po_mail", UI_DEFAULTS.mus_po_mail),
            cron_expression=form_text(form_data, "cron_expression", UI_DEFAULTS.cron_expression),
            bump_version_on_apply=form_data.get("bump_version_on_apply") == "true",
            overwrite_existing=form_data.get("overwrite_existing") == "true",
        )


def form_text(form_data: FormData, field_name: str, default: str = "") -> str:
    value = form_data.get(field_name, default)
    if value is None:
        return ""
    return str(value).strip()


def validate_release_note_fields(form_data: GenerationForm) -> list[str]:
    errors = []
    if not form_data.dev_label:
        errors.append("dev_label обязателен для release_notes_db/develops.db.")
    if not form_data.dev_comment:
        errors.append("dev_comment обязателен для release_notes_db/develops.db и README.md.")
    return errors


def release_browser_session_resources() -> None:
    """Hook for future per-browser resources; currently keeps the endpoint explicit and testable."""
    return None


def apply_artifacts(
    apply_to_project: bool,
    workspace_path: str,
    target_subdir: str,
    artifacts: list,
    release_note: ReleaseNoteRecord | None,
    overwrite_existing: bool,
) -> tuple[list[StoredArtifact], bool, str, list[str], list[str]]:
    if not apply_to_project:
        return [], False, "not_started", [], []
    artifact_store = ArtifactStore(workspace_path, target_subdir)
    text_artifacts = [
        artifact
        for artifact in artifacts
        if artifact.artifact_type is not ArtifactType.RELEASE_NOTES_DB
    ]
    try:
        text_targets = [(artifact, resolve_artifact_path(artifact_store, artifact)) for artifact in text_artifacts]
    except ValueError as exc:
        return [], True, "failed", [str(exc)], []
    if not overwrite_existing:
        skipped = [
            StoredArtifact(artifact.file_name, artifact.relative_path, absolute_path, "skipped")
            for artifact, absolute_path in text_targets
            if absolute_path.exists()
        ]
        if skipped:
            return skipped, True, "warning", [], [
                "Apply не выполнен: часть файлов уже существует. Включите overwrite для перезаписи или измените версию/путь."
            ]
    file_snapshots = snapshot_files([absolute_path for _artifact, absolute_path in text_targets])
    db_path = artifact_store.workspace_root / RELEASE_NOTES_DB_RELATIVE_PATH
    db_snapshot = snapshot_file(db_path)
    try:
        results = write_text_artifacts(text_targets)
        if release_note is not None:
            ReleaseRepository(db_path).insert(release_note, overwrite=overwrite_existing)
            results.append(StoredArtifact("develops.db", RELEASE_NOTES_DB_RELATIVE_PATH, db_path, "saved"))
    except (OSError, ValueError) as exc:
        restore_files(file_snapshots)
        restore_file(db_path, db_snapshot)
        return [], True, "failed", [str(exc)], []
    return results, True, "passed", [], []


def resolve_artifact_path(artifact_store: ArtifactStore, artifact) -> Path:
    relative_path = artifact_store._safe_relative_path(artifact.relative_path)
    absolute_path = artifact_store.workspace_root / relative_path
    artifact_store._ensure_inside_workspace(absolute_path)
    return absolute_path


def snapshot_file(path: Path) -> bytes | None:
    if not path.exists():
        return None
    return path.read_bytes()


def snapshot_files(paths: list[Path]) -> dict[Path, bytes | None]:
    return {path: snapshot_file(path) for path in paths}


def restore_file(path: Path, snapshot: bytes | None) -> None:
    if snapshot is None:
        if path.exists():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(snapshot)


def restore_files(snapshots: dict[Path, bytes | None]) -> None:
    for path, snapshot in snapshots.items():
        restore_file(path, snapshot)


def write_text_artifacts(text_targets) -> list[StoredArtifact]:
    results: list[StoredArtifact] = []
    for artifact, absolute_path in text_targets:
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        absolute_path.write_text(artifact.content, encoding="utf-8")
        results.append(StoredArtifact(artifact.file_name, artifact.relative_path, absolute_path, "saved"))
    return results


@router.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "pages/index.html",
        {
            "request": request,
            "active_page": "generator",
            "example_columns": EXAMPLE_COLUMNS,
            "columns": [],
            "hive_types": HIVE_TYPES,
            "artifacts": [],
            "errors": [],
            "warnings": [],
            "email_suggestions": [],
            "release_conflict": None,
            "show_release_conflict_warning": False,
            "ui_defaults": UI_DEFAULTS.as_dict(),
            "apply_results": [],
            "apply_completed": False,
            "stages": build_stage_statuses(False, [], []),
            "form": UI_DEFAULTS.as_dict(),
        },
    )


@router.get("/about", response_class=HTMLResponse)
def about(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "pages/about.html",
        {
            "request": request,
            "active_page": "about",
            "about": build_about_page_content(),
        },
    )


@router.post("/session/close", status_code=204)
def close_browser_session() -> Response:
    release_browser_session_resources()
    return Response(status_code=204)


@router.get("/release-conflict")
def release_conflict(request: Request) -> JSONResponse:
    params = request.query_params
    state = assess_release_conflict(
        params.get("workspace_path", ""),
        params.get("version", ""),
        params.get("branch_suffix", ""),
        params.get("target_subdir", UI_DEFAULTS.target_subdir),
        params.get("table_name", ""),
    )
    return JSONResponse(state.to_dict())


@router.get("/directories")
def directories(request: Request) -> JSONResponse:
    try:
        listing = DirectoryScanner().list_directories(request.query_params.get("path", ""))
    except ValueError as exc:
        return JSONResponse({"error": str(exc), "directories": []}, status_code=400)
    return JSONResponse(
        {
            "current_path": listing.current_path,
            "parent_path": listing.parent_path,
            "directories": [entry.__dict__ for entry in listing.directories],
        }
    )


def render_generation_page(request: Request, form_data: GenerationForm, apply_to_project: bool = False) -> HTMLResponse:
    errors: list[str] = []
    warnings: list[str] = []
    attribute_result = AttributeParser.parse(form_data.columns_text)
    columns = attribute_result.columns
    errors.extend(message.message for message in attribute_result.messages if message.severity == "error")
    load_mode_value = LoadMode(form_data.load_mode)
    filters, filter_messages = normalize_filters(
        load_mode_value,
        columns,
        form_data.date_filter_column,
        DateFilterOperator(form_data.date_filter_operator),
        form_data.custom_filters,
    )
    errors.extend(message.message for message in filter_messages if message.severity == "error")
    errors.extend(message.message for message in validate_pxf_subscription(form_data.subscription))
    emails, email_messages, email_suggestions = validate_emails(form_data.mus_po_mail)
    errors.extend(message.message for message in email_messages if message.severity == "error")
    warnings.extend(message.message for message in email_messages if message.severity == "warning")
    if not any(column.name == form_data.distribution_key.strip().lower() for column in columns):
        errors.append("Distribution key должен быть одним из атрибутов таблицы.")
    errors.extend(validate_release_note_fields(form_data))

    artifacts = []
    apply_results: list[StoredArtifact] = []
    apply_completed = False
    apply_status = "not_started"
    branch_name = build_branch_name(form_data.branch_suffix)
    is_normal_mode = WorkspaceMode(form_data.workspace_mode) is WorkspaceMode.NORMAL
    try:
        validate_project_paths(form_data.workspace_path, form_data.target_subdir, strict_project=is_normal_mode)
    except ValueError as exc:
        errors.append(str(exc))
    release_version, version_messages = build_release_version(form_data.version, form_data.branch_suffix)
    errors.extend(message.message for message in version_messages if message.severity == "error")
    release_conflict_state = assess_release_conflict(
        form_data.workspace_path,
        form_data.version,
        form_data.branch_suffix,
        form_data.target_subdir,
        form_data.table_name,
    )
    show_release_conflict_warning = should_show_release_conflict_warning(
        release_conflict_state,
        form_data.overwrite_existing,
    )
    if not errors:
        spec = ProxyMartSpec(
            table_name=form_data.table_name,
            columns=tuple(columns),
            distribution_key=form_data.distribution_key,
            load_mode=load_mode_value,
            subscription=form_data.subscription,
            external_prefix=form_data.external_prefix or "ssdwh_proxy",
            filters=filters,
            release=ReleaseSpec(
                version=release_version,
                developer=form_data.developer,
                dev_label=form_data.dev_label,
                dev_comment=form_data.dev_comment,
                mus_po_mail=", ".join(emails),
                cron_expression=form_data.cron_expression,
            ),
            workspace=WorkspaceSpec(
                mode=WorkspaceMode(form_data.workspace_mode),
                repo_path=form_data.workspace_path,
                target_subdir=form_data.target_subdir,
                branch_suffix=form_data.branch_suffix,
                branch_name=branch_name,
            ),
        )
        release_note = build_release_note_record(spec.release)
        artifacts = ProxyMartGenerator().render(spec)
        artifacts.extend(ProjectArtifactGenerator().render(spec, artifacts, form_data.workspace_path, release_note))
        apply_results, apply_completed, apply_status, apply_errors, apply_warnings = apply_artifacts(
            apply_to_project,
            form_data.workspace_path,
            form_data.target_subdir,
            artifacts,
            release_note,
            form_data.overwrite_existing,
        )
        errors.extend(apply_errors)
        warnings.extend(apply_warnings)

    rendered_form = build_rendered_form(form_data, branch_name, release_version, reset_apply_toggles=apply_to_project)
    return templates.TemplateResponse(
        "pages/index.html",
        {
            "request": request,
            "active_page": "generator",
            "example_columns": form_data.columns_text,
            "columns": columns,
            "hive_types": HIVE_TYPES,
            "artifacts": artifacts,
            "errors": errors,
            "warnings": warnings,
            "email_suggestions": email_suggestions,
            "release_conflict": release_conflict_state,
            "show_release_conflict_warning": show_release_conflict_warning,
            "ui_defaults": UI_DEFAULTS.as_dict(),
            "apply_results": apply_results,
            "apply_completed": apply_completed,
            "stages": build_stage_statuses(bool(artifacts), errors, warnings, apply_status),
            "form": rendered_form,
        },
    )


def build_rendered_form(
    form_data: GenerationForm,
    branch_name: str,
    release_version: str,
    reset_apply_toggles: bool = False,
) -> dict:
    return {
        "table_name": form_data.table_name,
        "workspace_mode": form_data.workspace_mode,
        "workspace_path": form_data.workspace_path,
        "target_subdir": form_data.target_subdir,
        "overwrite_existing": False if reset_apply_toggles else form_data.overwrite_existing,
        "branch_suffix": form_data.branch_suffix,
        "branch_name": branch_name,
        "load_mode": form_data.load_mode,
        "distribution_key": form_data.distribution_key,
        "subscription": form_data.subscription,
        "external_prefix": form_data.external_prefix,
        "date_filter_column": form_data.date_filter_column,
        "date_filter_operator": form_data.date_filter_operator,
        "custom_filters": form_data.custom_filters,
        "version": form_data.version,
        "release_version": release_version,
        "developer": form_data.developer,
        "dev_label": form_data.dev_label,
        "dev_comment": form_data.dev_comment,
        "mus_po_mail": form_data.mus_po_mail,
        "cron_expression": form_data.cron_expression,
        "bump_version_on_apply": False if reset_apply_toggles else form_data.bump_version_on_apply,
    }


@router.post("/preview", response_class=HTMLResponse)
async def preview(request: Request) -> HTMLResponse:
    return render_generation_page(request, GenerationForm.from_form_data(await request.form()))


@router.post("/apply", response_class=HTMLResponse)
async def apply_to_project(request: Request) -> HTMLResponse:
    return render_generation_page(request, GenerationForm.from_form_data(await request.form()), apply_to_project=True)

