from importlib.metadata import PackageNotFoundError, metadata
from pathlib import Path

import platformdirs
import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict, YamlConfigSettingsSource

appname = "omni-anime-tagger"
try:
    # 注意：这里用的是 pyproject.toml 里的 project.name
    _metadata = metadata("omni-anime-tagger")
    appname = _metadata.get("Name", appname)
    author = _metadata.get("Author", "cannedfish")
    version = _metadata.get("omni-anime-tagger", "unknown")

except PackageNotFoundError:
    # 如果包没被安装（比如直接从源码目录运行），会抛出此异常
    author = "cannedfish"
    version = "unknown"


def get_config_path():
    config_dir = Path(
        platformdirs.user_config_dir(
            appname,
            appauthor=False,
            ensure_exists=True,
        )
    )
    return config_dir / "config.yaml"


class HydrusConfig(BaseModel):
    endpoint: str = Field(
        "http://localhost:45869", description="HTTP Endpoint for Hydrus Web Service"
    )
    api_key: str = Field("", description="API key for Hydrus access service")
    tag_service: str = Field("Omni_tagged", description="Hydrus's Tag Service")


class AppSetting(BaseSettings):
    general_threshold: float = Field(
        0.35, description="General threshold for accepting tags"
    )
    character_threshold: float = Field(
        0.35, description="Threshold for accepting character tags"
    )
    custom_model_dir: Path = Field(
        platformdirs.user_data_path(appname, False, ensure_exists=True)
        / "custom_models",
        description="Directory to store custom models",
    )

    rename_template: str =Field(
        "$rating: $"
    )
    hydrus: HydrusConfig = Field(
        default=HydrusConfig(
            api_key="", endpoint="http://localhost:45869", tag_service="Omni_tagged"
        ),
        description="Config of Hydrus Connection",
    )

    model_config = SettingsConfigDict(
        yaml_file=get_config_path(),
        env_prefix="APP_",
        case_sensitive=False,
        extra="ignore",
    )


    def save(self):
        config_path = get_config_path()
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w") as f:
            yaml.dump(
                self.model_dump(), f, default_flow_style=False, allow_unicode=True
            )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
            YamlConfigSettingsSource(settings_cls),
        )
