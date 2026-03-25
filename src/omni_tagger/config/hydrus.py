import platformdirs
from pathlib import Path
from pydantic import BaseModel, Field, ValidationError
import yaml
import questionary


def get_config_path():
    appname = "omni_tagger"
    config_dir = Path(platformdirs.user_config_dir(appname))
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.yaml"


class HydrusConfig(BaseModel):
    endpoint: str = Field(...,
                          description="HTTP Endpoint for Hydrus Web Service")
    api_key: str = Field(..., description="API key for Hydrus access service")
    tag_service: str = Field(..., description="Hydrus's Tag Service")


def interactive_config(existing: dict = None) -> dict:
    existing = existing or {}
    api_key = questionary.password(
        "API Key:",
        default=existing.get("api_key", "")
    ).ask()
    endpoint = questionary.text(
        "Hydrus Endpoint:",
        default=existing.get("endpoint", "")
    ).ask()
    tag_service_name = questionary.text(
        "Hydrus Tag Service Name:",
        default=existing.get("tag_service", "")
    ).ask()
    return {"api_key": api_key, "endpoint": endpoint, "tag_service": tag_service_name}


def load_config_from_file(config_path: Path) -> HydrusConfig:
    """从 YAML 文件加载并返回 Pydantic 模型实例"""
    if config_path.exists():
        with open(config_path) as f:
            data = yaml.safe_load(f) or {}
    else:
        data = {}
    # 使用 Pydantic 进行验证
    try:
        return HydrusConfig(**data)
    except ValidationError as e:
        # 如果配置无效，可以选择交互式修复或提示用户
        print("Invalid configuration:", e)
        raise


def save_config_to_file(config_path: Path, data: dict):
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w") as f:
        yaml.dump(data, f)


def get_config() -> HydrusConfig:
    try:
        config_path = get_config_path()
        # 尝试加载现有配置
        config = load_config_from_file(config_path)
    except (FileNotFoundError, ValidationError):
        # 文件不存在或配置无效，进行交互式设置
        print("Configuration not found or invalid. Let's set it up.")
        user_data = interactive_config()
        # 验证用户输入
        config = HydrusConfig(**user_data)
        # 保存到文件
        save_config_to_file(config_path, config.model_dump())
        print(f"Configuration saved to {config_path}")
    return config
