from proxy_mart.application.ui_defaults import (
    DEFAULT_BRANCH_SUFFIX,
    DEFAULT_CRON_EXPRESSION,
    DEFAULT_DEV_COMMENT,
    DEFAULT_DEV_LABEL,
    DEFAULT_DEVELOPER,
    DEFAULT_SUBSCRIPTION,
    UI_DEFAULTS,
    build_ui_defaults,
    table_name_from_subscription,
)
from proxy_mart.application.validators import build_branch_name, build_release_version


def test_table_name_from_subscription_uses_table_part() -> None:
    assert table_name_from_subscription("prx_subname_schema.table_name") == "table_name"
    assert table_name_from_subscription("schema.only") == "only"


def test_ui_defaults_match_phase_a_requirements() -> None:
    defaults = build_ui_defaults()

    assert defaults.branch_suffix == "proxy_mart_"
    assert defaults.subscription == DEFAULT_SUBSCRIPTION == "prx_subname_schema.table_name"
    assert defaults.version == "D-00.000.00-00"
    assert defaults.developer == DEFAULT_DEVELOPER == "Solonnikov-DV"
    assert defaults.dev_label == DEFAULT_DEV_LABEL == "any_text"
    assert defaults.dev_comment == DEFAULT_DEV_COMMENT == "any_text"
    assert defaults.cron_expression == DEFAULT_CRON_EXPRESSION == "0 1 * * 1-5"
    assert defaults.external_prefix == "ssdwh_proxy"
    assert defaults.table_name == "table_name"
    assert defaults.branch_name == build_branch_name(DEFAULT_BRANCH_SUFFIX)
    assert defaults.release_version == build_release_version("D-00.000.00-00", DEFAULT_BRANCH_SUFFIX)[0]


def test_ui_defaults_singleton_is_prebuilt() -> None:
    assert UI_DEFAULTS.as_dict()["mus_po_mail"] == "dvsolonnikov@omega.sbrf.ru, dvsolonnikov@sberbank.ru"
