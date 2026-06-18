from __future__ import annotations

import re
from dataclasses import replace

from proxy_mart.domain.entities import ArtifactType, ColumnSpec, ProxyMartSpec


class ReservedNamePolicy:
    """Keeps SQL identifiers safe for generated Greenplum code."""

    RESERVED_NAMES = {
        "all",
        "analyse",
        "analyze",
        "and",
        "any",
        "array",
        "as",
        "asc",
        "between",
        "both",
        "case",
        "cast",
        "check",
        "column",
        "constraint",
        "create",
        "current_date",
        "current_time",
        "current_timestamp",
        "default",
        "delete",
        "desc",
        "distinct",
        "else",
        "end",
        "false",
        "for",
        "foreign",
        "from",
        "grant",
        "group",
        "having",
        "in",
        "insert",
        "intersect",
        "into",
        "is",
        "join",
        "key",
        "leading",
        "limit",
        "localtime",
        "localtimestamp",
        "name",
        "not",
        "null",
        "offset",
        "on",
        "or",
        "order",
        "owner",
        "placing",
        "primary",
        "references",
        "returning",
        "select",
        "session_user",
        "some",
        "table",
        "then",
        "to",
        "trailing",
        "true",
        "union",
        "unique",
        "user",
        "using",
        "variadic",
        "when",
        "where",
        "window",
        "with",
    }

    @classmethod
    def quote(cls, identifier: str) -> str:
        normalized = identifier.strip().lower()
        if normalized in cls.RESERVED_NAMES or not re.fullmatch(r"[a-z_][a-z0-9_]*", normalized):
            return f'"{normalized}"'
        return normalized


class TypeMappingPolicy:
    HIVE_TO_GP = {
        "string": "text",
        "varchar": "text",
        "char": "text",
        "boolean": "bool",
        "bool": "bool",
        "tinyint": "int2",
        "smallint": "int2",
        "int": "int4",
        "integer": "int4",
        "bigint": "int8",
        "float": "float4",
        "double": "float8",
        "decimal": "numeric",
        "date": "date",
        "timestamp": "timestamp",
        "binary": "bytea",
    }

    @classmethod
    def to_greenplum(cls, source_type: str) -> str:
        base_type = source_type.strip().lower()
        if base_type.startswith("decimal("):
            return base_type.replace("decimal", "numeric", 1)
        return cls.HIVE_TO_GP.get(base_type, "text")

    @classmethod
    def normalize_column(cls, column: ColumnSpec) -> ColumnSpec:
        if column.gp_type:
            return column
        return replace(column, gp_type=cls.to_greenplum(column.source_type))


class NamingPolicy:
    MAX_THREAD_NAME_LENGTH = 30

    @staticmethod
    def normalize_table_name(table_name: str) -> str:
        normalized = re.sub(r"\W+", "_", table_name.strip(), flags=re.ASCII).strip("_").lower()
        normalized = re.sub(r"_+", "_", normalized)
        if not normalized:
            raise ValueError("Table name is required")
        return normalized

    @classmethod
    def thread_name(cls, table_name: str) -> str:
        candidate = re.sub(r"[^A-Za-z0-9]+", "", table_name).upper()
        if len(candidate) <= cls.MAX_THREAD_NAME_LENGTH:
            return candidate
        return candidate[: cls.MAX_THREAD_NAME_LENGTH]

    @classmethod
    def object_names(cls, table_name: str) -> dict[str, str]:
        normalized = cls.normalize_table_name(table_name)
        return {
            "table_name": normalized,
            "function": f"f_stg_proxy_mart_{normalized}",
            "target_table": f"t_stg_{normalized}",
            "view": f"v_stg_{normalized}",
            "workflow": f"SSDWH_stg_{normalized}",
            "thread_name": cls.thread_name(normalized),
            "temp_table": f"_temp_pre_download_{normalized}",
        }

    @classmethod
    def file_names(cls, table_name: str) -> dict[ArtifactType, str]:
        names = cls.object_names(table_name)
        normalized = names["table_name"]
        return {
            ArtifactType.TABLE: f"t_stg_{normalized}.sql",
            ArtifactType.VIEW: f"v_stg_{normalized}.sql",
            ArtifactType.INSERT_BK9: f"insert_etl_table_bk9scn_{normalized}.sql",
            ArtifactType.INSERT_REF_CTL: f"insert_into_ref_ctl_source_params_{normalized}.sql",
            ArtifactType.FUNCTION: f"f_stg_proxy_mart_{normalized}.sql",
            ArtifactType.CTL_YAML: f"ctl_stg_{normalized}.yaml",
            ArtifactType.DEVOPS_JSON: "devops.json",
            ArtifactType.DEVSECOPS_YML: "devsecops.yaml",
        }


class ChangesetOrderPolicy:
    """Canonical deployment order for SQL artifacts.

    TODO.md defines the proxy-mart specific order. Legacy examples contain other
    values, so the generator keeps this as the current source of truth.
    """

    ORDER = {
        ArtifactType.TABLE: 1,
        ArtifactType.VIEW: 2,
        ArtifactType.INSERT_BK9: 3,
        ArtifactType.INSERT_REF_CTL: 4,
        ArtifactType.FUNCTION: 5,
    }

    @classmethod
    def order_for(cls, artifact_type: ArtifactType) -> int | None:
        return cls.ORDER.get(artifact_type)


class ProxyMartPolicy:
    @staticmethod
    def normalize(spec: ProxyMartSpec) -> ProxyMartSpec:
        normalized_columns = tuple(TypeMappingPolicy.normalize_column(column) for column in spec.columns)
        return replace(spec, table_name=NamingPolicy.normalize_table_name(spec.table_name), columns=normalized_columns)

