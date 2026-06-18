from pathlib import Path

from proxy_mart.application.about_content import build_about_page_content, resolve_app_version
from proxy_mart.main import app


def test_about_endpoint_is_registered() -> None:
    routes = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in app.routes
        if hasattr(route, "methods")
    }

    assert ("/about", ("GET",)) in routes


def test_about_page_content_has_version_and_diagrams() -> None:
    content = build_about_page_content()

    assert content.product_name == "PMStudio"
    assert content.maintainer == "Dmitry Solonnikov"
    assert content.app_version == resolve_app_version()
    assert len(content.diagrams) == 3
    assert {diagram.key for diagram in content.diagrams} == {"logic", "data-flow", "architecture"}


def test_about_template_renders_mermaid_and_sections() -> None:
    about = Path("src/proxy_mart/web/templates/pages/about.html").read_text()
    base = Path("src/proxy_mart/web/templates/base.html").read_text()
    about_js = Path("src/proxy_mart/web/static/js/about.js").read_text()

    assert 'href="/about"' in base
    assert "active_page == 'about'" in base
    assert "{% for paragraph in about.description_paragraphs %}" in about
    assert "{% for item in about.limitations %}" in about
    assert "{% for row in about.troubleshooting %}" in about
    assert "О продукте" in about
    assert "Эталонная бизнес-логика" not in about
    assert "about.references" not in about
    assert 'class="mermaid"' in about
    assert "{{ diagram.source }}" in about
    assert "mermaid.min.js" in about
    assert "about.js" in about
    assert "globalThis.mermaid.initialize" in about_js
