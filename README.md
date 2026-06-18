# PMStudio

**PMStudio** (Proxy Mart Studio) — локальная web-studio для генерации и controlled release proxy-витрин Greenplum в репозиторий `greenplum_releases`.

Слоган: *Proxy-витрина в релиз.*

---

## Описание приложения

PMStudio объединяет в одном wizard-интерфейсе:

- описание proxy-витрины (атрибуты, фильтры, PXF subscription, режим загрузки);
- release-конфигурацию (версия, developer, cron, release notes);
- preview SQL/YAML/JSON/XML/Markdown артеfactов с подсветкой синтаксиса;
- атомарный **Apply to project** в локальный Git clone с rollback при ошибке.

Приложение server-rendered: **FastAPI + Jinja2 + vanilla JS + CSS**. Без Docker, без Node.js и без frontend-сборщиков.

---

## Назначение и цели

| Цель | Как достигается |
|------|-----------------|
| Стандартизировать выпуск proxy-витрин | Единые naming/type/changeset policies и шаблоны генерации |
| Сократить ручной труд | Замена copy-paste и `setup.py` на guided UI |
| Снизить риск ошибки релиза | Preview, validation, conflict scan версии/файлов, rollback Apply |
| Работать в закрытом контуре | Только pip-зависимости, без системных Linux-пакетов |

Целевая аудитория: DE / release-инженеры, работающие с дистрибутивом `greenplum_releases`.

---

## Установка

**Требования:** Python 3.9+, доступ к pip, браузер.

```bash
cd proxy_mart_ui
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Проверка окружения и unit-тестов:

```bash
python scripts/check.py
```

---

## Инструкция пользователя (эксплуатация)

### 1. Запуск

```bash
python scripts/dev.py
```

Скрипт поднимает Uvicorn на `http://127.0.0.1:8000` (если порт занят — выбирает следующий свободный). Альтернатива:

```bash
PYTHONPATH=src python -m proxy_mart
```

### 2. Навигация

Боковое меню ведёт к разделам UI (hash-routing):

| Раздел | Назначение |
|--------|------------|
| **Workspace** | Git clone path, target folder, режим testing/normal |
| **Proxy Mart** | Имя таблицы, subscription, атрибуты, фильтры |
| **Attributes** | SQL-like редактор атрибутов Hive → GP |
| **Release** | Version, developer, dev_label/dev_comment, cron, toggles |
| **Preview** | Плитки артеfactов, модальный просмотр, Apply result |

### 3. Типовой сценарий

1. Укажите **Git clone path** на корень `greenplum_releases` (normal mode).
2. Заполните параметры витрины и release config (defaults уже подставлены).
3. Нажмите **Собрать preview** — сервер сгенерирует артеfactы без записи на диск.
4. Проверьте preview; при конфликте версии/файлов следуйте подсказкам (overwrite / bump version).
5. Нажмите **Apply to project** — атомарная запись SQL/YAML/JSON + `master_changelog.xml`, `README.md`, `release_notes_db/develops.db`.

### 4. Режимы Workspace

- **testing** — любой локальный каталог для экспериментов.
- **normal** — строгая валидация: clone root должен называться `greenplum_releases`.

### 5. HTTP API (вспомогательные)

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/` | Главная страница wizard |
| POST | `/preview` | Генерация preview |
| POST | `/apply` | Apply в проект |
| GET | `/directories` | Lazy browser каталогов |
| GET | `/release-conflict` | Scan версии/файлов для warnings |
| POST | `/session/close` | Hook закрытия браузерной сессии |

---

## Устройство приложения

```
┌─────────────┐     HTTP      ┌──────────────────┐
│   Browser   │ ◄───────────► │  Web (FastAPI)   │
│  Jinja2 UI  │               │  routes/pages    │
└─────────────┘               └────────┬─────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    ▼                  ▼                  ▼
             Application         Domain          Infrastructure
          generator, validators  entities,       SQLite release
          artifact_store,        policies        repository, FS
          project_artifacts
```

Слои следуют clean architecture: domain не зависит от web; application orchestrates; infrastructure — persistence и IO.

---

## Структура проекта

```
proxy_mart_ui/
├── src/proxy_mart/
│   ├── domain/           # entities, policies (naming, types, changeset order)
│   ├── application/      # generator, validators, artifact_store, ui_defaults
│   ├── infrastructure/   # release_repository (develops.db)
│   ├── web/              # FastAPI routes, templates, static (css/js)
│   ├── config.py
│   └── main.py
├── tests/unit/           # pytest
├── scripts/
│   ├── dev.py            # локальный запуск с auto-port
│   └── check.py          # compileall + pytest
├── example/              # эталонные SQL/YAML и setup.py
├── docs/adr/             # architecture decision records
├── requirements.txt
└── pyproject.toml
```

Ключевые модули:

| Модуль | Ответственность |
|--------|-----------------|
| `generator.py` | SQL, CTL, devops/devsecops |
| `project_artifacts.py` | master_changelog, README, develops.db preview |
| `artifact_store.py` | запись файлов, path validation |
| `release_conflict.py` | scan версии + файлов витрины |
| `pages.py` | HTTP, form parsing, atomic Apply + rollback |

---

## Логика работы

Wizard: **форма → validation → generation → preview → (optional) Apply**.

```plantuml
@startuml pmstudio-logic
title PMStudio — логика пользовательского сценария

actor User
participant "Web UI" as UI
participant "pages.py" as Web
participant "Validators" as V
participant "Generator" as G
participant "ArtifactStore" as FS
database "develops.db" as DB

User -> UI : заполнить форму
User -> UI : Preview / Apply

UI -> Web : POST /preview или /apply
Web -> V : parse attributes, filters,\nversion, paths, emails
alt validation errors
  V --> Web : errors
  Web --> UI : banner errors
else validation ok
  Web -> G : ProxyMartSpec
  G --> Web : core artifacts
  Web -> Web : ProjectArtifactGenerator
  alt Preview only
    Web --> UI : tiles + warnings
  else Apply
    Web -> Web : conflict pre-check
    Web -> FS : snapshot + write files
    Web -> DB : insert release_notes
    alt failure
      Web -> FS : rollback files
      Web -> DB : rollback db
    end
    Web --> UI : apply result
  end
end
@enduml
```

---

## Data flow

Поток данных от полей UI до артеfactов на диске:

```plantuml
@startuml pmstudio-dataflow
title PMStudio — data flow

rectangle "UI Form" as FORM {
  (Workspace)
  (Proxy Mart + Attributes)
  (Release Config)
}

rectangle "Application" as APP {
  (GenerationForm)
  (ProxyMartGenerator)
  (ProjectArtifactGenerator)
  (ReleaseConflict)
}

rectangle "Output" as OUT {
  folder "greenplum/scripts/.../\<mart\>/*.sql" as SQL
  folder "ctl/*.yaml" as CTL
  file "devops.json" as DEVOPS
  file "devsecops.yaml" as SEC
  file "master_changelog.xml" as MC
  file "README.md" as RM
  database "release_notes_db/develops.db" as DB
}

FORM --> APP : POST multipart
APP --> SQL : table, view, function,\ninserts
APP --> CTL : ctl_stg_*.yaml
APP --> DEVOPS : devops.json
APP --> SEC : devsecops.yaml
APP --> MC : sqlFile paths
APP --> RM : append release row
APP --> DB : dist_version,\ndev_label, dev_comment
@enduml
```

Маршрутизация путей:

- SQL-объекты витрины → `{target_subdir}/{normalized_table_name}/`
- CTL → `ctl/`
- `devops.json`, `devsecops.yaml`, `master_changelog.xml`, `README.md`, `develops.db` → корень clone

---

## Архитектура

```plantuml
@startuml pmstudio-architecture
title PMStudio — слои приложения

package "Web" {
  [FastAPI app] as API
  [Jinja2 templates] as TPL
  [Static JS/CSS] as JS
}

package "Application" {
  [pages / routes] as Routes
  [ProxyMartGenerator] as Gen
  [Validators] as Val
  [ArtifactStore] as Store
  [ProjectArtifactGenerator] as Proj
  [ReleaseConflict] as RC
  [UiDefaults] as Def
}

package "Domain" {
  [Entities] as Ent
  [Policies] as Pol
}

package "Infrastructure" {
  [ReleaseRepository] as Repo
  [DirectoryScanner] as Dir
  folder "Local FS" as FS
}

API --> Routes
TPL --> JS : enhance editors,\nvalidation observers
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
Dir --> FS

note right of Pol
  Naming, Hive→GP types,
  reserved SQL names,
  changeset_order
end note
@enduml
```

---

## Ограничения

- **Без Docker** — только локальный Python-процесс.
- **Без Node.js** — нет npm/pnpm, React, Vite; UI = Jinja2 + vanilla JS.
- **Без системных пакетов** — только wheels из pip (корпоративная политика).
- **Локальный Git clone** — PMStudio не выполняет `git commit/push`; пишет файлы в указанный path.
- **SQLite develops.db** — локальная запись release notes в clone; не заменяет корпоративный Nexus/CI.
- **Greenplum / PostgreSQL 9.4 dialect** — генерация ориентирована на GP-стек проекта.
- **Один wizard-page** — SPA-роутинг не используется; навигация по hash-секциям.

---

## Troubleshooting

| Симптом | Вероятная причина | Действие |
|---------|------------------|----------|
| `Port 8000 is busy` | занят другим процессом | `dev.py` сам выберет следующий порт; смотрите stdout |
| `Git clone path не найден` | неверный path | проверьте путь; в normal mode нужен `greenplum_releases` |
| Apply skipped, файлы не перезаписаны | конфликт без overwrite | включите **Перезаписывать существующие файлы** или измените версию |
| Версия уже в develops.db | duplicate dist_version | bump version или overwrite |
| Preview OK, Apply failed + rollback | ошибка DB или IO | проверьте права на clone; смотрите apply result / errors banner |
| Sidebar не скроллит | устаревший кэш JS | hard refresh (Ctrl+F5) |
| `email-validator` ImportError | venv не активирован | `pip install -r requirements.txt` |
| pytest падает вне venv | системный Python | используйте `.venv/bin/python -m pytest` |

Логи Uvicorn печатаются в терминал, где запущен `scripts/dev.py`.

---

## Проверки качества

```bash
python scripts/check.py          # compileall + pytest
.venv/bin/python -m pytest tests/unit -q
```

---

## Авторство

| | |
|---|---|
| **Продукт** | PMStudio (Proxy Mart Studio) |
| **Назначение** | генерация и release proxy-витрин Greenplum |
| **Стек** | Python, FastAPI, Jinja2, SQLite-ready persistence |
| **Контекст** | SSDWH / `greenplum_releases` workflow |
| **Maintainer** | Solonnikov-DV (default Developer в UI) |

Эталонная бизнес-логика и примеры артеfactов: `example/project_build_script/setup.py`, `example/config_ex/`, `example/*_ex/`.

---

## Связанные документы

- `docs/adr/0001-python-only-runtime.md` — решение о Python-only runtime
- `TODO.md` — backlog и требования (внутренний документ)
|D-00.000.00-00_proxy_mart|Расчет источников|any_text|Solonnikov-DV|2026-06-18 11:31:51|
