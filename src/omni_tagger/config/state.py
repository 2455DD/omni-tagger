from importlib.metadata import PackageNotFoundError, metadata
import json
from pathlib import Path
from loguru import logger
import platformdirs
from dataclasses import asdict, dataclass, field
from typing import ClassVar


@dataclass
class QuestionaryState:
    """Class to save questionary state, such as the last selected model and variant."""
    last_selected_model: str = "none"
    last_selected_variant: str = "none"

    STATE_FILE_PATH: ClassVar[Path] = None

    def __post_init__(self):
        appname = "omni-tagger-tagger"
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
        self.STATE_FILE_PATH = platformdirs.user_state_path(appname,
                                                            appauthor=False,
                                                            ensure_exists=True) / "questionary_state.json"
        self.load_state()

    def load_state(self):
        if self.STATE_FILE_PATH.exists():
            try:
                with open(self.STATE_FILE_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.last_selected_model = data.get(
                        "last_selected_model", "none")
                    self.last_selected_variant = data.get(
                        "last_selected_variant", "none")
            except Exception as e:
                logger.error(f"Failed to load questionary state: {e}")
                # 如果加载失败，保持默认值
        else:
            # 如果文件不存在，保持默认值
            logger.warning(
                "No existing questionary state found. Starting with default values.")

    def save_state(self):
        try:
            with open(self.STATE_FILE_PATH, "w", encoding="utf-8") as f:
                json.dump({
                    "last_selected_model": self.last_selected_model,
                    "last_selected_variant": self.last_selected_variant
                }, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save questionary state: {e}")

    def asdict(self):
        return asdict(self)
