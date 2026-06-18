import importlib.util
import socket
from pathlib import Path

from starlette.datastructures import FormData

from proxy_mart.main import app
from proxy_mart.web.routes.pages import GenerationForm, build_rendered_form, validate_release_note_fields


def load_dev_module():
    module_path = Path("scripts/dev.py")
    spec = importlib.util.spec_from_file_location("proxy_mart_dev_script", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_choose_port_skips_busy_preferred_port() -> None:
    dev = load_dev_module()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        busy_port = sock.getsockname()[1]

        selected_port = dev.choose_port("127.0.0.1", busy_port, scan_limit=3)

    assert selected_port != busy_port
    assert busy_port < selected_port < busy_port + 3


def test_session_close_endpoint_is_registered() -> None:
    routes = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in app.routes
        if hasattr(route, "methods")
    }

    assert ("/session/close", ("POST",)) in routes


def test_app_title_is_pmstudio() -> None:
    assert app.title == "PMStudio"


def test_apply_endpoint_is_registered() -> None:
    routes = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in app.routes
        if hasattr(route, "methods")
    }

    assert ("/apply", ("POST",)) in routes


def test_directories_endpoint_is_registered() -> None:
    routes = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in app.routes
        if hasattr(route, "methods")
    }

    assert ("/directories", ("GET",)) in routes


def test_generation_form_reads_filled_release_note_fields() -> None:
    form = GenerationForm.from_form_data(
        FormData(
            [
                ("dev_label", "  [прокси] Название изменения  "),
                ("dev_comment", "  [прокси] Комментарий к релизу  "),
            ]
        )
    )

    assert form.dev_label == "[прокси] Название изменения"
    assert form.dev_comment == "[прокси] Комментарий к релизу"
    assert validate_release_note_fields(form) == []


def test_release_note_validation_reports_empty_fields_only() -> None:
    form = GenerationForm.from_form_data(
        FormData(
            [
                ("dev_label", ""),
                ("dev_comment", ""),
            ]
        )
    )

    assert validate_release_note_fields(form) == [
        "dev_label обязателен для release_notes_db/develops.db.",
        "dev_comment обязателен для release_notes_db/develops.db и README.md.",
    ]


def test_generation_form_uses_ui_defaults() -> None:
    form = GenerationForm.from_form_data(FormData([]))

    assert form.branch_suffix == "proxy_mart_"
    assert form.subscription == "prx_subname_schema.table_name"
    assert form.version == "D-00.000.00-00"
    assert form.developer == "Solonnikov-DV"
    assert form.dev_label == "any_text"
    assert form.dev_comment == "any_text"
    assert form.cron_expression == "0 1 * * 1-5"
    assert form.external_prefix == "ssdwh_proxy"


def test_generation_form_reads_version_action_switches() -> None:
    form = GenerationForm.from_form_data(
        FormData(
            [
                ("bump_version_on_apply", "true"),
                ("overwrite_existing", "true"),
            ]
        )
    )

    assert form.bump_version_on_apply is True
    assert form.overwrite_existing is True


def test_rendered_form_resets_apply_toggles_after_apply_response() -> None:
    form = GenerationForm.from_form_data(
        FormData(
            [
                ("bump_version_on_apply", "true"),
                ("overwrite_existing", "true"),
            ]
        )
    )

    preview_form = build_rendered_form(form, "branch", "release", reset_apply_toggles=False)
    apply_form = build_rendered_form(form, "branch", "release", reset_apply_toggles=True)

    assert preview_form["bump_version_on_apply"] is True
    assert preview_form["overwrite_existing"] is True
    assert apply_form["bump_version_on_apply"] is False
    assert apply_form["overwrite_existing"] is False
