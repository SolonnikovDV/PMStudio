from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "PMStudio"
    data_dir: Path = Path.home() / ".proxy_mart_ui"
    default_schema: str = "s_grnplm_vd_rozn_ss_stg"
    core_schema: str = "s_grnplm_vd_rozn_ss_core"
    default_external_prefix: str = "ssdwh_proxy"


@lru_cache
def get_settings() -> Settings:
    return Settings()

