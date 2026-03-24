import os
import re
import yaml
from typing import Any, Callable, Tuple, Dict
import typer
import pandas as pd
import numpy as np
from PIL import Image
from pathlib import Path
from loguru import logger

from omni_tagger.modules.tagger.onnx import OnnxModel
from omni_tagger.modules.tagger.namespace_helper import NamespaceHelper
from omni_tagger.modules.tagger.preprocessor import default_preprocess
tag_escape_pattern = re.compile(r'([\\()])')
use_cpu = True

Image.MAX_IMAGE_PIXELS = None

if use_cpu:
    tf_device_name = '/cpu:0'
else:
    tf_device_name = '/gpu:0'

KAOMOJIS = [  # 颜文字
    "0_0",
    "(o)_(o)",
    "+_+",
    "+_-",
    "._.",
    "<o>_<o>",
    "<|>_<|>",
    "=_=",
    ">_<",
    "3_3",
    "6_9",
    ">_o",
    "@_@",
    "^_^",
    "o_o",
    "u_u",
    "x_x",
    "|_|",
    "||_||",
]


class TaggerModel:
    REGISTRY: dict[str, dict[str, Any]] = {}

    def __init__(self,
                 model_name: str,
                 preprocess: Callable = default_preprocess,):
        if model_name not in self.REGISTRY:
            raise ValueError(f"Model {model_name} not found in registry.")
        self.model_name = model_name
        self.model_info = self.REGISTRY[model_name]

        self.has_rating: bool = self.model_info.get("is_rating", False)
        self.num_rating: int = self.model_info.get("num_rating", 0)
        self.checkpoint_path = self.model_info.get("checkpoint_path", None)
        tag_path = self.model_info.get("tag_path", None)
        if tag_path is None:
            raise ValueError(
                f"Model {model_name} doesn't have a tag_path field in metainfo.yaml")
        else:
            tag_path = Path(tag_path)
        if self.checkpoint_path is None:
            raise ValueError(
                f"Model {model_name} does not have a checkpoint_path field in metainfo.yaml.")
        else:
            self.checkpoint_path = Path(self.checkpoint_path)
            if not self.checkpoint_path.is_file():
                raise FileNotFoundError(self.checkpoint_path)

        # Prepare tag candidates
        self.tag_helper = NamespaceHelper(tag_path)
        self.tags = self.tag_helper.tags

        if self.checkpoint_path.suffix == ".onnx":
            self.model = OnnxModel(self.checkpoint_path, self.tags)
        else:
            raise NotImplementedError("Only support ONNX right now")

        self.preprocess: Callable = preprocess

    def tag(self,
            image: Image,
            enable_auto_namespace: bool = False,
            rating_only: bool = False,
            threshold: float = 0.7) -> Tuple[
        Dict[str, float],  # rating confidents
        Dict[str, float]  # tag confidents
    ]:
        image = self.preprocess(image)
        tag_confidents = self.model(image)
        rating = "none"
        if self.has_rating:
            # first X items are for rating
            ratings = dict(tag_confidents[:self.num_rating].values)

            # rest are regular tags
            tags = dict(tag_confidents[self.num_rating:].values)

            ratings["none"] = 0.0
            for key in ratings.keys():
                if ratings[key] > ratings[rating]:
                    rating = key
        else:
            tags = dict(tag_confidents.values)  # all tags are regular tags

        clipped_tags = []
        # Select Rating Tags
        if not rating_only:
            for key in tags.keys():
                if (tags[key] > threshold):
                    clipped_tags.append(key.replace(
                        "_", " ") if key not in KAOMOJIS else key)
        if enable_auto_namespace:
            _tags = clipped_tags
            clipped_tags.clear()
            for tag in _tags:
                category = self.tag_helper.query(tag)
                clipped_tags.append(category+":"+tag)

        if self.has_rating:
            clipped_tags.append("rating:"+rating)
        logger.debug(ratings+"\nTags:"+clipped_tags)
        return rating, clipped_tags

    @classmethod
    def BUILD_REGISTRY(cls):
        """Build the model registry by scanning the `models` directory."""

        # root_path = typer.get_app_dir("omni-tagger")
        root_path = Path(__file__).parent.parent.parent
        model_root_path = Path()/"models"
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
                meta_info_path = iter_path/"metainfo.yaml"
                logger.error(
                    f"Bad YAML Syntax in {meta_info_path}. Please check about indent and illegal character:\n {e}")
                continue

            except UnicodeDecodeError:
                meta_info_path = iter_path/"metainfo.yaml"
                logger.error(
                    f"File Encoding Error in {meta_info_path}. Please save your YAML using UTF-8 encoding.")
                continue
            except Exception as e:
                logger.error(
                    f"Unexpected error happened when loading model {model_name}'s metainfo.\nPlease CREATE A NEW ISSUE:\n {e}")
                raise typer.Exit(1)

            cls.REGISTRY[model_name] = metadata
