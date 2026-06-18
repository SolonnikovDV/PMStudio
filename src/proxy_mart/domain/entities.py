from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class LoadMode(str, Enum):
    REPLACE_ALL = "replace_all"
    INCREMENT = "increment"


class ArtifactType(str, Enum):
    TABLE = "table"
    VIEW = "view"
    INSERT_BK9 = "insert_bk9"
    INSERT_REF_CTL = "insert_ref_ctl"
    FUNCTION = "function"
    CTL_YAML = "ctl_yaml"
    DEVOPS_JSON = "devops_json"
    DEVSECOPS_YML = "devsecops_yml"
    MASTER_CHANGELOG_XML = "master_changelog_xml"
    README_MD = "readme_md"
    RELEASE_NOTES_DB = "release_notes_db"


class WorkspaceMode(str, Enum):
    NORMAL = "normal"
    TESTING = "testing"


class FilterType(str, Enum):
    DATE = "date"
    CUSTOM = "custom"


class DateFilterOperator(str, Enum):
    GTE_START = "gte_start"
    GT_START = "gt_start"
    LTE_END = "lte_end"
    LT_END = "lt_end"
    BETWEEN = "between"


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    source_type: str
    gp_type: str | None = None
    is_date: bool = False
    cast_type: str | None = None


@dataclass(frozen=True)
class FilterSpec:
    filter_type: FilterType
    column_name: str = ""
    operator: DateFilterOperator | None = None
    custom_expression: str | None = None
    expression: str | None = None


@dataclass(frozen=True)
class WorkspaceSpec:
    mode: WorkspaceMode = WorkspaceMode.TESTING
    repo_path: str = ""
    target_subdir: str = "greenplum/scripts/_srv_scripts/changelog"
    branch_suffix: str = "proxy-mart"
    parent_branch: str = "CI08418162_source_stg"
    branch_name: str = ""


@dataclass(frozen=True)
class ReleaseSpec:
    version: str = "D-00.000.00-00_proxy-mart"
    developer: str = "developer"
    email_login: str = ""
    sm_name: str = "Расчет источников"
    mus_code: str = "00140048"
    mus_po_mail: str = 'dvsolonnikov@omega.sbrf.ru, dvsolonnikov@sberbank.ru'
    dev_label: str = ""
    dev_comment: str = ""
    s2t_send: str = "false"
    cron_expression: str = "0 2 * * 1-5"


@dataclass(frozen=True)
class ReleaseNoteRecord:
    dist_version: str
    dev_label: str
    dev_comment: str
    author: str
    created_at: str
    sm_name: str


@dataclass(frozen=True)
class ProxyMartSpec:
    table_name: str
    columns: tuple[ColumnSpec, ...]
    distribution_key: str
    load_mode: LoadMode = LoadMode.REPLACE_ALL
    pxf_server: str = "SMD_arnsdpsmd2_vd_rozn_ss_etl"
    subscription: str = ""
    external_prefix: str = "ssdwh_proxy"
    filters: tuple[FilterSpec, ...] = field(default_factory=tuple)
    release: ReleaseSpec = field(default_factory=ReleaseSpec)
    workspace: WorkspaceSpec = field(default_factory=WorkspaceSpec)


@dataclass(frozen=True)
class GeneratedArtifact:
    artifact_type: ArtifactType
    file_name: str
    relative_path: str
    content: str
    changeset_order: int | None = None
    editable: bool = True

