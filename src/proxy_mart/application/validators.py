from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from proxy_mart.domain.entities import ColumnSpec, DateFilterOperator, FilterSpec, FilterType, LoadMode
from proxy_mart.domain.policies import ReservedNamePolicy, TypeMappingPolicy


PARENT_BRANCH = "CI08418162_source_stg"
DEVOPS_CONSTANTS = {
    "nexus3_group_id": "CI03934543",
    "nexus3_artifact_id": "CI08418162",
    "sq_pr_key": "sqCI08418162_source_stg",
    "sq_pr_name": "sqCI08418162_source_stg",
}
DEFAULT_MUS_CODE = "00140048"
DEFAULT_SM_NAME = "Расчет источников"
DEFAULT_MUS_PO_MAIL = "dvsolonnikov@omega.sbrf.ru, dvsolonnikov@sberbank.ru"
NORMALIZED_BRANCH_SUFFIX_FALLBACK = "proxy_mart"
ALLOWED_EMAIL_DOMAINS = ("omega.sbrf.ru", "sberbank.ru")
VERSION_MASK_PATTERN = re.compile(r"^D-\d{2}\.\d{3}\.\d{2}-\d{2}$")


@dataclass(frozen=True)
class ValidationMessage:
    field: str
    message: str
    severity: str = "error"


@dataclass(frozen=True)
class AttributeParseResult:
    columns: tuple[ColumnSpec, ...]
    messages: tuple[ValidationMessage, ...]

    @property
    def ok(self) -> bool:
        return not any(message.severity == "error" for message in self.messages)


class AttributeParser:
    _line_pattern = re.compile(
        r'^(?P<name>"[^"]+"|[a-zA-Z_][a-zA-Z0-9_]*)\s+'
        r"(?P<type>[a-zA-Z]+(?:\(\d+\s*,\s*\d+\))?)"
        r"(?:\s+(?P<date>date|is_date|true))?,?$",
        re.IGNORECASE,
    )

    @classmethod
    def parse(cls, text: str) -> AttributeParseResult:
        messages: list[ValidationMessage] = []
        columns: list[ColumnSpec] = []
        seen: set[str] = set()

        for line_number, raw_line in enumerate(text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            if "," in line and not line.endswith(","):
                messages.append(
                    ValidationMessage(
                        "attributes",
                        f"Строка {line_number}: формат `name,type` не поддерживается. Используйте: `name type`.",
                    )
                )
                continue

            match = cls._line_pattern.match(line)
            if not match:
                messages.append(
                    ValidationMessage(
                        "attributes",
                        f"Строка {line_number}: ожидается SQL-like формат `attribute hive_type[, ]`.",
                    )
                )
                continue

            raw_name = match.group("name").strip('"').lower()
            source_type = match.group("type").lower().replace(" ", "")
            if not cls._is_allowed_hive_type(source_type):
                suggestions = ", ".join(sorted(TypeMappingPolicy.HIVE_TO_GP.keys()))
                messages.append(
                    ValidationMessage(
                        "attributes",
                        f"Строка {line_number}: неизвестный Hive-тип `{source_type}`. Допустимые типы: {suggestions}, decimal(p,s).",
                    )
                )
                continue
            if raw_name in seen:
                messages.append(ValidationMessage("attributes", f"Строка {line_number}: атрибут `{raw_name}` повторяется."))
                continue
            seen.add(raw_name)
            columns.append(ColumnSpec(name=raw_name, source_type=source_type, is_date=bool(match.group("date"))))

        if not columns:
            messages.append(ValidationMessage("attributes", "Нужно указать хотя бы один атрибут."))
        return AttributeParseResult(tuple(columns), tuple(messages))

    @staticmethod
    def _is_allowed_hive_type(source_type: str) -> bool:
        return source_type in TypeMappingPolicy.HIVE_TO_GP or re.fullmatch(r"decimal\(\d+,\d+\)", source_type) is not None


def build_branch_name(branch_suffix: str, parent_branch: str = PARENT_BRANCH) -> str:
    return f"{parent_branch}_{normalize_branch_suffix(branch_suffix)}"


def normalize_branch_suffix(branch_suffix: str) -> str:
    suffix = re.sub(r"[^a-zA-Z0-9_-]+", "-", branch_suffix.strip()).strip("-_").lower()
    suffix = re.sub(r"-+", "-", suffix)
    return suffix or NORMALIZED_BRANCH_SUFFIX_FALLBACK


def build_release_version(version_mask: str, branch_suffix: str) -> tuple[str, list[ValidationMessage]]:
    mask = version_mask.strip()
    if not VERSION_MASK_PATTERN.fullmatch(mask):
        return mask, [
            ValidationMessage(
                "version",
                "Version должен содержать только маску `D-00.000.00-00`; постфикс ветки добавляется автоматически через `_`.",
            )
        ]
    return f"{mask}_{normalize_branch_suffix(branch_suffix)}", []


def discover_greenplum_releases(search_roots: list[Path]) -> list[Path]:
    found: list[Path] = []
    for root in search_roots:
        if not root.exists():
            continue
        for candidate in root.rglob("greenplum_releases"):
            if "@sigma.sbrf.ru" in str(candidate.parent) and candidate.is_dir():
                found.append(candidate)
    return sorted(set(found))


def validate_pxf_subscription(subscription: str) -> list[ValidationMessage]:
    value = subscription.strip()
    if "." not in value:
        return [ValidationMessage("subscription", "PXF subscription должен иметь формат `schema.table`.")]
    schema, table = value.split(".", 1)
    messages: list[ValidationMessage] = []
    if not schema:
        messages.append(ValidationMessage("subscription", "В PXF subscription отсутствует schema слева от точки."))
    elif not schema.startswith("prx_"):
        messages.append(ValidationMessage("subscription", "Schema в PXF subscription должна начинаться с `prx_`."))
    if not table:
        messages.append(ValidationMessage("subscription", "В PXF subscription отсутствует table справа от точки."))
    return messages


def validate_emails(raw_value: str) -> tuple[list[str], list[ValidationMessage], list[str]]:
    parts = [part.strip() for part in re.split(r"[;,]", raw_value) if part.strip()]
    if len(parts) == 1 and "@" not in parts[0]:
        suggestions = [f"{parts[0]}@{domain}" for domain in ALLOWED_EMAIL_DOMAINS]
        return suggestions, [ValidationMessage("mus_po_mail", "Указан логин без доменов. Подтвердите предложенные адреса.", "warning")], suggestions

    messages: list[ValidationMessage] = []
    domains = {email.rsplit("@", 1)[1] for email in parts if "@" in email}
    if len(parts) != 2:
        messages.append(ValidationMessage("mus_po_mail", "Должно быть ровно 2 email-адреса."))
    if set(ALLOWED_EMAIL_DOMAINS) != domains:
        messages.append(
            ValidationMessage("mus_po_mail", "Email-домены должны быть ровно `omega.sbrf.ru` и `sberbank.ru`.")
        )
    return parts, messages, []


def bump_version(version: str) -> str:
    match = re.match(r"^(?P<prefix>D-\d{2}\.\d{3}\.\d{2}-)(?P<patch>\d{2})(?P<suffix>.*)$", version)
    if not match:
        return version
    patch = int(match.group("patch")) + 1
    return f"{match.group('prefix')}{patch:02d}{match.group('suffix')}"


def existing_proxy_objects(repo_path: str, table_name: str) -> list[Path]:
    if not repo_path:
        return []
    root = Path(repo_path)
    if not root.exists():
        return []
    return sorted(path for path in root.rglob(f"*{table_name}*") if path.is_file())


def build_date_filter(column_name: str, operator: DateFilterOperator) -> str:
    column = ReservedNamePolicy.quote(column_name)
    if operator is DateFilterOperator.GTE_START:
        return f"{column}::date >= v_start_dt"
    if operator is DateFilterOperator.GT_START:
        return f"{column}::date > v_start_dt"
    if operator is DateFilterOperator.LTE_END:
        return f"{column}::date <= v_end_dt"
    if operator is DateFilterOperator.LT_END:
        return f"{column}::date < v_end_dt"
    return f"{column}::date between v_start_dt and v_end_dt"


def normalize_filters(
    load_mode: LoadMode,
    columns: tuple[ColumnSpec, ...],
    date_filter_column: str,
    date_filter_operator: DateFilterOperator,
    custom_filter: str | list[str] = "",
) -> tuple[tuple[FilterSpec, ...], list[ValidationMessage]]:
    messages: list[ValidationMessage] = []
    column_names = {column.name for column in columns}
    filters: list[FilterSpec] = []

    if date_filter_column:
        if date_filter_column not in column_names:
            messages.append(ValidationMessage("date_filter_column", "Атрибут date-фильтра должен быть из списка атрибутов."))
        else:
            filters.append(
                FilterSpec(
                    filter_type=FilterType.DATE,
                    column_name=date_filter_column,
                    operator=date_filter_operator,
                    expression=build_date_filter(date_filter_column, date_filter_operator),
                )
            )
    elif load_mode is LoadMode.INCREMENT:
        messages.append(ValidationMessage("date_filter_column", "Для increment обязателен date-фильтр."))

    custom_filters = [custom_filter] if isinstance(custom_filter, str) else custom_filter
    for custom_expression in custom_filters:
        if not custom_expression.strip():
            continue
        filters.append(
            FilterSpec(
                filter_type=FilterType.CUSTOM,
                custom_expression=custom_expression.strip(),
                expression=custom_expression.strip(),
            )
        )
    return tuple(filters), messages

