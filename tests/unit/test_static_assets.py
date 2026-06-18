from pathlib import Path


def test_app_js_exports_observer_functions() -> None:
    content = Path("src/proxy_mart/web/static/js/app.js").read_text()

    assert "globalThis.ProxyMartUi" in content
    assert "SQL_FILTER_KEYWORDS" in content
    assert "SQL_SYMBOLIC_OPERATORS" in content
    assert "SQL_WORD_OPERATOR_PATTERNS" in content
    assert "FieldSubscriptions" in content
    assert "ValidationService" in content
    assert "parseAttributesText" in content
    assert "normalizeAttributeLineForParsing" in content
    assert "replace(/,+$/," in content
    assert "renderSelectOptions" in content
    assert "normalizeBranchSuffix" in content
    assert "buildReleaseVersion" in content
    assert "bumpVersionMask" in content
    assert "observeReleaseVersion" in content
    assert "observeVersionActionToggles" in content
    assert "updateActionWarnings" in content
    assert "describeCronExpression" in content
    assert "observeCronExpression" in content
    assert "collectReleaseNotesState" in content
    assert "validateReleaseNotesState" in content
    assert "observeReleaseNotesValidation" in content
    assert "RELEASE_NOTES_CACHE_PREFIX" in content
    assert "cacheReleaseNoteField" in content
    assert "restoreReleaseNoteField" in content
    assert "releaseVersionChanged" in content
    assert "renderAttributesHighlight" in content
    assert "renderFilterExpressionHighlight" in content
    assert "renderSqlArtifactHighlight" in content
    assert "renderYamlArtifactHighlight" in content
    assert "renderJsonArtifactHighlight" in content
    assert "renderXmlArtifactHighlight" in content
    assert "renderMarkdownArtifactHighlight" in content
    assert "YAML_KEYWORDS" in content
    assert "findYamlCommentIndex" in content
    assert "highlightYamlScalar" in content
    assert "yaml-key" in content
    assert "sql-keyword" not in content[content.index("function highlightYamlArtifactLine"):content.index("function renderYamlArtifactHighlight")]
    assert "JSON_KEYWORDS" in content
    assert "SQL_ARTIFACT_KEYWORDS" in content
    assert "highlightFilterExpressionLine" in content
    assert "validateCustomFilterExpression" in content
    assert "hasSupportedSqlOperator" in content
    assert "enhanceSqlLikeEditor" in content
    assert "renderStatusBadge" in content
    assert "notifyBrowserSessionClose" in content
    assert "observeDirectoryPicker" in content
    assert "relativePathFromWorkspace" in content
    assert "validateTargetPath" in content
    assert "pathBaseName" in content
    assert "greenplum_releases" in content
    assert "observeTargetPathValidation" in content
    assert "/directories" in content
    assert "navigator.sendBeacon" in content
    assert "/session/close" in content
    assert "insertTypeAtCursor" in content
    assert "validatePxfSubscription" in content
    assert "createCustomFilterRow" in content
    assert "validateFilterState" in content
    assert "Custom filter должен быть одним SQL predicate" in content
    assert "неверно написанный SQL-оператор" in content
    assert "similar" in content
    assert "!~~*" in content
    assert "@@" in content
    assert "Фильтры будут добавлены" in content


def test_template_contains_attribute_hint_hooks() -> None:
    content = Path("src/proxy_mart/web/templates/pages/index.html").read_text()

    assert "data-attributes-hints" in content
    assert "data-attributes-highlight" in content
    assert "data-sql-like-editor" in content
    assert 'data-sql-like-editor="filter-expression"' in content
    assert "data-type-chip" in content
    assert "data-pxf-subscription" in content
    assert "data-add-custom-filter" in content
    assert "data-filter-status" in content
    assert "data-branch-suffix" in content
    assert "data-branch-name" in content
    assert "data-version-mask" in content
    assert "data-release-version" in content
    assert "data-bump-version-toggle" in content
    assert "data-overwrite-toggle" in content
    assert "data-version-action-hint" in content
    assert "data-warning-item" in content
    assert "data-cron-expression" in content
    assert "data-cron-hint" in content
    assert 'name="dev_label"' in content
    assert 'name="dev_comment"' in content
    assert 'data-release-note-field="dev_label"' in content
    assert 'data-release-note-field="dev_comment"' in content
    assert "data-release-notes-status" in content
    assert "name=\"target_subdir\"" in content
    assert "ui_defaults.target_subdir" in content
    assert "data-open-path-picker=\"workspace\"" in content
    assert "data-open-path-picker=\"target\"" in content
    assert "data-target-path-status" in content
    assert "mode-switch" in content
    assert "mac-toggle" in content
    assert "toggle-track" in content
    assert 'name="bump_version_on_apply"' in content
    assert 'name="overwrite_existing"' in content
    assert 'type="radio" name="workspace_mode"' in content
    assert "field-with-aside" in content
    assert "context-note" in content
    assert "data-directory-tree" in content
    assert "data-path-picker-current" in content
    assert "formaction=\"/apply\"" in content
    assert "data-modal-target=\"artifact-" in content
    assert "artifact-tile" in content
    assert 'data-sql-like-editor="artifact-sql"' in content
    assert 'data-sql-like-editor="artifact-yaml"' in content
    assert "preview-yaml" in content
    assert 'data-sql-like-editor="artifact-json"' in content
    assert 'data-sql-like-editor="artifact-xml"' in content
    assert 'data-sql-like-editor="artifact-markdown"' in content
    assert 'data-sql-like-editor="artifact-db"' in content
    assert "D-00.000.00-00-proxy-mart" not in content
    assert "Итоговая версия" in content
    assert "Python-only local web app" not in content
    assert "PMStudio" in content
    assert "MVP Preview" not in content
    assert "FastAPI + Jinja2" not in content


def test_yaml_preview_has_dedicated_ide_styles() -> None:
    content = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert ".preview-yaml .sql-highlight" in content
    assert "counter-reset: yaml-line" in content
    assert ".yaml-line::before" in content
    assert ".yaml-key" in content
    assert ".yaml-comment" in content


def test_project_preview_editors_have_dedicated_styles() -> None:
    content = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert ".preview-xml .sql-highlight" in content
    assert ".preview-markdown .sql-highlight" in content
    assert ".preview-db .sql-highlight" in content
    assert ".xml-tag" in content
    assert ".md-heading" in content


def test_artifact_tile_text_is_clamped_inside_preview_grid() -> None:
    template = Path("src/proxy_mart/web/templates/pages/index.html").read_text()
    content = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert 'class="artifact-name"' in template
    assert 'class="artifact-path"' in template
    assert "title=\"{{ artifact.file_name }}\"" in template
    assert ".artifact-tile .artifact-name" in content
    assert ".artifact-tile .artifact-path" in content
    assert "-webkit-line-clamp: 2" in content
    assert "text-overflow: ellipsis" in content


def test_sidebar_navigation_hooks_are_present() -> None:
    base = Path("src/proxy_mart/web/templates/base.html").read_text()
    index = Path("src/proxy_mart/web/templates/pages/index.html").read_text()
    app_js = Path("src/proxy_mart/web/static/js/app.js").read_text()
    layout = Path("src/proxy_mart/web/static/css/layout.css").read_text()
    components = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert 'href="/about"' in base
    assert 'data-sidebar-nav' in base
    assert 'data-nav-section="attributes"' in base
    assert 'id="attributes"' in index
    assert "observeSidebarNavigation" in app_js
    assert "navigateToNavSection" in app_js
    assert "scroll-margin-top" in layout
    assert ".nav-list a.is-active" in components


def test_status_pill_is_separate_from_step_badge_styles() -> None:
    content = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert ".step {" in content
    assert ".step,\n.status-pill" not in content
    assert ".artifact-tile .status-pill" in content
    assert "justify-self: start" in content

    content = Path("src/proxy_mart/web/static/css/components.css").read_text()

    assert ".mac-toggle" in content
    assert ".toggle-track" in content
    assert ".toggle-thumb" in content
    assert ".mac-toggle input:checked + .toggle-track" in content


def test_release_conflict_warning_hooks_are_present() -> None:
    pages = Path("src/proxy_mart/web/routes/pages.py").read_text()
    template = Path("src/proxy_mart/web/templates/pages/index.html").read_text()
    app_js = Path("src/proxy_mart/web/static/js/app.js").read_text()

    assert "assess_release_conflict" in pages
    assert "should_show_release_conflict_warning" in pages
    assert "/release-conflict" in pages
    assert "data-release-conflict-warning" in template
    assert "data-warning-banner" in template
    assert "PMStudio" in template
    assert "Proxy-витрина в релиз." in template
    assert "proxy-mart-ui" not in template
    assert "data-table-name" in template
    assert "ui_defaults.branch_suffix" in template
    assert "ui_defaults.subscription" in template
    assert "tableNameFromSubscription" in app_js
    assert "observeSubscriptionTableName" in app_js
    assert "fetchReleaseConflictState" in app_js
    assert "updateActionWarnings" in app_js


def test_unavailable_release_actions_are_not_advertised() -> None:
    content = Path("src/proxy_mart/web/routes/pages.py").read_text()

    assert "стереть и пересоздать / отменить" not in content
    assert "Варианты: перезаписать" not in content
    assert "Включите overwrite" in content
