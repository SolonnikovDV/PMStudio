import json
from pathlib import Path

from proxy_mart.application.artifact_store import DEFAULT_TARGET_SUBDIR
from proxy_mart.application.validators import DEVOPS_CONSTANTS
from proxy_mart.domain.entities import ArtifactType, FilterType, GeneratedArtifact, LoadMode, ProxyMartSpec
from proxy_mart.domain.policies import ChangesetOrderPolicy, NamingPolicy, ProxyMartPolicy, ReservedNamePolicy


DEFAULT_SUBSCRIPTION = "database.table"


class ProxyMartGenerator:
    def render(self, raw_spec: ProxyMartSpec) -> list[GeneratedArtifact]:
        spec = ProxyMartPolicy.normalize(raw_spec)
        artifacts = [
            self._table(spec),
            self._view(spec),
            self._insert_bk9(spec),
            self._insert_ref_ctl(spec),
            self._function(spec),
            self._ctl_yaml(spec),
            self._devops_json(spec),
            self._devsecops_yml(spec),
        ]
        return artifacts

    def _artifact(self, artifact_type: ArtifactType, spec: ProxyMartSpec, content: str) -> GeneratedArtifact:
        file_name = NamingPolicy.file_names(spec.table_name)[artifact_type]
        target_subdir = self._artifact_target_subdir(artifact_type, spec)
        relative_path = file_name if target_subdir == "." else str(Path(target_subdir) / file_name)
        order = ChangesetOrderPolicy.order_for(artifact_type)
        if order is not None and not content.startswith("-- changeset_order="):
            content = f"-- changeset_order={order}\n\n{content}"
        return GeneratedArtifact(
            artifact_type=artifact_type,
            file_name=file_name,
            relative_path=relative_path,
            content=content.rstrip() + "\n",
            changeset_order=order,
            editable=artifact_type not in {ArtifactType.DEVOPS_JSON, ArtifactType.DEVSECOPS_YML},
        )

    def _artifact_target_subdir(self, artifact_type: ArtifactType, spec: ProxyMartSpec) -> str:
        if artifact_type in {ArtifactType.DEVOPS_JSON, ArtifactType.DEVSECOPS_YML}:
            return "."
        if artifact_type is ArtifactType.CTL_YAML:
            return "ctl"
        if ChangesetOrderPolicy.order_for(artifact_type) is not None:
            return self._sql_target_subdir(spec)
        return "."

    def _sql_target_subdir(self, spec: ProxyMartSpec) -> str:
        target_subdir = spec.workspace.target_subdir.strip() or DEFAULT_TARGET_SUBDIR
        mart_dir = NamingPolicy.normalize_table_name(spec.table_name)
        if target_subdir == ".":
            return mart_dir
        return str(Path(target_subdir) / mart_dir)

    def _column_definitions(self, spec: ProxyMartSpec, nullable: bool = False) -> str:
        suffix = " NULL" if nullable else ""
        rows = []
        for column in spec.columns:
            rows.append(f"    {ReservedNamePolicy.quote(column.name)} {column.gp_type}{suffix}")
        return ",\n".join(rows)

    def _column_names(self, spec: ProxyMartSpec, indent: str = "      ") -> str:
        return ",\n".join(f"{indent}{ReservedNamePolicy.quote(column.name)}" for column in spec.columns)

    def _select_columns(self, spec: ProxyMartSpec, indent: str = "      ") -> str:
        rows = []
        for column in spec.columns:
            source = ReservedNamePolicy.quote(column.name)
            if column.cast_type:
                source = f"{source}::{column.cast_type}"
            rows.append(f"{indent}{source}")
        return ",\n".join(rows)

    def _filter_clause(self, spec: ProxyMartSpec, indent: str = "      ") -> str:
        filters = [filter_spec.expression for filter_spec in spec.filters if filter_spec.expression]
        if not filters:
            return ""
        lines = [f"{indent}where 1 = 1"]
        lines.extend(f"{indent}  and {expression}" for expression in filters)
        return "\n" + "\n".join(lines)

    def _date_filter_expressions(self, spec: ProxyMartSpec) -> list[str]:
        return [
            filter_spec.expression
            for filter_spec in spec.filters
            if filter_spec.filter_type is FilterType.DATE and filter_spec.expression
        ]

    def _target_cleanup_statement(self, spec: ProxyMartSpec) -> str:
        if spec.load_mode is LoadMode.REPLACE_ALL:
            return """execute format($f$
      truncate table %I.%I;
      $f$,
      l_schema_name, l_stg_table_name
    );"""
        date_filters = self._date_filter_expressions(spec)
        if not date_filters:
            return """raise exception 'Increment mode requires Date filter column for target cleanup.';"""
        predicates = "\n".join(f"        and {expression}" for expression in date_filters)
        return f"""execute format($f$
      delete from %I.%I
      where 1 = 1
{predicates};
      $f$,
      l_schema_name, l_stg_table_name
    ) using v_start_dt, v_end_dt;"""

    def _subscription_environment_comments(self, subscription: str) -> tuple[str, str]:
        value = subscription.strip() or DEFAULT_SUBSCRIPTION
        if "ssuat" in value:
            uat_value = value
            prom_value = value.replace("ssuat", "ssetl")
        elif "ssetl" in value:
            prom_value = value
            uat_value = value.replace("ssetl", "ssuat")
        else:
            uat_value = f"prx_ssuat_releases_{value}"
            prom_value = f"prx_ssetl_releases_{value}"
        return uat_value, prom_value

    def _table(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        distribution_key = ReservedNamePolicy.quote(spec.distribution_key)
        content = f"""CREATE TABLE s_grnplm_vd_rozn_ss_stg.{names["target_table"]} (
{self._column_definitions(spec, nullable=True)}
)
WITH (
    appendonly=true,
    orientation=column,
    compresstype=zstd,
    compresslevel=5
)
DISTRIBUTED BY ({distribution_key});"""
        return self._artifact(ArtifactType.TABLE, spec, content)

    def _view(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        select_rows = ",\n".join(
            f"    {names['target_table']}.{ReservedNamePolicy.quote(column.name)}" for column in spec.columns
        )
        content = f"""CREATE OR REPLACE VIEW s_grnplm_vd_rozn_ss_stg.{names["view"]}
AS SELECT
{select_rows}
FROM s_grnplm_vd_rozn_ss_stg.{names["target_table"]};"""
        return self._artifact(ArtifactType.VIEW, spec, content)

    def _insert_bk9(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        content = f"""select s_grnplm_vd_rozn_ss_core.srv_update_etl_table_bk9scn(
      '{names["thread_name"]}',
      'stage',
      7,
      1,
      1,
      '''${{ETL_STATE_pxf_server}}''::varchar, ''${{ETL_STATE_subscription}}''::varchar, ''${{ETL_STATE_start_dt}}''::varchar, ''${{ETL_STATE_end_dt}}''::varchar, ''${{ETL_STATE_node}}''::varchar, [is_syntetic]::varchar, ''${{ETL_STATE_batch_size}}''::bigint',
      's_grnplm_vd_rozn_ss_stg',
      '{names["function"]}',
      true
    );
select s_grnplm_vd_rozn_ss_core.srv_update_etl_table_bk9scn(
      '{names["thread_name"]}',
      'stage',
      10,
      1,
      1,
      '''${{ETL_STATE_func_name}}''::varchar, [p_lookback_interval]::varchar, [p_alert_threshold]::varchar, [p_min_analyze_periods]::varchar, [p_duration_tolerance]::varchar, ''${{ETL_STATE_stg_table_name}}''::varchar',
      's_grnplm_vd_rozn_ss_core',
      'f_qd_aggr_ctl_run',
      true
    );
select s_grnplm_vd_rozn_ss_core.srv_update_etl_table_bk9scn(
      '{names["thread_name"]}',
      'stage',
      11,
      1,
      1,
      '[p_is_exception], [p_thread_name]',
      's_grnplm_vd_rozn_ss_core',
      'srv_check_func_status',
      true
    );"""
        return self._artifact(ArtifactType.INSERT_BK9, spec, content)

    def _insert_ref_ctl(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        subscription = spec.subscription or DEFAULT_SUBSCRIPTION
        content = f"""SELECT s_grnplm_vd_rozn_ss_stg.f_srv_create_ctl_vars_update_ref_ctl(
    '{names["thread_name"]}',
    '{names["workflow"]}',
    '{spec.pxf_server}',
    '{subscription}',
    '1900-01-01',
    'current_date - 1 day',
    'empty',
    '0',
    false
);"""
        return self._artifact(ArtifactType.INSERT_REF_CTL, spec, content)

    def _function(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        filter_clause = self._filter_clause(spec)
        cleanup_statement = self._target_cleanup_statement(spec)
        content = f"""CREATE OR REPLACE FUNCTION s_grnplm_vd_rozn_ss_stg.{names["function"]}(p_pxf_server character varying, p_subscription character varying, p_start_dt character varying, p_end_dt character varying, p_node character varying, is_syntetic character varying, batch_size bigint)
RETURNS boolean
LANGUAGE plpgsql
AS $function$
declare
  l_log s_grnplm_vd_rozn_ss_core.tp_log_instance;
  v_stage_step int := 0;
  l_schema_name constant varchar := 's_grnplm_vd_rozn_ss_stg';
  l_run_func_name constant varchar := '{names["function"]}';
  l_pre_download_table_name varchar := '{names["temp_table"]}';
  l_stg_table_name varchar := '{names["target_table"]}';
  v_ext_table_name varchar;
  is_ready bool := false;
  v_start_dt date;
  v_end_dt date;
  inserted_rows bigint := 0;
  fetched_rows bigint := 0;
begin
  -- Инициализация логирования
  l_log := s_grnplm_vd_rozn_ss_core.srv_create_log(l_run_func_name);

  v_start_dt := s_grnplm_vd_rozn_ss_core.f_srv_stg_proxy_parse_date_param(p_start_dt, 'start');
  v_end_dt := s_grnplm_vd_rozn_ss_core.f_srv_stg_proxy_parse_date_param(p_end_dt, 'end');
  raise notice 'Start date: %, End date: %', v_start_dt, v_end_dt;

  v_stage_step := v_stage_step + 1;
  l_log := s_grnplm_vd_rozn_ss_core.srv_add_log_entry(
      l_log,
      'v_start_dt='||v_start_dt||', v_end_dt=' || v_end_dt || ', p_pxf_server='||p_pxf_server||', p_subscription='||p_subscription,
      format('STEP-%s: START', v_stage_step)
  );

  raise notice 'DDL временной таблицы';
  execute format($f$
    drop table if exists %I.%I;
    create table %I.%I (
{self._column_definitions(spec)}
    )
    with (appendonly=true, orientation=column, compresstype=zstd, compresslevel=5)
    distributed by ({ReservedNamePolicy.quote(spec.distribution_key)});
    $f$, l_schema_name, l_pre_download_table_name, l_schema_name, l_pre_download_table_name);

  raise notice 'Создание внешней таблицы / выбор синтетики';
  if is_syntetic = 'false' then
    raise notice 'Параметр синтетики = %', is_syntetic;
    select s_grnplm_vd_rozn_ss_core.srv_create_external_table(
    $f$
{self._column_definitions(spec)}
    $f$,
      p_pxf_server,
      p_subscription,
      '{spec.external_prefix}'
    ) into v_ext_table_name;
  else
    raise notice 'Параметр синтетики = %', is_syntetic;
    v_ext_table_name := format('s_grnplm_vd_rozn_ss_stg.ext_synt_%s', split_part(p_subscription, '.', 2));
  end if;

  raise notice 'Вставка данных во временную таблицу % из % между датами % и %',
    l_pre_download_table_name, v_ext_table_name, v_start_dt, v_end_dt;
  execute format($f$
    insert into %I.%I (
{self._column_names(spec)}
    )
    select
{self._select_columns(spec)}
    from %s{filter_clause};
    $f$, l_schema_name, l_pre_download_table_name, v_ext_table_name)
  using v_start_dt, v_end_dt;

  get diagnostics fetched_rows := row_count;
  raise notice 'Download into %: % rows', l_pre_download_table_name, fetched_rows;
  l_log := s_grnplm_vd_rozn_ss_core.srv_add_log_entry(
      l_log,
      'Загружено в _temp_pre_download: '||fetched_rows,
      'INFO'
  );

  if fetched_rows > 0 then
    is_ready := true;
    -- Очистка целевой таблицы: replace_all очищает всё, increment — только выбранный Date filter window.
    {cleanup_statement}

    raise notice 'Вставка данных в постоянную таблицу %', l_stg_table_name;
    execute format($f$
      insert into %I.%I (
{self._column_names(spec)}
      )
      select
{self._select_columns(spec)}
      from %I.%I;
      $f$, l_schema_name, l_stg_table_name, l_schema_name, l_pre_download_table_name);

    get diagnostics inserted_rows := row_count;
    raise notice 'Inserted into %.%: %', l_schema_name, l_stg_table_name, inserted_rows;
  else
    raise exception 'No rows fetched from source % for dates % - %', v_ext_table_name, v_start_dt, v_end_dt;
  end if;

  execute format($f$ drop table if exists %I.%I; $f$, l_schema_name, l_pre_download_table_name);
  l_log := s_grnplm_vd_rozn_ss_core.srv_add_log_entry(
    l_log,
    'Download from source '||v_ext_table_name||', on dates v_start_dt='||v_start_dt||', v_end_dt=' || v_end_dt,
    format('STEP-%s: SUCCESS', v_stage_step)
  );
  l_log := s_grnplm_vd_rozn_ss_core.srv_save_log(l_log);
  perform s_grnplm_vd_rozn_ss_stg.f_srv_save_log_source_stat(
    l_run_func_name,
    p_subscription,
    is_ready,
    v_start_dt,
    v_end_dt,
    p_node,
    l_run_func_name,
    l_schema_name,
    l_stg_table_name,
    inserted_rows
  );
  return true;
exception
  when others then
    v_stage_step := 99;
    l_log := s_grnplm_vd_rozn_ss_core.srv_add_log_error(
        l_log,
        SQLSTATE,
        format('STEP-%s: ERROR: %s', v_stage_step, SQLERRM)
    );
    l_log := s_grnplm_vd_rozn_ss_core.srv_save_log(l_log);
    execute format($f$ drop table if exists %I.%I; $f$, l_schema_name, l_pre_download_table_name);
    insert into s_grnplm_vd_rozn_ss_core.srv_save_run_id
    values (l_log.run_id, l_run_func_name, 'ERROR', SQLSTATE||', '||SQLERRM);
    is_ready := false;
    perform s_grnplm_vd_rozn_ss_stg.f_srv_save_log_source_stat(
      l_run_func_name,
      p_subscription,
      is_ready,
      v_start_dt,
      v_end_dt,
      p_node,
      l_run_func_name,
      l_schema_name,
      l_stg_table_name,
      inserted_rows
    );
    return false;
end;
$function$;"""
        return self._artifact(ArtifactType.FUNCTION, spec, content)

    def _ctl_yaml(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        names = NamingPolicy.object_names(spec.table_name)
        rin = f"v_[s_grnplm_vd_rozn_ss_stg]_{names['thread_name']}_POSTGRESQL_LAKE"
        subscription = spec.subscription or DEFAULT_SUBSCRIPTION
        uat_subscription, prom_subscription = self._subscription_environment_comments(subscription)
        content = f"""workflows:
    - {names["workflow"]}:
        name: "{names["workflow"]}"
        category: "SSDWH"
        profile: "{{{{ CTL_PROFILE_NAME }}}}"
        singleLoading: true
        orchestrator: "ETL"
        schedule:
            type: "on-schedule"
        schedule_params:
            cron:
                expression: "{spec.release.cron_expression}"
                active: true
        params:
            - param:
                name: "APP_ID"
                prior_value: "SSDWH-SVD-CI06489728-202404151244554450"
            - param:
                name: "rin"
                prior_value: "{rin}"
            - param:
                name: "p_pruning_tb_cd"
                prior_value: "{{{{ p_pruning_tb_cd }}}}"
            - param:
                name: "is_syntetic"
                prior_value: "false"
            - param:
                name: "p_thread_name"
                prior_value: "{names["thread_name"]}"
            - param:
                name: "p_is_exception"
                prior_value: "true"
            - param:
                name: "p_lookback_interval"
                prior_value: "6 month"
            - param:
                name: "p_alert_threshold"
                prior_value: "5.0"
            - param:
                name: "p_min_analyze_periods"
                prior_value: "3"
            - param:
                name: "p_duration_tolerance"
                prior_value: "0.05"
# UAT: {uat_subscription}
# PROM: {prom_subscription}
"""
        return self._artifact(ArtifactType.CTL_YAML, spec, content)

    def _devops_json(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        payload = {
            "block": "rb",
            "datamart_group": "SSDWH",
            "datamart_name": "SSDWH",
            "emails": "",
            "hashGitCommit": "",
            "gitBrach": "",
            "gitRepo": "ssh://git@stash.delta.sbrf.ru:7999/SSMLP/greenplum_releases.git",
            "nexus3_group_id": DEVOPS_CONSTANTS["nexus3_group_id"],
            "nexus3_artifact_id": DEVOPS_CONSTANTS["nexus3_artifact_id"],
            "sast_conf": "devsecops.yml",
            "sq_binary_folder": "",
            "sq_options": "-Dsonar.plsql.file.suffixes=.pks,.pkb",
            "sq_pr_key": DEVOPS_CONSTANTS["sq_pr_key"],
            "sq_pr_name": DEVOPS_CONSTANTS["sq_pr_name"],
            "sq_scan_folder": "greenplum",
            "s2t_send": spec.release.s2t_send,
            "version": spec.release.version,
        }
        return self._artifact(ArtifactType.DEVOPS_JSON, spec, json.dumps(payload, indent=2, ensure_ascii=False))

    def _devsecops_yml(self, spec: ProxyMartSpec) -> GeneratedArtifact:
        content = f"""### Настройки DevSecOps ###
### Общая информация о команде ###
team:
  - {{
    # код команды в МУСе
    mus_code: "{spec.release.mus_code}",
    # название команды в МУСе
    mus_name: "Хранилище данных",
    # почтовый адрес Product Owner в МУСе для уведомлений с результатами сканирования. Возможно указание нескольких email через ;
    mus_po_mail: "{spec.release.mus_po_mail}"
  }}

### Общая информация о приложении ###
app:
  # конфигурационный элемент КЭ приложения / модуля ПО в Service Manager
  sm_id: "08418162"
  # название КЭ приложения / модуля ПО в Service Manager
  sm_name: "{spec.release.sm_name}"
### Настройки SAST Checkmarx ###
sast_cx:
  # сredentials id в Jenkins для учетной записи Checkmarx одной команды, под которой будет проводиться сканирование
  creds_id: "SSDWH_CheckMarx"
  # проектная область в JIRA для заведения и синхронизации дефектов
  jira_area: "SSDWH"
  # маски файлов и директорий для включения (**/*) в скан и исключения (!**/*) из скана. Пример: "!**/utils/**/*.xml" - исключение всех xml файлов в папке utils
  masks: "!**/*.py, !**/*.db"
  # id профиля сканирования, по умолчанию 36. 14 - для мобильного приложения. 100003 - Smoke
  preset_id: "36"
  # макс время ожидания статуса QG в минутах
  wait_qg: "-1"
  ###
"""
        return self._artifact(ArtifactType.DEVSECOPS_YML, spec, content)

