import os
import pandas as pd
import numpy as np
import re
import yaml

import typer
from typing import Any, Tuple, Dict
from PIL import Image
from pathlib import Path
from loguru import logger

from . import dbimutils
from .onnx_helper import OnnxHelper

tag_escape_pattern = re.compile(r'([\\()])')
use_cpu = True

if use_cpu:
    tf_device_name = '/cpu:0'
else:
    tf_device_name = '/gpu:0'


class TaggerModel:
    REGISTRY: dict[str, dict[str, Any]] = {}

    def __init__(self,
                 model_name: str):
        if model_name not in self.REGISTRY:
            raise ValueError(f"Model {model_name} not found in registry.")
        self.model_name = model_name
        self.model_info = self.REGISTRY[model_name]

        self.is_rating: bool = self.model_info.get("is_rating", False)
        self.num_rating: int = self.model_info.get("num_rating", 0)

        # TODO: Load the Model

        # TODO: Load the Preprocessor Chain

        # TODO: Prepare tag candidates and

    def tag(self, 
            image: Image,
            enable_auto_namespace:bool=False,) -> Tuple[
        Dict[str, float],  # rating confidents
        Dict[str, float]  # tag confidents
    ]:
        pass

    @classmethod
    def BUILD_REGISTRY(cls):
        """Build the model registry by scanning the `models` directory."""

        model_root_path = Path(typer.get_app_dir("omni-tagger"))/"models"
        for iter_path in model_root_path.iterdir():
            if not iter_path.is_dir():
                continue
            model_name = iter_path.name
            if not (iter_path/"metainfo.yaml").is_file():
                logger.error(
                    f"Path models/{model_name} does not have metainfo.yaml, skipping.")
                continue
            try:
                with open(iter_path/"metainfo.yaml", "r") as f:
                    metadata = yaml.safe_load(f)

            except yaml.YAMLError as e:
                # 捕获所有 YAML 语法错误
                logger.error(
                    f"Bad YAML Syntax in {iter_path/"metainfo.yaml"}. Please check about indent and illegal character:\n {e}")
                continue

            except UnicodeDecodeError:
                logger.error(
                    f"File Encoding Error in {iter_path/"metainfo.yaml"}. Please save your YAML using UTF-8 encoding.")
                continue
            except Exception as e:
                logger.error(
                    f"Unexpected error happened when loading model {model_name}'s metainfo.\nPlease CREATE A NEW ISSUE:\n {e}")
                raise typer.Exit(1)

            cls.REGISTRY[model_name] = metadata
