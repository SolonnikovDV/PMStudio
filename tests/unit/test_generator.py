from proxy_mart.application.generator import ProxyMartGenerator
from proxy_mart.domain.entities import (
    ArtifactType,
    ColumnSpec,
    DateFilterOperator,
    FilterSpec,
    FilterType,
    LoadMode,
    ProxyMartSpec,
    ReleaseSpec,
    WorkspaceSpec,
)


def test_generator_returns_core_proxy_mart_artifacts() -> None:
    spec = ProxyMartSpec(
        table_name="ao_4d28dd_custom_field_alpha",
        columns=(
            ColumnSpec(name="id", source_type="string"),
            ColumnSpec(name="key", source_type="string"),
            ColumnSpec(name="owner", source_type="string"),
        ),
        distribution_key="id",
    )

    artifacts = ProxyMartGenerator().render(spec)
    artifact_types = {artifact.artifact_type for artifact in artifacts}

    assert ArtifactType.TABLE in artifact_types
    assert ArtifactType.VIEW in artifact_types
    assert ArtifactType.FUNCTION in artifact_types
    assert ArtifactType.INSERT_BK9 in artifact_types
    assert ArtifactType.INSERT_REF_CTL in artifact_types
    assert ArtifactType.CTL_YAML in artifact_types


def test_generated_artifacts_include_target_relative_path() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    function = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.FUNCTION
    )

    assert (
        function.relative_path
        == "greenplum/scripts/_srv_scripts/changelog/issue_status/f_stg_proxy_mart_issue_status.sql"
    )


def test_generated_sql_artifacts_use_mart_directory_for_workspace_root_target() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        workspace=WorkspaceSpec(target_subdir="."),
    )

    function = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.FUNCTION
    )

    assert function.relative_path == "issue_status/f_stg_proxy_mart_issue_status.sql"


def test_generated_artifacts_route_ctl_and_config_files_to_project_locations() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    artifacts = {artifact.artifact_type: artifact for artifact in ProxyMartGenerator().render(spec)}

    assert artifacts[ArtifactType.CTL_YAML].relative_path == "ctl/ctl_stg_issue_status.yaml"
    assert artifacts[ArtifactType.DEVOPS_JSON].relative_path == "devops.json"
    assert artifacts[ArtifactType.DEVSECOPS_YML].file_name == "devsecops.yaml"
    assert artifacts[ArtifactType.DEVSECOPS_YML].relative_path == "devsecops.yaml"


def test_sql_artifacts_start_with_changeset_order() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    artifacts = ProxyMartGenerator().render(spec)
    sql_artifacts = [artifact for artifact in artifacts if artifact.file_name.endswith(".sql")]

    assert sql_artifacts
    assert all(artifact.content.startswith("-- changeset_order=") for artifact in sql_artifacts)


def test_reserved_columns_are_quoted_in_table() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="key", source_type="string"),),
        distribution_key="key",
    )

    table = next(artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.TABLE)

    assert '"key" text NULL' in table.content
    assert 'DISTRIBUTED BY ("key")' in table.content


def test_function_renders_explicit_where_filter_block() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="created_on", source_type="timestamp"),),
        distribution_key="created_on",
        filters=(
            FilterSpec(
                filter_type=FilterType.DATE,
                column_name="created_on",
                operator=DateFilterOperator.BETWEEN,
                expression="created_on::date between v_start_dt and v_end_dt",
            ),
        ),
    )

    function = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.FUNCTION
    )

    assert "where 1 = 1" in function.content
    assert "and created_on::date between v_start_dt and v_end_dt" in function.content


def test_increment_function_deletes_target_by_date_filter_window() -> None:
    spec = ProxyMartSpec(
        table_name="test_mart_table",
        columns=(ColumnSpec(name="created_on", source_type="timestamp"),),
        distribution_key="created_on",
        load_mode=LoadMode.INCREMENT,
        filters=(
            FilterSpec(
                filter_type=FilterType.DATE,
                column_name="created_on",
                operator=DateFilterOperator.BETWEEN,
                expression="created_on::date between v_start_dt and v_end_dt",
            ),
        ),
    )

    function = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.FUNCTION
    )

    assert "delete from %I.%I" in function.content
    assert "and created_on::date between v_start_dt and v_end_dt;" in function.content
    assert ") using v_start_dt, v_end_dt;" in function.content
    assert "delete from %I.%I where 1 = 1;" not in function.content


def test_function_contains_logging_exception_and_source_stat_blocks() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    function = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.FUNCTION
    )

    assert "l_log s_grnplm_vd_rozn_ss_core.tp_log_instance" in function.content
    assert "srv_create_log(l_run_func_name)" in function.content
    assert "srv_add_log_entry" in function.content
    assert "srv_add_log_error" in function.content
    assert "srv_save_run_id" in function.content
    assert "f_srv_save_log_source_stat" in function.content


def test_ctl_yaml_uses_release_cron_expression() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        release=ReleaseSpec(cron_expression="15 3 * * 1-5"),
    )

    ctl = next(artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.CTL_YAML)

    assert 'expression: "15 3 * * 1-5"' in ctl.content


def test_ctl_yaml_matches_required_flow_params() -> None:
    spec = ProxyMartSpec(
        table_name="ao_4d28dd_custom_field_option_alpha",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        subscription="jira_internal_jira_alpha_public.ao_4d28dd_custom_field_option",
    )

    ctl = next(artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.CTL_YAML)

    assert "- SSDWH_stg_ao_4d28dd_custom_field_option_alpha:" in ctl.content
    assert 'name: "APP_ID"' in ctl.content
    assert 'prior_value: "SSDWH-SVD-CI06489728-202404151244554450"' in ctl.content
    assert 'name: "rin"' in ctl.content
    assert 'prior_value: "v_[s_grnplm_vd_rozn_ss_stg]_AO4D28DDCUSTOMFIELDOPTIONALPHA_POSTGRESQL_LAKE"' in ctl.content
    assert 'name: "p_pruning_tb_cd"' in ctl.content
    assert 'prior_value: "{{ p_pruning_tb_cd }}"' in ctl.content
    assert 'name: "p_is_exception"' in ctl.content
    assert 'name: "p_lookback_interval"' in ctl.content
    assert 'name: "p_alert_threshold"' in ctl.content
    assert 'name: "p_min_analyze_periods"' in ctl.content
    assert 'name: "p_duration_tolerance"' in ctl.content
    assert "# UAT:" in ctl.content
    assert "# PROM:" in ctl.content
    assert "# UAT:\n# PROM:" not in ctl.content
    assert "# UAT: prx_ssuat_releases_jira_internal_jira_alpha_public.ao_4d28dd_custom_field_option" in ctl.content
    assert "# PROM: prx_ssetl_releases_jira_internal_jira_alpha_public.ao_4d28dd_custom_field_option" in ctl.content


def test_ctl_yaml_derives_uat_and_prom_from_subscription_environment() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        subscription="prx_ssuat_releases_database.issue_status",
    )

    ctl = next(artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.CTL_YAML)

    assert "# UAT: prx_ssuat_releases_database.issue_status" in ctl.content
    assert "# PROM: prx_ssetl_releases_database.issue_status" in ctl.content


def test_ctl_yaml_derives_prom_and_uat_from_prom_subscription() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
        subscription="prx_ssetl_releases_database.issue_status",
    )

    ctl = next(artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.CTL_YAML)

    assert "# UAT: prx_ssuat_releases_database.issue_status" in ctl.content
    assert "# PROM: prx_ssetl_releases_database.issue_status" in ctl.content


def test_devops_json_contains_proxy_constants() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    devops = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.DEVOPS_JSON
    )

    assert '"nexus3_artifact_id": "CI08418162"' in devops.content
    assert '"sq_pr_key": "sqCI08418162_source_stg"' in devops.content


def test_devsecops_yml_preserves_comments_and_constant_sm_id() -> None:
    spec = ProxyMartSpec(
        table_name="issue_status",
        columns=(ColumnSpec(name="id", source_type="string"),),
        distribution_key="id",
    )

    devsecops = next(
        artifact for artifact in ProxyMartGenerator().render(spec) if artifact.artifact_type is ArtifactType.DEVSECOPS_YML
    )

    assert "### Настройки DevSecOps ###" in devsecops.content
    assert "# конфигурационный элемент КЭ приложения / модуля ПО в Service Manager" in devsecops.content
    assert 'sm_id: "08418162"' in devsecops.content
    assert 'sm_id: ""' not in devsecops.content
    assert "# маски файлов и директорий для включения" in devsecops.content

