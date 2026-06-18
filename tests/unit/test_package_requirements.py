from pathlib import Path


def test_package_requirements_include_runtime_imports() -> None:
    runtime = Path("src/proxy_mart/requirements.txt").read_text()
    dev = Path("src/proxy_mart/requirements-dev.txt").read_text()
    root = Path("requirements.txt").read_text()

    for package in (
        "fastapi",
        "starlette",
        "uvicorn",
        "jinja2",
        "pydantic",
        "python-multipart",
        "email-validator",
    ):
        assert package in runtime

    assert "import fastapi" in runtime or "fastapi" in runtime
    assert "starlette.datastructures" in runtime
    assert "pytest" in dev
    assert "-r src/proxy_mart/requirements.txt" in root
