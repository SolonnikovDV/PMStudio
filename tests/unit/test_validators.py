from pathlib import Path

from proxy_mart.application.validators import (
    AttributeParser,
    build_branch_name,
    build_release_version,
    bump_version,
    discover_greenplum_releases,
    normalize_filters,
    validate_emails,
    validate_pxf_subscription,
)
from proxy_mart.domain.entities import ColumnSpec, DateFilterOperator, LoadMode


def test_attribute_parser_accepts_sql_like_lines() -> None:
    result = AttributeParser.parse('id string,\n"key" string\ncreated_on timestamp date')

    assert result.ok
    assert [column.name for column in result.columns] == ["id", "key", "created_on"]
    assert result.columns[2].is_date is True


def test_attribute_parser_rejects_legacy_comma_format() -> None:
    result = AttributeParser.parse("id,string")

    assert not result.ok
    assert "Используйте: `name type`" in result.messages[0].message


def test_attribute_parser_rejects_unknown_hive_type() -> None:
    result = AttributeParser.parse("id weirdtype")

    assert not result.ok
    assert "неизвестный Hive-тип" in result.messages[0].message


def test_branch_name_builder_uses_parent_branch() -> None:
    assert build_branch_name("Add Proxy!") == "CI08418162_source_stg_add-proxy"


def test_discover_greenplum_releases_requires_sigma_parent(tmp_path: Path) -> None:
    valid = tmp_path / "user@sigma.sbrf.ru" / "greenplum_releases"
    invalid = tmp_path / "plain" / "greenplum_releases"
    valid.mkdir(parents=True)
    invalid.mkdir(parents=True)

    assert discover_greenplum_releases([tmp_path]) == [valid]


def test_pxf_subscription_validation() -> None:
    assert validate_pxf_subscription("prx_schema.any_table") == []
    assert validate_pxf_subscription("schema.table")[0].field == "subscription"


def test_email_validator_suggests_domains_for_login() -> None:
    emails, messages, suggestions = validate_emails("dvsolonnikov")

    assert emails == suggestions
    assert len(suggestions) == 2
    assert messages[0].severity == "warning"


def test_version_bump_increments_last_mask_part() -> None:
    assert bump_version("D-00.000.00-00") == "D-00.000.00-01"


def test_release_version_appends_normalized_branch_suffix() -> None:
    version, messages = build_release_version("D-00.000.00-00", "Proxy Mart!")

    assert not messages
    assert version == "D-00.000.00-00_proxy-mart"


def test_release_version_rejects_suffix_inside_version_mask() -> None:
    version, messages = build_release_version("D-00.000.00-00-proxy-mart", "proxy-mart")

    assert version == "D-00.000.00-00-proxy-mart"
    assert messages[0].field == "version"
    assert "только маску" in messages[0].message


def test_increment_requires_date_filter() -> None:
    filters, messages = normalize_filters(
        LoadMode.INCREMENT,
        (ColumnSpec(name="created_on", source_type="timestamp"),),
        "",
        DateFilterOperator.BETWEEN,
    )

    assert filters == ()
    assert messages[0].field == "date_filter_column"


def test_date_filter_builds_between_expression() -> None:
    filters, messages = normalize_filters(
        LoadMode.INCREMENT,
        (ColumnSpec(name="created_on", source_type="timestamp"),),
        "created_on",
        DateFilterOperator.BETWEEN,
    )

    assert not messages
    assert filters[0].expression == "created_on::date between v_start_dt and v_end_dt"


def test_normalize_filters_accepts_multiple_custom_expressions() -> None:
    filters, messages = normalize_filters(
        LoadMode.REPLACE_ALL,
        (ColumnSpec(name="id", source_type="string"),),
        "",
        DateFilterOperator.BETWEEN,
        ["id is not null", "status = 'A'"],
    )

    assert not messages
    assert [filter_spec.expression for filter_spec in filters] == ["id is not null", "status = 'A'"]

