import platformdirs
from pathlib import Path
from pydantic import BaseModel, Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict, YamlConfigSettingsSource
import yaml


def get_config_path():
    appname = "omni_tagger"
    config_dir = Path(platformdirs.user_config_dir(appname))
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.yaml"


class HydrusConfig(BaseModel):
    endpoint: str = Field(r"http://localhost:45869",
                          description="HTTP Endpoint for Hydrus Web Service")
    api_key: str = Field(..., description="API key for Hydrus access service")
    tag_service: str = Field("Omni_tagged", description="Hydrus's Tag Service")


class AppSetting(BaseSettings):
    last_used_model: str = Field(
        "none", description="The last used model, used for auto-selecting the model in the next run")
    default_model: str = Field(
        "none", description="The default model to use when no last used model is found")
    general_threshold: float = Field(
        0.35, description="General threshold for accepting tags")
    character_threshold: float = Field(
        0.35, description="Threshold for accepting character tags")

    hydrus: HydrusConfig = Field(
        default_factory=HydrusConfig, description="Config of Hydrus Connection")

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
            yaml.dump(self.model_dump(), f,
                      default_flow_style=False, allow_unicode=True)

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
