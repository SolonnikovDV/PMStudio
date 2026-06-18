const HIVE_TYPES = new Set([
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
  "varchar"
]);

const SQL_FILTER_KEYWORDS = [
  "all",
  "and",
  "any",
  "between",
  "distinct",
  "escape",
  "false",
  "from",
  "ilike",
  "in",
  "is",
  "like",
  "not",
  "null",
  "or",
  "similar",
  "some",
  "to",
  "true",
  "unknown"
];
const SQL_ARTIFACT_KEYWORDS = SQL_FILTER_KEYWORDS.concat([
  "as",
  "begin",
  "boolean",
  "case",
  "constant",
  "create",
  "declare",
  "delete",
  "diagnostics",
  "distributed",
  "drop",
  "else",
  "end",
  "exception",
  "execute",
  "format",
  "from",
  "function",
  "if",
  "insert",
  "into",
  "language",
  "notice",
  "or",
  "perform",
  "raise",
  "replace",
  "return",
  "returns",
  "select",
  "table",
  "then",
  "truncate",
  "using",
  "values",
  "when",
  "where"
]);
const YAML_KEYWORDS = ["true", "false", "null"];
const JSON_KEYWORDS = ["true", "false", "null"];

const SQL_SYMBOLIC_OPERATORS = [
  "!~~*",
  "!~~",
  "~~*",
  "~~",
  "!~*",
  "!~",
  "~*",
  "~",
  "@@",
  "::",
  ">=",
  "<=",
  "<>",
  "!=",
  "=",
  ">",
  "<",
  "(",
  ")"
];

const SQL_WORD_OPERATOR_PATTERNS = [
  /\bis\s+not\s+distinct\s+from\b/i,
  /\bis\s+distinct\s+from\b/i,
  /\bnot\s+similar\s+to\b/i,
  /\bsimilar\s+to\b/i,
  /\bnot\s+ilike\b/i,
  /\bnot\s+like\b/i,
  /\bnot\s+between\b/i,
  /\bbetween\s+symmetric\b/i,
  /\bbetween\b/i,
  /\bilike\b/i,
  /\blike\b/i,
  /\bnot\s+in\b/i,
  /\bin\b/i,
  /\bis\s+not\s+null\b/i,
  /\bis\s+null\b/i,
  /\bis\s+not\s+true\b/i,
  /\bis\s+true\b/i,
  /\bis\s+not\s+false\b/i,
  /\bis\s+false\b/i,
  /\bis\s+not\s+unknown\b/i,
  /\bis\s+unknown\b/i,
  /\bany\b/i,
  /\bsome\b/i,
  /\ball\b/i
];
const SQL_INVALID_OPERATOR_PATTERN = /===|!==|==|=>|=<|\b(lik|ilke|illike|similiar|simlar|bettween|betwen|distict|nul|unkown)\b/i;
const PARENT_BRANCH = "CI08418162_source_stg";
const CRON_FIELD_NAMES = ["минута", "час", "день месяца", "месяц", "день недели"];
const RELEASE_NOTES_CACHE_PREFIX = "proxyMart.releaseNotes.";

const FieldSubscriptions = {
  listeners: {},
  subscribe: function (topic, handler) {
    if (!this.listeners[topic]) {
      this.listeners[topic] = [];
    }
    this.listeners[topic].push(handler);
  },
  notify: function (topic, payload) {
    (this.listeners[topic] || []).forEach(function (handler) {
      handler(payload);
    });
    document.dispatchEvent(new CustomEvent("proxyMart:" + topic, { detail: payload }));
  },
  watch: function (element, topic, getPayload) {
    function update() {
      FieldSubscriptions.notify(topic, getPayload ? getPayload(element) : element.value);
    }
    element.addEventListener("input", update);
    element.addEventListener("change", update);
    update();
  }
};

const ValidationService = {
  result: function (ok, message, code) {
    return {
      ok: ok,
      severity: ok ? "valid" : "error",
      label: ok ? "pass" : "fail",
      message: message,
      code: code || ""
    };
  },
  pass: function (message, code) {
    return this.result(true, message, code);
  },
  fail: function (message, code) {
    return this.result(false, message, code);
  },
  renderBadge: function (result) {
    return '<span class="status-badge ' + result.label + '">' + (result.ok ? "✓ pass" : "✕ fail") + "</span>";
  },
  render: function (container, result) {
    if (!container) {
      return;
    }
    container.className = "inline-lint " + result.severity;
    container.innerHTML = this.renderBadge(result) + '<span class="status-message">' + escapeHtml(result.message) + "</span>";
  }
};

function isAllowedHiveType(sourceType) {
  return HIVE_TYPES.has(sourceType) || /^decimal\(\d+,\d+\)$/.test(sourceType);
}

function normalizeAttributeLineForParsing(line) {
  return line.replace(/,+$/, "");
}

function parseAttributeLine(line) {
  const parts = normalizeAttributeLineForParsing(line).split(/\s+/);
  const name = parts[0] || "";
  const sourceType = (parts[1] || "").toLowerCase().replace(/\s+/g, "");
  const dateFlag = (parts[2] || "").toLowerCase();
  const validName = /^"[^"]+"$/.test(name) || /^[a-zA-Z_]\w*$/.test(name);
  const validType = /^[a-zA-Z]+(?:\(\d+\s*,\s*\d+\))?$/.test(sourceType);
  const validDateFlag = !dateFlag || ["date", "is_date", "true"].includes(dateFlag);

  if (parts.length < 2 || parts.length > 3 || !validName || !validType || !validDateFlag) {
    return null;
  }
  return {
    name: name.replace(/^"|"$/g, "").toLowerCase(),
    rawName: name,
    sourceType: sourceType,
    dateFlag: dateFlag,
    trailingText: parts.slice(2).join(" ")
  };
}

function parseAttributesText(text) {
  const columns = [];
  const errors = [];
  const seen = {};

  text.split(/\r?\n/).forEach(function (rawLine, index) {
    const line = rawLine.trim();
    const lineNumber = index + 1;
    let parsed;

    if (!line) {
      return;
    }
    if (line.includes(",") && line.charAt(line.length - 1) !== ",") {
      errors.push("Строка " + lineNumber + ": формат `name,type` не поддерживается. Используйте: `name type`.");
      return;
    }
    parsed = parseAttributeLine(line);
    if (!parsed) {
      errors.push("Строка " + lineNumber + ": ожидается SQL-like формат `attribute hive_type[, ]`.");
      return;
    }
    if (!isAllowedHiveType(parsed.sourceType)) {
      errors.push("Строка " + lineNumber + ": неизвестный Hive-тип `" + parsed.sourceType + "`.");
      return;
    }
    if (seen[parsed.name]) {
      errors.push("Строка " + lineNumber + ": атрибут `" + parsed.name + "` повторяется.");
      return;
    }
    seen[parsed.name] = true;
    columns.push({ name: parsed.name, sourceType: parsed.sourceType, isDate: Boolean(parsed.dateFlag) });
  });

  if (!columns.length) {
    errors.push("Нужно указать хотя бы один атрибут.");
  }
  return { columns: columns, errors: errors };
}

function escapeHtml(value) {
  return value.replace(/[&<>"']/g, function (char) {
    return {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    }[char];
  });
}

function highlightAttributeLine(rawLine) {
  const line = rawLine.trim();
  const parsed = parseAttributeLine(line);
  if (!line) {
    return "";
  }
  if (!parsed) {
    return '<span class="sql-error">' + escapeHtml(rawLine) + "</span>";
  }
  return [
    '<span class="sql-identifier">',
    escapeHtml(parsed.rawName),
    "</span>",
    " ",
    '<span class="sql-type">',
    escapeHtml(parsed.sourceType),
    "</span>",
    '<span class="sql-extra">',
    escapeHtml(parsed.trailingText ? " " + parsed.trailingText : ""),
    "</span>"
  ].join("");
}

function renderAttributesHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = text.split(/\r?\n/).map(highlightAttributeLine).join("\n") + "\n";
}

function renderSqlLikeHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = escapeHtml(text || "") + "\n";
}

function highlightSqlArtifactLine(rawLine) {
  const tokenPattern = new RegExp(
    String.raw`('[^']*'|"[^"]*"|\b(?:` + SQL_ARTIFACT_KEYWORDS.join("|") + String.raw`)\b|>=|<=|<>|!=|=|>|<|\(|\)|\b\d+(?:\.\d+)?\b)`,
    "gi"
  );
  const line = rawLine || "";
  let html = "";
  let lastIndex = 0;
  let match;

  while ((match = tokenPattern.exec(line)) !== null) {
    html += escapeHtml(line.slice(lastIndex, match.index));
    html += renderFilterToken(match[0]);
    lastIndex = match.index + match[0].length;
  }
  html += escapeHtml(line.slice(lastIndex));
  return html;
}

function renderSqlArtifactHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = (text || "").split(/\r?\n/).map(highlightSqlArtifactLine).join("\n") + "\n";
}

function findYamlCommentIndex(line) {
  let quote = "";
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    const previous = line[index - 1] || "";
    if ((char === '"' || char === "'") && previous !== "\\") {
      quote = quote === char ? "" : quote || char;
    }
    if (char === "#" && !quote && (index === 0 || /\s/.test(previous))) {
      return index;
    }
  }
  return -1;
}

function highlightYamlScalar(value) {
  const tokenPattern = new RegExp(
    String.raw`("[^"]*"|'[^']*'|\b(?:` + YAML_KEYWORDS.join("|") + String.raw`|~)\b|-?\b\d+(?:\.\d+)?\b)`,
    "gi"
  );
  let html = "";
  let lastIndex = 0;
  let match = tokenPattern.exec(value);

  while (match) {
    const token = match[0];
    html += escapeHtml(value.slice(lastIndex, match.index));
    if (/^["']/.test(token)) {
      html += '<span class="yaml-string">' + escapeHtml(token) + "</span>";
    } else if (/^-?\d/.test(token)) {
      html += '<span class="yaml-number">' + escapeHtml(token) + "</span>";
    } else {
      html += '<span class="yaml-literal">' + escapeHtml(token) + "</span>";
    }
    lastIndex = match.index + token.length;
    match = tokenPattern.exec(value);
  }

  html += escapeHtml(value.slice(lastIndex));
  return html;
}

function highlightYamlArtifactLine(rawLine = "") {
  const commentIndex = findYamlCommentIndex(rawLine);
  const mainLine = commentIndex >= 0 ? rawLine.slice(0, commentIndex) : rawLine;
  const comment = commentIndex >= 0 ? rawLine.slice(commentIndex) : "";
  const keyMatch = /^(\s*)(-\s*)?([^:#][^:]*?)(\s*:\s*)(.*)$/.exec(mainLine);
  const listMatch = /^(\s*)(-\s+)(.*)$/.exec(mainLine);
  const commentHtml = comment ? '<span class="yaml-comment">' + escapeHtml(comment) + "</span>" : "";

  if (/^\s*$/.test(rawLine)) {
    return "";
  }
  if (/^\s*#/.test(rawLine)) {
    return '<span class="yaml-comment">' + escapeHtml(rawLine) + "</span>";
  }
  if (keyMatch) {
    return escapeHtml(keyMatch[1])
      + (keyMatch[2] ? '<span class="yaml-dash">' + escapeHtml(keyMatch[2]) + "</span>" : "")
      + '<span class="yaml-key">' + escapeHtml(keyMatch[3]) + "</span>"
      + '<span class="yaml-colon">' + escapeHtml(keyMatch[4]) + "</span>"
      + highlightYamlScalar(keyMatch[5])
      + commentHtml;
  }
  if (listMatch) {
    return escapeHtml(listMatch[1])
      + '<span class="yaml-dash">' + escapeHtml(listMatch[2]) + "</span>"
      + highlightYamlScalar(listMatch[3])
      + commentHtml;
  }
  return highlightYamlScalar(mainLine) + commentHtml;
}

function renderYamlArtifactHighlight(container, text) {
  if (!container) {
    return;
  }
  const lines = (text || "").split(/\r?\n/);
  container.innerHTML = lines.map(function (line) {
    return '<span class="yaml-line">' + highlightYamlArtifactLine(line) + "</span>";
  }).join("");
}

function highlightJsonArtifactLine(rawLine) {
  const line = escapeHtml(rawLine || "");
  return line.replace(
    /(&quot;[^&]*?&quot;)(\s*:)/g,
    '<span class="sql-keyword">$1</span><span class="sql-operator">$2</span>'
  ).replace(
    /(:\s*)(&quot;[^&]*?&quot;)/g,
    '$1<span class="sql-literal">$2</span>'
  ).replace(
    /\b(-?\d+(?:\.\d+)?)\b/g,
    '<span class="sql-literal">$1</span>'
  ).replace(
    new RegExp(String.raw`\b(` + JSON_KEYWORDS.join("|") + String.raw`)\b`, "g"),
    '<span class="sql-type">$1</span>'
  );
}

function renderJsonArtifactHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = (text || "").split(/\r?\n/).map(highlightJsonArtifactLine).join("\n") + "\n";
}

function highlightXmlArtifactLine(rawLine) {
  const line = escapeHtml(rawLine || "");
  if (/^\s*&lt;!--/.test(line)) {
    return '<span class="xml-comment">' + line + "</span>";
  }
  return line.replace(
    /(&lt;\/?[\w:.-]+)/g,
    '<span class="xml-tag">$1</span>'
  ).replace(
    /([\w:.-]+)(=)(&quot;[^&]*?&quot;)/g,
    '<span class="xml-attribute">$1</span><span class="xml-operator">$2</span><span class="xml-string">$3</span>'
  ).replace(
    /(--&gt;|\/?&gt;)/g,
    '<span class="xml-tag">$1</span>'
  );
}

function renderXmlArtifactHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = (text || "").split(/\r?\n/).map(highlightXmlArtifactLine).join("\n") + "\n";
}

function highlightMarkdownArtifactLine(rawLine) {
  const line = escapeHtml(rawLine || "");
  if (/^\s*#/.test(line)) {
    return '<span class="md-heading">' + line + "</span>";
  }
  if (/^\|(?::?-+:?\|)+$/.test(line.replace(/\s/g, ""))) {
    return '<span class="md-table-rule">' + line + "</span>";
  }
  if (line.startsWith("|")) {
    return '<span class="md-table-row">' + line + "</span>";
  }
  return line.replace(/(`[^`]+`)/g, '<span class="md-code">$1</span>');
}

function renderMarkdownArtifactHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = (text || "").split(/\r?\n/).map(highlightMarkdownArtifactLine).join("\n") + "\n";
}

function highlightFilterExpressionLine(rawLine) {
  const tokenPattern = new RegExp(
    String.raw`('[^']*'|"[^"]*"|\b(?:` + SQL_FILTER_KEYWORDS.join("|") + String.raw`)\b|!~~\*|!~~|~~\*|~~|!~\*|!~|~\*|~|@@|::|>=|<=|<>|!=|=|>|<|\(|\)|\b\d+(?:\.\d+)?\b)`,
    "gi"
  );
  const line = rawLine || "";
  let html = "";
  let lastIndex = 0;
  let match;

  while ((match = tokenPattern.exec(line)) !== null) {
    html += escapeHtml(line.slice(lastIndex, match.index));
    html += renderFilterToken(match[0]);
    lastIndex = match.index + match[0].length;
  }
  html += escapeHtml(line.slice(lastIndex));
  return html;
}

function renderFilterToken(rawToken) {
  const token = escapeHtml(rawToken);
  if (/^'.*'$|^".*"$/.test(rawToken)) {
    return '<span class="sql-literal">' + token + "</span>";
  }
  if (/^\d/.test(rawToken)) {
    return '<span class="sql-literal">' + token + "</span>";
  }
  if (/^(::|>=|<=|<>|!=|=|>|<|\(|\))$/.test(rawToken)) {
    return '<span class="sql-operator">' + token + "</span>";
  }
  return '<span class="sql-keyword">' + token + "</span>";
}

function renderFilterExpressionHighlight(container, text) {
  if (!container) {
    return;
  }
  container.innerHTML = (text || "").split(/\r?\n/).map(highlightFilterExpressionLine).join("\n") + "\n";
}

function renderSelectOptions(select, columns, selectedValue, includeEmpty) {
  const nextSelected = columns.some(function (column) { return column.name === selectedValue; }) ? selectedValue : "";
  select.innerHTML = "";
  if (includeEmpty) {
    select.appendChild(new Option("Не использовать", ""));
  }
  columns.forEach(function (column) {
    const option = new Option(column.name, column.name);
    if (column.name === nextSelected) {
      option.selected = true;
    }
    select.appendChild(option);
  });
  select.disabled = columns.length === 0;
}

const NORMALIZED_BRANCH_SUFFIX_FALLBACK = "proxy_mart";

function normalizeBranchSuffix(value) {
  const normalized = value.trim().toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^[-_]+|[-_]+$/g, "");
  return normalized || NORMALIZED_BRANCH_SUFFIX_FALLBACK;
}

function tableNameFromSubscription(subscription) {
  const value = (subscription || "").trim();
  if (!value) {
    return "table_name";
  }
  if (!value.includes(".")) {
    return value;
  }
  const tableName = value.slice(value.lastIndexOf(".") + 1).trim();
  return tableName || "table_name";
}

function observeSubscriptionTableName() {
  const subscriptionInput = document.querySelector("[data-pxf-subscription]");
  const tableNameInput = document.querySelector("[data-table-name]");
  if (!subscriptionInput || !tableNameInput) {
    return;
  }
  let lastDerived = tableNameFromSubscription(subscriptionInput.value);

  function syncTableNameFromSubscription() {
    const derived = tableNameFromSubscription(subscriptionInput.value);
    const current = tableNameInput.value.trim();
    if (!current || current === lastDerived) {
      tableNameInput.value = derived;
      tableNameInput.dispatchEvent(new Event("input", { bubbles: true }));
    }
    lastDerived = derived;
  }

  subscriptionInput.addEventListener("input", syncTableNameFromSubscription);
}

function buildBranchName(branchSuffix) {
  return PARENT_BRANCH + "_" + normalizeBranchSuffix(branchSuffix);
}

function buildReleaseVersion(versionMask, branchSuffix) {
  return versionMask.trim() + "_" + normalizeBranchSuffix(branchSuffix);
}

function bumpVersionMask(versionMask) {
  return versionMask.replace(/^(D-\d{2}\.\d{3}\.\d{2}-)(\d{2})$/, function (_match, prefix, patch) {
    return prefix + String(Number(patch) + 1).padStart(2, "0");
  });
}

function resolveNavSection(sectionId) {
  if (!sectionId) {
    return null;
  }
  return document.getElementById(sectionId);
}

function readNavSectionFromHash() {
  const sectionId = globalThis.location.hash.replace(/^#/, "").trim();
  return resolveNavSection(sectionId) ? sectionId : "";
}

function setActiveNavSection(sectionId) {
  document.querySelectorAll("[data-nav-section]").forEach(function (link) {
    const isActive = link.dataset.navSection === sectionId;
    link.classList.toggle("is-active", isActive);
    if (isActive) {
      link.setAttribute("aria-current", "location");
    } else {
      link.removeAttribute("aria-current");
    }
  });
}

function scrollToNavSection(sectionId, behavior) {
  const target = resolveNavSection(sectionId);
  if (!target) {
    return false;
  }
  target.scrollIntoView({
    behavior: behavior || "smooth",
    block: "start",
  });
  setActiveNavSection(sectionId);
  return true;
}

function navigateToNavSection(sectionId, options) {
  const settings = options || {};
  if (!resolveNavSection(sectionId)) {
    return false;
  }
  const nextHash = "#" + sectionId;
  if (globalThis.location.hash !== nextHash) {
    if (settings.replace) {
      globalThis.history.replaceState({ navSection: sectionId }, "", nextHash);
    } else {
      globalThis.history.pushState({ navSection: sectionId }, "", nextHash);
    }
  }
  scrollToNavSection(sectionId, settings.behavior || "smooth");
  return true;
}

function observeSidebarNavigation() {
  const nav = document.querySelector("[data-sidebar-nav]");
  if (!nav) {
    return;
  }

  nav.addEventListener("click", function (event) {
    const link = event.target.closest("[data-nav-section]");
    if (!link || !nav.contains(link)) {
      return;
    }
    event.preventDefault();
    navigateToNavSection(link.dataset.navSection);
  });

  globalThis.addEventListener("popstate", function () {
    const sectionId = readNavSectionFromHash();
    if (sectionId) {
      scrollToNavSection(sectionId, "auto");
    }
  });

  globalThis.addEventListener("hashchange", function () {
    const sectionId = readNavSectionFromHash();
    if (sectionId) {
      scrollToNavSection(sectionId, "auto");
    }
  });

  if (typeof IntersectionObserver === "function") {
    const sections = ["workspace", "proxy-mart", "attributes", "release", "preview"]
      .map(resolveNavSection)
      .filter(Boolean);
    const observer = new IntersectionObserver(
      function (entries) {
        const visible = entries
          .filter(function (entry) {
            return entry.isIntersecting;
          })
          .sort(function (left, right) {
            return right.intersectionRatio - left.intersectionRatio;
          });
        if (visible.length > 0 && visible[0].target.id) {
          setActiveNavSection(visible[0].target.id);
        }
      },
      {
        root: null,
        rootMargin: "-20% 0px -55% 0px",
        threshold: [0.15, 0.35, 0.55],
      }
    );
    sections.forEach(function (section) {
      observer.observe(section);
    });
  }

  const initialSection = readNavSectionFromHash() || "workspace";
  if (readNavSectionFromHash()) {
    scrollToNavSection(initialSection, "auto");
  } else {
    setActiveNavSection(initialSection);
    globalThis.history.replaceState({ navSection: initialSection }, "", "#" + initialSection);
  }
}

function observeReleaseVersion() {
  const branchSuffix = document.querySelector("[data-branch-suffix]");
  const branchName = document.querySelector("[data-branch-name]");
  const versionMask = document.querySelector("[data-version-mask]");
  const releaseVersion = document.querySelector("[data-release-version]");

  function update() {
    if (!branchSuffix || !branchName || !versionMask || !releaseVersion) {
      return;
    }
    branchName.textContent = buildBranchName(branchSuffix.value);
    releaseVersion.textContent = buildReleaseVersion(versionMask.value, branchSuffix.value);
    FieldSubscriptions.notify("releaseVersionChanged", {
      branchSuffix: normalizeBranchSuffix(branchSuffix.value),
      branchName: branchName.textContent,
      versionMask: versionMask.value.trim(),
      releaseVersion: releaseVersion.textContent
    });
  }

  if (!branchSuffix || !branchName || !versionMask || !releaseVersion) {
    return;
  }
  branchSuffix.addEventListener("input", update);
  versionMask.addEventListener("input", update);
  update();
}

function shouldHideReleaseConflictWarning(state, overwriteActive, bumpActive) {
  if (!state || state.scenario === "none") {
    return true;
  }
  if (!overwriteActive) {
    return false;
  }
  if (state.scenario === "files_only" || state.scenario === "both") {
    return true;
  }
  if (state.scenario === "version_only") {
    return bumpActive || !state.versionInDb;
  }
  return false;
}

function buildReleaseConflictQuery(form) {
  const params = new URLSearchParams({
    workspace_path: form.workspacePath?.value.trim() || "",
    version: form.versionMask?.value.trim() || "",
    branch_suffix: form.branchSuffix?.value.trim() || "",
    target_subdir: form.targetSubdir?.value.trim() || "",
    table_name: form.tableName?.value.trim() || "",
  });
  return "/release-conflict?" + params.toString();
}

function fetchReleaseConflictState(form) {
  if (!form.workspacePath?.value.trim() || !form.tableName?.value.trim()) {
    return Promise.resolve({ scenario: "none", warning: null });
  }
  return fetch(buildReleaseConflictQuery(form))
    .then(function (response) {
      return response.json();
    })
    .catch(function () {
      return { scenario: "none", warning: null };
    });
}

function observeVersionActionToggles() {
  const versionMask = document.querySelector("[data-version-mask]");
  const branchSuffix = document.querySelector("[data-branch-suffix]");
  const workspacePath = document.querySelector("[data-workspace-path]");
  const targetSubdir = document.querySelector("[data-target-subdir]");
  const tableName = document.querySelector("[data-table-name]");
  const bumpToggle = document.querySelector("[data-bump-version-toggle]");
  const overwriteToggle = document.querySelector("[data-overwrite-toggle]");
  const hint = document.querySelector("[data-version-action-hint]");
  const conflictWarning = document.querySelector("[data-release-conflict-warning]");
  const formFields = {
    versionMask: versionMask,
    branchSuffix: branchSuffix,
    workspacePath: workspacePath,
    targetSubdir: targetSubdir,
    tableName: tableName,
  };
  let conflictState = null;
  let refreshTimer = null;

  function syncWarningBannerVisibility() {
    document.querySelectorAll("[data-warning-banner]").forEach(function (banner) {
      const visibleItems = Array.from(banner.querySelectorAll("[data-warning-item]")).some(function (item) {
        return !item.hidden;
      });
      const hasSuggestions = Boolean(banner.querySelector("p"));
      banner.hidden = !visibleItems && !hasSuggestions;
    });
  }

  function applyConflictWarningVisibility() {
    if (!conflictWarning) {
      syncWarningBannerVisibility();
      return;
    }
    const overwriteActive = Boolean(overwriteToggle?.checked);
    const bumpActive = Boolean(bumpToggle?.checked);
    const hideConflict = shouldHideReleaseConflictWarning(conflictState, overwriteActive, bumpActive);
    if (conflictState?.warning) {
      conflictWarning.textContent = conflictState.warning;
      conflictWarning.dataset.releaseScenario = conflictState.scenario;
      conflictWarning.hidden = hideConflict || conflictState.scenario === "none";
    } else {
      conflictWarning.hidden = true;
    }
    syncWarningBannerVisibility();
  }

  function updateActionWarnings() {
    applyConflictWarningVisibility();
  }

  function refreshReleaseConflictState() {
    if (!conflictWarning) {
      return;
    }
    fetchReleaseConflictState(formFields).then(function (state) {
      conflictState = state;
      applyConflictWarningVisibility();
    });
  }

  function scheduleReleaseConflictRefresh() {
    if (!conflictWarning) {
      return;
    }
    if (refreshTimer) {
      clearTimeout(refreshTimer);
    }
    refreshTimer = setTimeout(refreshReleaseConflictState, 200);
  }

  function notifyVersionChanged() {
    if (versionMask) {
      versionMask.dispatchEvent(new Event("input", { bubbles: true }));
    }
    scheduleReleaseConflictRefresh();
  }

  function restoreOriginalVersion() {
    if (versionMask?.dataset.originalVersion) {
      versionMask.value = versionMask.dataset.originalVersion;
      delete versionMask.dataset.originalVersion;
      notifyVersionChanged();
    }
  }

  function updateHint() {
    if (!hint || !bumpToggle || !overwriteToggle) {
      return;
    }
    if (bumpToggle.checked) {
      hint.textContent = "Версия поднята автоматически, overwrite включен обязательно. Отключите поднятие версии, чтобы вернуть прежнее значение.";
    } else if (overwriteToggle.checked) {
      hint.textContent = "Apply перезапишет файлы и заменит запись текущей версии в develops.db.";
    } else {
      hint.textContent = "Оба переключателя выключены: можно отредактировать Version вручную.";
    }
    updateActionWarnings();
  }

  function activateBump() {
    if (!versionMask || !bumpToggle) {
      return;
    }
    if (bumpToggle.checked) {
      if (overwriteToggle) {
        overwriteToggle.checked = true;
      }
      versionMask.dataset.originalVersion = versionMask.value.trim();
      versionMask.value = bumpVersionMask(versionMask.dataset.originalVersion);
      notifyVersionChanged();
    } else {
      restoreOriginalVersion();
    }
    updateHint();
  }

  function activateOverwrite() {
    if (!overwriteToggle) {
      return;
    }
    if (!overwriteToggle.checked && bumpToggle?.checked) {
      bumpToggle.checked = false;
      restoreOriginalVersion();
    }
    updateHint();
  }

  if (!versionMask || !bumpToggle || !overwriteToggle) {
    return;
  }
  if (bumpToggle.checked) {
    overwriteToggle.checked = true;
  }
  bumpToggle.addEventListener("change", activateBump);
  overwriteToggle.addEventListener("change", activateOverwrite);
  versionMask.addEventListener("input", function () {
    if (!bumpToggle.checked) {
      delete versionMask.dataset.originalVersion;
    }
    scheduleReleaseConflictRefresh();
  });
  branchSuffix?.addEventListener("input", scheduleReleaseConflictRefresh);
  workspacePath?.addEventListener("input", scheduleReleaseConflictRefresh);
  targetSubdir?.addEventListener("input", scheduleReleaseConflictRefresh);
  tableName?.addEventListener("input", scheduleReleaseConflictRefresh);
  refreshReleaseConflictState();
  updateHint();
}

function describeCronExpression(expression) {
  const fields = expression.trim().split(/\s+/);
  if (fields.length !== 5) {
    return ValidationService.fail("Cron должен состоять из 5 полей: minute hour day month weekday.", "cron.field_count");
  }
  const invalidField = fields.find(function (field) {
    return !/^[\d*/,-]+$/.test(field);
  });
  if (invalidField) {
    return ValidationService.fail("Cron содержит недопустимое поле `" + invalidField + "`.", "cron.invalid_chars");
  }
  if (expression.trim() === "0 1 * * 1-5") {
    return ValidationService.pass("По будням в 01:00.", "cron.weekdays_1am");
  }
  if (expression.trim() === "0 2 * * 1-5") {
    return ValidationService.pass("По будням в 02:00.", "cron.weekdays_2am");
  }
  if (fields[2] === "*" && fields[3] === "*" && fields[4] === "*") {
    return ValidationService.pass("Каждый день в " + fields[1].padStart(2, "0") + ":" + fields[0].padStart(2, "0") + ".", "cron.daily");
  }
  return ValidationService.pass(
    "Cron принят: " + fields.map(function (field, index) {
      return CRON_FIELD_NAMES[index] + "=" + field;
    }).join(", ") + ".",
    "cron.valid"
  );
}

function observeCronExpression() {
  const input = document.querySelector("[data-cron-expression]");
  const hint = document.querySelector("[data-cron-hint]");

  function update() {
    ValidationService.render(hint, describeCronExpression(input.value));
  }

  if (!input || !hint) {
    return;
  }
  input.addEventListener("input", update);
  update();
}

function renderAttributeHints(container, result) {
  if (result.errors.length) {
    ValidationService.render(container, ValidationService.fail(result.errors[0], "attributes.invalid"));
    return;
  }
  ValidationService.render(container, ValidationService.pass("Найдено атрибутов: " + result.columns.length, "attributes.valid"));
}

function observeAttributes() {
  const editor = document.querySelector("[data-attributes-editor]");
  const hints = document.querySelector("[data-attributes-hints]");
  const help = document.querySelector("[data-attributes-help]");
  const highlight = document.querySelector("[data-attributes-highlight]");
  const distributionSelect = document.querySelector('select[name="distribution_key"]');
  const dateFilterSelect = document.querySelector('select[name="date_filter_column"]');

  function update() {
    const result = parseAttributesText(editor.value);
    renderAttributesHighlight(highlight, editor.value);
    if (distributionSelect) {
      renderSelectOptions(distributionSelect, result.columns, distributionSelect.value, false);
    }
    if (dateFilterSelect) {
      renderSelectOptions(dateFilterSelect, result.columns, dateFilterSelect.value, true);
    }
    renderAttributeHints(hints, result);
    if (help) {
      help.classList.toggle("is-visible", document.activeElement === editor || result.errors.length > 0);
    }
    FieldSubscriptions.notify("attributesChanged", result);
    FieldSubscriptions.notify("filtersChanged", collectFilterState());
  }

  if (!editor) {
    return;
  }
  editor.addEventListener("input", update);
  editor.addEventListener("focus", update);
  editor.addEventListener("blur", update);
  editor.addEventListener("scroll", function () {
    if (highlight) {
      highlight.scrollTop = editor.scrollTop;
      highlight.scrollLeft = editor.scrollLeft;
    }
  });
  document.querySelectorAll("[data-type-chip]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      insertTypeAtCursor(editor, chip.dataset.typeChip);
      update();
      editor.focus();
    });
  });
  update();
}

function resolveSqlLikeRenderer(container, renderHighlight) {
  if (renderHighlight) {
    return renderHighlight;
  }
  if (container.dataset.sqlLikeEditor === "filter-expression") {
    return renderFilterExpressionHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-sql") {
    return renderSqlArtifactHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-yaml") {
    return renderYamlArtifactHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-json") {
    return renderJsonArtifactHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-xml") {
    return renderXmlArtifactHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-markdown") {
    return renderMarkdownArtifactHighlight;
  }
  if (container.dataset.sqlLikeEditor === "artifact-db") {
    return renderSqlArtifactHighlight;
  }
  return renderSqlLikeHighlight;
}

function enhanceSqlLikeEditor(container, renderHighlight) {
  const editor = container.querySelector("textarea");
  const highlight = container.querySelector("[data-sql-highlight]");
  const renderer = resolveSqlLikeRenderer(container, renderHighlight);

  function update() {
    renderer(highlight, editor.value);
  }

  if (!editor || !highlight) {
    return;
  }
  editor.addEventListener("input", update);
  editor.addEventListener("scroll", function () {
    highlight.scrollTop = editor.scrollTop;
    highlight.scrollLeft = editor.scrollLeft;
  });
  update();
}

function insertTypeAtCursor(textarea, typeName) {
  const start = textarea.selectionStart || 0;
  const value = textarea.value;
  const before = value.slice(0, start);
  const after = value.slice(start);
  const lineStart = before.lastIndexOf("\n") + 1;
  const currentLine = before.slice(lineStart);
  const beforeWithoutDuplicateComma = before.replace(/,{2,}$/, ",");
  const insertion = currentLine.trim() && !currentLine.includes(" ") ? " " + typeName : typeName;
  textarea.value = beforeWithoutDuplicateComma + insertion + after.replace(/^,+/, "");
  textarea.selectionStart = textarea.selectionEnd = start + insertion.length;
  textarea.dispatchEvent(new Event("input", { bubbles: true }));
}

function validatePxfSubscription(value) {
  const parts = value.trim().split(".");
  if (parts.length !== 2) {
    return ValidationService.fail("PXF subscription должен иметь формат `schema.table`.", "pxf.format");
  }
  if (!parts[0]) {
    return ValidationService.fail("Отсутствует schema слева от точки.", "pxf.schema_missing");
  }
  if (!parts[0].startsWith("prx_")) {
    return ValidationService.fail("Schema должна начинаться с `prx_`.", "pxf.schema_prefix");
  }
  if (!parts[1]) {
    return ValidationService.fail("Отсутствует table справа от точки.", "pxf.table_missing");
  }
  return ValidationService.pass("PXF subscription валиден.", "pxf.valid");
}

function observePxfSubscription() {
  const input = document.querySelector("[data-pxf-subscription]");
  const status = document.querySelector("[data-pxf-status]");

  function update() {
    const result = validatePxfSubscription(input.value);
    ValidationService.render(status, result);
  }

  if (!input || !status) {
    return;
  }
  input.addEventListener("input", update);
  FieldSubscriptions.watch(input, "pxfChanged", function () {
    return validatePxfSubscription(input.value);
  });
  update();
}

function collectReleaseNotesState() {
  const devLabel = document.querySelector('[data-release-note-field="dev_label"]');
  const devComment = document.querySelector('[data-release-note-field="dev_comment"]');
  return {
    devLabel: devLabel ? devLabel.value.trim() : "",
    devComment: devComment ? devComment.value.trim() : ""
  };
}

function validateReleaseNotesState(state) {
  if (!state.devLabel) {
    return ValidationService.fail("dev_label обязателен для release_notes_db/develops.db.", "release_notes.dev_label_required");
  }
  if (!state.devComment) {
    return ValidationService.fail("dev_comment обязателен для release_notes_db/develops.db и README.md.", "release_notes.dev_comment_required");
  }
  return ValidationService.pass("Release notes поля заполнены и будут использованы в develops.db и README.md.", "release_notes.ready");
}

function cacheReleaseNoteField(field) {
  try {
    localStorage.setItem(RELEASE_NOTES_CACHE_PREFIX + field.dataset.releaseNoteField, field.value);
  } catch (error) {
    globalThis.console.debug("Release notes cache write skipped.", error);
    return;
  }
}

function restoreReleaseNoteField(field) {
  try {
    const cachedValue = localStorage.getItem(RELEASE_NOTES_CACHE_PREFIX + field.dataset.releaseNoteField);
    if (!field.value && cachedValue) {
      field.value = cachedValue;
    }
  } catch (error) {
    globalThis.console.debug("Release notes cache restore skipped.", error);
    return;
  }
}

function observeReleaseNotesValidation() {
  const fields = document.querySelectorAll("[data-release-note-field]");
  const status = document.querySelector("[data-release-notes-status]");

  function update(state) {
    if (!status) {
      return;
    }
    ValidationService.render(status, validateReleaseNotesState(state || collectReleaseNotesState()));
  }

  function syncAndUpdate() {
    fields.forEach(cacheReleaseNoteField);
    update(collectReleaseNotesState());
  }

  if (!fields.length || !status) {
    return;
  }
  fields.forEach(function (field) {
    restoreReleaseNoteField(field);
    field.addEventListener("input", syncAndUpdate);
    field.addEventListener("change", syncAndUpdate);
    field.addEventListener("keyup", syncAndUpdate);
  });
  FieldSubscriptions.subscribe("releaseNotesChanged", update);
  fields.forEach(function (field) {
    FieldSubscriptions.watch(field, "releaseNotesChanged", collectReleaseNotesState);
  });
  setTimeout(syncAndUpdate, 0);
  window.addEventListener("pageshow", syncAndUpdate);
  syncAndUpdate();
}

function renderStatusBadge(ok, message) {
  const result = ValidationService.result(ok, message || "", ok ? "legacy.pass" : "legacy.fail");
  return ValidationService.renderBadge(result) + (message ? '<span class="status-message">' + escapeHtml(message) + "</span>" : "");
}

function createCustomFilterRow(value) {
  const row = document.createElement("div");
  const editorWrap = document.createElement("div");
  const highlight = document.createElement("pre");
  const input = document.createElement("textarea");
  const button = document.createElement("button");

  row.className = "custom-filter-row";
  editorWrap.className = "sql-editor compact";
  editorWrap.dataset.sqlLikeEditor = "filter-expression";
  highlight.className = "sql-highlight";
  highlight.dataset.sqlHighlight = "";
  input.name = "custom_filters";
  input.rows = 1;
  input.placeholder = "status_id is not null";
  input.spellcheck = false;
  input.value = value || "";
  button.type = "button";
  button.dataset.removeFilter = "";
  button.textContent = "Удалить";
  editorWrap.appendChild(highlight);
  editorWrap.appendChild(input);
  row.appendChild(editorWrap);
  row.appendChild(button);
  enhanceSqlLikeEditor(editorWrap);
  return row;
}

function collectFilterState() {
  const loadMode = document.querySelector("[data-load-mode]");
  const dateFilterColumn = document.querySelector('select[name="date_filter_column"]');
  const customFilters = document.querySelector("[data-custom-filters]");
  const customValues = [];
  if (customFilters) {
    customFilters.querySelectorAll('[name="custom_filters"]').forEach(function (input) {
      customValues.push(input.value);
    });
  }
  return {
    loadMode: loadMode ? loadMode.value : "replace_all",
    dateFilterColumn: dateFilterColumn ? dateFilterColumn.value : "",
    customFilters: customValues
  };
}

function hasBalancedCharacters(expression) {
  let quote = "";
  let depth = 0;

  for (let index = 0; index < expression.length; index += 1) {
    const char = expression.charAt(index);
    if (quote) {
      quote = closeQuoteIfNeeded(quote, char);
      continue;
    }
    if (isSqlQuote(char)) {
      quote = char;
      continue;
    }
    depth = nextParenthesesDepth(depth, char);
    if (depth < 0) {
      return false;
    }
  }
  return !quote && depth === 0;
}

function isSqlQuote(char) {
  return char === "'" || char === '"';
}

function closeQuoteIfNeeded(currentQuote, char) {
  return char === currentQuote ? "" : currentQuote;
}

function nextParenthesesDepth(depth, char) {
  if (char === "(") {
    return depth + 1;
  }
  if (char === ")") {
    return depth - 1;
  }
  return depth;
}

function validateCustomFilterExpression(expression) {
  const normalized = expression.trim();
  if (!normalized) {
    return ValidationService.pass("Custom filter пустой и будет пропущен.", "filter.empty");
  }
  if (SQL_INVALID_OPERATOR_PATTERN.test(normalized)) {
    return ValidationService.fail("Custom filter содержит неизвестный или неверно написанный SQL-оператор.", "filter.operator_unknown");
  }
  if (/;/.test(normalized) || /--|\/\*/.test(normalized)) {
    return ValidationService.fail("Custom filter должен быть одним SQL predicate без `;` и комментариев.", "filter.statement_boundary");
  }
  if (/\b(select|insert|update|delete|drop|truncate|alter|create|merge|copy|grant|revoke)\b/i.test(normalized)) {
    return ValidationService.fail("Custom filter допускает только predicate, без SQL-команд.", "filter.forbidden_keyword");
  }
  if (!hasBalancedCharacters(normalized)) {
    return ValidationService.fail("Custom filter содержит незакрытые кавычки или скобки.", "filter.unbalanced");
  }
  if (!hasSupportedSqlOperator(normalized)) {
    return ValidationService.fail("Custom filter должен содержать SQL-оператор сравнения или predicate.", "filter.operator_missing");
  }
  return ValidationService.pass("Custom filter синтаксически похож на predicate.", "filter.valid");
}

function hasSupportedSqlOperator(expression) {
  if (SQL_SYMBOLIC_OPERATORS.some(function (operator) {
    return expression.includes(operator) && operator !== "::" && operator !== "(" && operator !== ")";
  })) {
    return true;
  }
  return SQL_WORD_OPERATOR_PATTERNS.some(function (pattern) {
    return pattern.test(expression);
  });
}

function observeCustomFilters() {
  const container = document.querySelector("[data-custom-filters]");
  const addButton = document.querySelector("[data-add-custom-filter]");
  if (!container || !addButton) {
    return;
  }
  addButton.addEventListener("click", function () {
    container.appendChild(createCustomFilterRow(""));
    FieldSubscriptions.notify("filtersChanged", collectFilterState());
  });
  container.addEventListener("click", function (event) {
    if (!event.target.matches("[data-remove-filter]")) {
      return;
    }
    const rows = container.querySelectorAll(".custom-filter-row");
    if (rows.length > 1) {
      event.target.closest(".custom-filter-row").remove();
    } else {
      event.target.closest(".custom-filter-row").querySelector('[name="custom_filters"]').value = "";
    }
    FieldSubscriptions.notify("filtersChanged", collectFilterState());
  });
  container.addEventListener("input", function () {
    FieldSubscriptions.notify("filtersChanged", collectFilterState());
  });
  container.querySelectorAll("[data-sql-like-editor]").forEach(function (editor) {
    enhanceSqlLikeEditor(editor);
  });
}

function validateFilterState(loadMode, dateFilterColumn, customFilters) {
  const hasDateFilter = Boolean(dateFilterColumn);
  const customCount = customFilters.filter(function (value) { return value.trim(); }).length;
  const invalidCustomFilter = customFilters.map(validateCustomFilterExpression).find(function (result) { return !result.ok; });

  if (invalidCustomFilter) {
    return invalidCustomFilter;
  }

  if (loadMode === "increment" && !hasDateFilter) {
    return ValidationService.fail("Для increment обязателен date-filter column.", "filters.increment_date_required");
  }
  if (hasDateFilter || customCount > 0) {
    return ValidationService.pass("Фильтры будут добавлены в `where 1 = 1`.", "filters.enabled");
  }
  return ValidationService.pass("Фильтры не заданы, для replace all это допустимо.", "filters.empty_allowed");
}

function observeFilterValidation() {
  const loadMode = document.querySelector("[data-load-mode]");
  const dateFilterColumn = document.querySelector('select[name="date_filter_column"]');
  const customFilters = document.querySelector("[data-custom-filters]");
  const status = document.querySelector("[data-filter-status]");

  function update(state) {
    let result;
    if (!loadMode || !dateFilterColumn || !customFilters || !status) {
      return;
    }
    state = state || collectFilterState();
    result = validateFilterState(state.loadMode, state.dateFilterColumn, state.customFilters);
    ValidationService.render(status, result);
  }

  if (!loadMode || !dateFilterColumn || !customFilters || !status) {
    return;
  }
  FieldSubscriptions.watch(loadMode, "filtersChanged", collectFilterState);
  FieldSubscriptions.watch(dateFilterColumn, "filtersChanged", collectFilterState);
  FieldSubscriptions.subscribe("filtersChanged", update);
  FieldSubscriptions.subscribe("attributesChanged", function () {
    update(collectFilterState());
  });
  update(collectFilterState());
}

function relativePathFromWorkspace(workspacePath, selectedPath) {
  const normalizedWorkspace = workspacePath.replace(/\/+$/, "");
  if (!normalizedWorkspace) {
    return "";
  }
  if (selectedPath === normalizedWorkspace) {
    return ".";
  }
  if (!selectedPath.startsWith(normalizedWorkspace + "/")) {
    return "";
  }
  return selectedPath.slice(normalizedWorkspace.length).replace(/^\/+/, "") || ".";
}

function pathBaseName(path) {
  const parts = path.replace(/\/+$/, "").split("/");
  for (let index = parts.length - 1; index >= 0; index -= 1) {
    if (parts[index]) {
      return parts[index];
    }
  }
  return "";
}

function currentWorkspaceMode() {
  const checked = document.querySelector('input[name="workspace_mode"]:checked');
  return checked ? checked.value : "testing";
}

function validateTargetPath(workspacePath, targetPath, workspaceMode) {
  if (workspaceMode === "normal" && pathBaseName(workspacePath) !== "greenplum_releases") {
    return ValidationService.fail("В рабочем контуре Git clone path должен указывать на корень greenplum_releases.", "target.greenplum_root");
  }
  if (!targetPath.trim()) {
    return ValidationService.fail("Target folder обязателен.", "target.empty");
  }
  if (targetPath.startsWith("/") || targetPath.includes("..")) {
    return ValidationService.fail("Target folder должен быть внутри Git clone path и не может указывать выше него.", "target.escape");
  }
  if (targetPath.trim() === ".") {
    return ValidationService.pass("Файлы будут сохранены прямо в Git clone path.", "target.root");
  }
  return ValidationService.pass("Файлы будут сохранены внутри Git clone path: " + targetPath.trim(), "target.relative");
}

function observeTargetPathValidation() {
  const workspaceInput = document.querySelector("[data-workspace-path]");
  const targetInput = document.querySelector("[data-target-subdir]");
  const status = document.querySelector("[data-target-path-status]");
  const workspaceModeInputs = document.querySelectorAll('input[name="workspace_mode"]');

  function update() {
    ValidationService.render(status, validateTargetPath(workspaceInput.value, targetInput.value, currentWorkspaceMode()));
  }

  if (!workspaceInput || !targetInput || !status) {
    return;
  }
  workspaceInput.addEventListener("input", update);
  targetInput.addEventListener("input", update);
  workspaceModeInputs.forEach(function (input) {
    input.addEventListener("change", update);
  });
  update();
}

function observeDirectoryPicker() {
  const modal = document.getElementById("path-picker-modal");
  const tree = document.querySelector("[data-directory-tree]");
  const currentLabel = document.querySelector("[data-path-picker-current]");
  const title = document.querySelector("[data-path-picker-title]");
  const parentButton = document.querySelector("[data-path-parent]");
  const selectButton = document.querySelector("[data-path-select]");
  const workspaceInput = document.querySelector("[data-workspace-path]");
  const targetInput = document.querySelector("[data-target-subdir]");
  let pickerMode = "workspace";
  let currentPath = "";
  let parentPath = "";

  function createDirectoryNode(entry, depth) {
    const item = document.createElement("div");
    const row = document.createElement("button");
    const children = document.createElement("div");
    item.className = "directory-tree-item";
    row.type = "button";
    row.className = "directory-node";
    row.dataset.path = entry.path;
    row.dataset.depth = String(depth);
    row.innerHTML = '<span class="tree-caret">›</span><span class="tree-folder" aria-hidden="true"></span><span>' + escapeHtml(entry.name) + "</span>";
    row.style.setProperty("--tree-depth", depth);
    children.className = "directory-children";
    item.appendChild(row);
    item.appendChild(children);
    return item;
  }

  function renderListing(payload, container, depth) {
    currentPath = payload.current_path || "";
    parentPath = payload.parent_path || "";
    currentLabel.textContent = currentPath;
    parentButton.disabled = !parentPath;
    container.innerHTML = "";
    (payload.directories || []).forEach(function (entry) {
      container.appendChild(createDirectoryNode(entry, depth));
    });
    if (!payload.directories || payload.directories.length === 0) {
      container.innerHTML = '<p class="field-note">Нет доступных вложенных каталогов.</p>';
    }
  }

  function loadPath(path, container, depth) {
    const query = path ? "?path=" + encodeURIComponent(path) : "";
    return fetch("/directories" + query)
      .then(function (response) { return response.json(); })
      .then(function (payload) {
        if (payload.error) {
          (container || tree).innerHTML = '<p class="field-note">' + escapeHtml(payload.error) + "</p>";
          return;
        }
        renderListing(payload, container || tree, depth || 0);
      });
  }

  if (!modal || !tree || !currentLabel || !title || !parentButton || !selectButton || !workspaceInput || !targetInput) {
    return;
  }

  document.querySelectorAll("[data-open-path-picker]").forEach(function (button) {
    button.addEventListener("click", function () {
      pickerMode = button.dataset.openPathPicker;
      title.textContent = pickerMode === "workspace" ? "Выберите Git clone path" : "Выберите Target folder";
      loadPath(workspaceInput.value, tree, 0);
      modal.showModal();
    });
  });
  tree.addEventListener("click", function (event) {
    const node = event.target.closest("[data-path]");
    let children;
    if (!node) {
      return;
    }
    currentPath = node.dataset.path;
    currentLabel.textContent = currentPath;
    tree.querySelectorAll(".directory-node.selected").forEach(function (selected) {
      selected.classList.remove("selected");
    });
    node.classList.add("selected");
    children = node.parentElement.querySelector(".directory-children");
    if (node.dataset.loaded === "true") {
      children.hidden = !children.hidden;
      node.classList.toggle("expanded", !children.hidden);
      return;
    }
    loadPath(node.dataset.path, children, Number(node.dataset.depth || 0) + 1).then(function () {
      node.dataset.loaded = "true";
      node.classList.add("expanded");
      children.hidden = false;
    });
  });
  parentButton.addEventListener("click", function () {
    if (parentPath) {
      loadPath(parentPath);
    }
  });
  selectButton.addEventListener("click", function () {
    if (pickerMode === "workspace") {
      workspaceInput.value = currentPath;
    } else {
      const relativePath = relativePathFromWorkspace(workspaceInput.value, currentPath);
      targetInput.value = relativePath || targetInput.value;
    }
    targetInput.dispatchEvent(new Event("input", { bubbles: true }));
    modal.close();
  });
}

function notifyBrowserSessionClose() {
  const endpoint = "/session/close";
  if (navigator.sendBeacon) {
    navigator.sendBeacon(endpoint);
    return;
  }
  fetch(endpoint, { method: "POST", keepalive: true }).catch(function () {
    return undefined;
  });
}

globalThis.ProxyMartUi = {
  SQL_FILTER_KEYWORDS: SQL_FILTER_KEYWORDS,
  SQL_ARTIFACT_KEYWORDS: SQL_ARTIFACT_KEYWORDS,
  SQL_SYMBOLIC_OPERATORS: SQL_SYMBOLIC_OPERATORS,
  SQL_WORD_OPERATOR_PATTERNS: SQL_WORD_OPERATOR_PATTERNS,
  FieldSubscriptions: FieldSubscriptions,
  ValidationService: ValidationService,
  parseAttributesText: parseAttributesText,
  normalizeAttributeLineForParsing: normalizeAttributeLineForParsing,
  renderSelectOptions: renderSelectOptions,
  normalizeBranchSuffix: normalizeBranchSuffix,
  buildBranchName: buildBranchName,
  buildReleaseVersion: buildReleaseVersion,
  bumpVersionMask: bumpVersionMask,
  shouldHideReleaseConflictWarning: shouldHideReleaseConflictWarning,
  fetchReleaseConflictState: fetchReleaseConflictState,
  tableNameFromSubscription: tableNameFromSubscription,
  observeSubscriptionTableName: observeSubscriptionTableName,
  observeReleaseVersion: observeReleaseVersion,
  observeVersionActionToggles: observeVersionActionToggles,
  describeCronExpression: describeCronExpression,
  observeCronExpression: observeCronExpression,
  collectReleaseNotesState: collectReleaseNotesState,
  validateReleaseNotesState: validateReleaseNotesState,
  observeReleaseNotesValidation: observeReleaseNotesValidation,
  renderAttributeHints: renderAttributeHints,
  renderAttributesHighlight: renderAttributesHighlight,
  renderSqlLikeHighlight: renderSqlLikeHighlight,
  renderFilterExpressionHighlight: renderFilterExpressionHighlight,
  renderSqlArtifactHighlight: renderSqlArtifactHighlight,
  renderYamlArtifactHighlight: renderYamlArtifactHighlight,
  renderJsonArtifactHighlight: renderJsonArtifactHighlight,
  highlightFilterExpressionLine: highlightFilterExpressionLine,
  validateCustomFilterExpression: validateCustomFilterExpression,
  hasSupportedSqlOperator: hasSupportedSqlOperator,
  enhanceSqlLikeEditor: enhanceSqlLikeEditor,
  insertTypeAtCursor: insertTypeAtCursor,
  validatePxfSubscription: validatePxfSubscription,
  createCustomFilterRow: createCustomFilterRow,
  validateFilterState: validateFilterState,
  collectFilterState: collectFilterState,
  relativePathFromWorkspace: relativePathFromWorkspace,
  validateTargetPath: validateTargetPath,
  observeTargetPathValidation: observeTargetPathValidation,
  observeDirectoryPicker: observeDirectoryPicker,
  observeSidebarNavigation: observeSidebarNavigation,
  navigateToNavSection: navigateToNavSection,
  notifyBrowserSessionClose: notifyBrowserSessionClose
};

document.addEventListener("DOMContentLoaded", function () {
  observeSidebarNavigation();

  const modalButtons = document.querySelectorAll("[data-modal-target]");
  modalButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      const modal = document.getElementById(button.dataset.modalTarget);
      if (modal && typeof modal.showModal === "function") {
        modal.dataset.returnFocus = button.dataset.modalTarget;
        modal.showModal();
      }
    });
  });
  document.querySelectorAll("dialog").forEach(function (modal) {
    modal.addEventListener("close", function () {
      const opener = document.querySelector('[data-modal-target="' + modal.dataset.returnFocus + '"]');
      if (opener) {
        opener.focus();
      }
    });
  });

  observeAttributes();
  observeSubscriptionTableName();
  observeReleaseVersion();
  observeVersionActionToggles();
  observeCronExpression();
  observeReleaseNotesValidation();
  document.querySelectorAll("[data-sql-like-editor]").forEach(function (editor) {
    if (!editor.querySelector("[data-attributes-editor]")) {
      enhanceSqlLikeEditor(editor);
    }
  });
  observePxfSubscription();
  observeCustomFilters();
  observeFilterValidation();
  observeDirectoryPicker();
  observeTargetPathValidation();
  window.addEventListener("pagehide", notifyBrowserSessionClose);
});

