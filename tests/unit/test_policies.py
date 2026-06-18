from proxy_mart.domain.policies import NamingPolicy, ReservedNamePolicy, TypeMappingPolicy


def test_normalize_table_name_lowercases_and_cleans() -> None:
    assert NamingPolicy.normalize_table_name(" AO-4D28DD Test  ") == "ao_4d28dd_test"


def test_thread_name_is_uppercase_and_limited() -> None:
    thread_name = NamingPolicy.thread_name("ao_4d28dd_custom_field_option_alpha")
    assert thread_name == "AO4D28DDCUSTOMFIELDOPTIONALPHA"
    assert len(thread_name) <= 30


def test_workflow_name_matches_ctl_example_convention() -> None:
    names = NamingPolicy.object_names("ao_4d28dd_custom_field_option_alpha")

    assert names["workflow"] == "SSDWH_stg_ao_4d28dd_custom_field_option_alpha"


def test_reserved_names_are_quoted() -> None:
    assert ReservedNamePolicy.quote("key") == '"key"'
    assert ReservedNamePolicy.quote("business_id") == "business_id"


def test_hive_type_mapping_keeps_decimal_precision() -> None:
    assert TypeMappingPolicy.to_greenplum("decimal(19,4)") == "numeric(19,4)"
    assert TypeMappingPolicy.to_greenplum("string") == "text"

