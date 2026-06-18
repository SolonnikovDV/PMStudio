from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version


@dataclass(frozen=True)
class AboutGoal:
    title: str
    detail: str


@dataclass(frozen=True)
class AboutTroubleshootingRow:
    symptom: str
    cause: str
    action: str


@dataclass(frozen=True)
class AboutDiagram:
    key: str
    title: str
    caption: str
    source: str


@dataclass(frozen=True)
class AboutPageContent:
    product_name: str
    tagline: str
    package_name: str
    app_version: str
    stack: str
    maintainer: str
    context: str
    description_paragraphs: tuple[str, ...]
    goals: tuple[AboutGoal, ...]
    limitations: tuple[str, ...]
    troubleshooting: tuple[AboutTroubleshootingRow, ...]
    diagrams: tuple[AboutDiagram, ...]


def resolve_app_version(package_name: str = "proxy-mart-ui", fallback: str = "0.1.0") -> str:
    try:
        return version(package_name)
    except PackageNotFoundError:
        return fallback


DIAGRAM_LOGIC = """sequenceDiagram
    actor User
    participant UI as Web UI
    participant Web as pages.py
    participant V as Validators
    participant G as Generator
    participant FS as ArtifactStore
    participant DB as develops.db

    User->>UI: заполнить форму
    User->>UI: Preview / Apply
    UI->>Web: POST /preview или /apply
    Web->>V: parse attributes, filters, version, paths, emails
    alt validation errors
        V-->>Web: errors
        Web-->>UI: banner errors
    else validation ok
        Web->>G: ProxyMartSpec
        G-->>Web: core artifacts
        Web->>Web: ProjectArtifactGenerator
        alt Preview only
            Web-->>UI: tiles + warnings
        else Apply
            Web->>Web: conflict pre-check
            Web->>FS: snapshot + write files
            Web->>DB: insert release_notes
            alt failure
                Web->>FS: rollback files
                Web->>DB: rollback db
            end
            Web-->>UI: apply result
        end
    end"""

DIAGRAM_DATA_FLOW = """flowchart LR
    subgraph FORM["UI Form"]
        W[Workspace]
        PM[Proxy Mart + Attributes]
        RC[Release Config]
    end
    subgraph APP["Application"]
        GF[GenerationForm]
        PMG[ProxyMartGenerator]
        PAG[ProjectArtifactGenerator]
        RCS[ReleaseConflict]
    end
    subgraph OUT["Output"]
        SQL["SQL scripts"]
        CTL["ctl/*.yaml"]
        DEVOPS["devops.json"]
        SEC["devsecops.yaml"]
        MC["master_changelog.xml"]
        RM["README.md"]
        DB["develops.db"]
    end
    FORM -->|POST multipart| APP
    PMG --> SQL
    PMG --> CTL
    PMG --> DEVOPS
    PMG --> SEC
    PAG --> MC
    PAG --> RM
    PAG --> DB"""

DIAGRAM_ARCHITECTURE = """flowchart TB
    subgraph Web
        API[FastAPI app]
        TPL[Jinja2 templates]
        JS[Static JS/CSS]
    end
    subgraph Application
        Routes[pages / routes]
        Gen[ProxyMartGenerator]
        Val[Validators]
        Store[ArtifactStore]
        Proj[ProjectArtifactGenerator]
        RC[ReleaseConflict]
        Def[UiDefaults]
    end
    subgraph Domain
        Ent[Entities]
        Pol[Policies]
    end
    subgraph Infrastructure
        Repo[ReleaseRepository]
        Dir[DirectoryScanner]
        FS[Local FS]
    end
    API --> Routes
    TPL --> JS
    Routes --> Val
    Routes --> Gen
    Routes --> Proj
    Routes --> Store
    Routes --> RC
    Routes --> Def
    Gen --> Ent
    Gen --> Pol
    Val --> Pol
    Store --> FS
    Proj --> Repo
    Repo --> FS
    Dir --> FS"""


def build_about_page_content(
    *,
    product_name: str = "PMStudio",
    tagline: str = "Proxy-витрина в релиз.",
    package_name: str = "proxy-mart-ui",
) -> AboutPageContent:
    return AboutPageContent(
        product_name=product_name,
        tagline=tagline,
        package_name=package_name,
        app_version=resolve_app_version(package_name),
        stack="Python, FastAPI, Jinja2, SQLite-ready persistence",
        maintainer="Dmitry Solonnikov",
        context="SSDWH / greenplum_releases workflow",
        description_paragraphs=(
            "PMStudio объединяет в одном wizard-интерфейсе описание proxy-витрины, release-конфигурацию, "
            "preview SQL/YAML/JSON/XML/Markdown артеfactов и атомарный Apply to project в локальный Git clone с rollback при ошибке.",
            "Приложение server-rendered: FastAPI + Jinja2 + vanilla JS + CSS. Без Docker, без Node.js и без frontend-сборщиков.",
        ),
        goals=(
            AboutGoal("Стандартизировать выпуск proxy-витрин", "Единые naming/type/changeset policies и шаблоны генерации"),
            AboutGoal("Сократить ручной труд", "Замена copy-paste и setup.py на guided UI"),
            AboutGoal("Снизить риск ошибки релиза", "Preview, validation, conflict scan версии/файлов, rollback Apply"),
            AboutGoal("Работать в закрытом контуре", "Только pip-зависимости, без системных Linux-пакетов"),
        ),
        limitations=(
            "Без Docker — только локальный Python-процесс.",
            "Без Node.js — нет npm/pnpm, React, Vite; UI = Jinja2 + vanilla JS.",
            "Без системных пакетов — только wheels из pip (корпоративная политика).",
            "Локальный Git clone — PMStudio не выполняет git commit/push; пишет файлы в указанный path.",
            "SQLite develops.db — локальная запись release notes в clone; не заменяет корпоративный Nexus/CI.",
            "Greenplum / PostgreSQL 9.4 dialect — генерация ориентирована на GP-стек проекта.",
            "Один wizard-page — SPA-роутинг не используется; навигация по hash-секциям.",
        ),
        troubleshooting=(
            AboutTroubleshootingRow(
                "Port 8000 is busy",
                "занят другим процессом",
                "dev.py сам выберет следующий порт; смотрите stdout",
            ),
            AboutTroubleshootingRow(
                "Git clone path не найден",
                "неверный path",
                "проверьте путь; в normal mode нужен greenplum_releases",
            ),
            AboutTroubleshootingRow(
                "Apply skipped, файлы не перезаписаны",
                "конфликт без overwrite",
                "включите «Перезаписывать существующие файлы» или измените версию",
            ),
            AboutTroubleshootingRow(
                "Версия уже в develops.db",
                "duplicate dist_version",
                "bump version или overwrite",
            ),
            AboutTroubleshootingRow(
                "Preview OK, Apply failed + rollback",
                "ошибка DB или IO",
                "проверьте права на clone; смотрите apply result / errors banner",
            ),
            AboutTroubleshootingRow(
                "Sidebar не скроллит",
                "устаревший кэш JS",
                "hard refresh (Ctrl+F5)",
            ),
            AboutTroubleshootingRow(
                "email-validator ImportError",
                "venv не активирован",
                "pip install -r requirements.txt",
            ),
            AboutTroubleshootingRow(
                "pytest падает вне venv",
                "системный Python",
                "используйте .venv/bin/python -m pytest",
            ),
        ),
        diagrams=(
            AboutDiagram(
                key="logic",
                title="Логика работы",
                caption="Wizard: форма → validation → generation → preview → (optional) Apply.",
                source=DIAGRAM_LOGIC,
            ),
            AboutDiagram(
                key="data-flow",
                title="Data flow",
                caption=(
                    "Поток данных от полей UI до артеfactов на диске. SQL-объекты витрины → "
                    "{target_subdir}/{normalized_table_name}/; CTL → ctl/; devops, changelog, README, develops.db → корень clone."
                ),
                source=DIAGRAM_DATA_FLOW,
            ),
            AboutDiagram(
                key="architecture",
                title="Архитектура",
                caption="Clean architecture: domain не зависит от web; application orchestrates; infrastructure — persistence и IO.",
                source=DIAGRAM_ARCHITECTURE,
            ),
        ),
    )
