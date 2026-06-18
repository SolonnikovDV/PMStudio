from __future__ import annotations

from dataclasses import dataclass

from proxy_mart.application.artifact_store import DEFAULT_TARGET_SUBDIR
from proxy_mart.application.validators import (
    DEFAULT_MUS_PO_MAIL,
    build_branch_name,
    build_release_version,
)


DEFAULT_BRANCH_SUFFIX = "proxy_mart_"
DEFAULT_SUBSCRIPTION = "prx_subname_schema.table_name"
DEFAULT_VERSION_MASK = "D-00.000.00-00"
DEFAULT_DEVELOPER = "Solonnikov-DV"
DEFAULT_DEV_LABEL = "any_text"
DEFAULT_DEV_COMMENT = "any_text"
DEFAULT_CRON_EXPRESSION = "0 1 * * 1-5"
DEFAULT_EXTERNAL_PREFIX = "ssdwh_proxy"
NORMALIZED_BRANCH_SUFFIX_FALLBACK = "proxy_mart"


def table_name_from_subscription(subscription: str) -> str:
    value = subscription.strip()
    if not value:
        return "table_name"
    if "." not in value:
        return value
    table_name = value.rsplit(".", 1)[-1].strip()
    return table_name or "table_name"


@dataclass(frozen=True)
class UiDefaults:
    branch_suffix: str
    branch_name: str
    subscription: str
    table_name: str
    version: str
    release_version: str
    developer: str
    dev_label: str
    dev_comment: str
    cron_expression: str
    mus_po_mail: str
    external_prefix: str
    target_subdir: str

    def as_dict(self) -> dict[str, str]:
        return {
            "branch_suffix": self.branch_suffix,
            "branch_name": self.branch_name,
            "subscription": self.subscription,
            "table_name": self.table_name,
            "version": self.version,
            "release_version": self.release_version,
            "developer": self.developer,
            "dev_label": self.dev_label,
            "dev_comment": self.dev_comment,
            "cron_expression": self.cron_expression,
            "mus_po_mail": self.mus_po_mail,
            "external_prefix": self.external_prefix,
            "target_subdir": self.target_subdir,
        }


def build_ui_defaults() -> UiDefaults:
    branch_name = build_branch_name(DEFAULT_BRANCH_SUFFIX)
    release_version, _ = build_release_version(DEFAULT_VERSION_MASK, DEFAULT_BRANCH_SUFFIX)
    return UiDefaults(
        branch_suffix=DEFAULT_BRANCH_SUFFIX,
        branch_name=branch_name,
        subscription=DEFAULT_SUBSCRIPTION,
        table_name=table_name_from_subscription(DEFAULT_SUBSCRIPTION),
        version=DEFAULT_VERSION_MASK,
        release_version=release_version,
        developer=DEFAULT_DEVELOPER,
        dev_label=DEFAULT_DEV_LABEL,
        dev_comment=DEFAULT_DEV_COMMENT,
        cron_expression=DEFAULT_CRON_EXPRESSION,
        mus_po_mail=DEFAULT_MUS_PO_MAIL,
        external_prefix=DEFAULT_EXTERNAL_PREFIX,
        target_subdir=DEFAULT_TARGET_SUBDIR,
    )


UI_DEFAULTS = build_ui_defaults()
