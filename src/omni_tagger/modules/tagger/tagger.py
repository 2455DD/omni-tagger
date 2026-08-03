import dataclasses
import importlib
import re
import tempfile
from collections.abc import Callable
from functools import partial
from io import BytesIO
from pathlib import Path
from typing import Any, ClassVar

import cv2
import typer
import yaml
from imgutils.tagging.format import remove_underline
from imgutils.tagging.overlap import drop_overlap_tags
from imgutils.tagging.wd14 import MODEL_NAMES as WD14_MODEL_NAMES
from imgutils.validate import anime_dbrating
from loguru import logger
from PIL import Image, ImageFile
from rich.progress import track

from omni_tagger.modules.tagger.namespace_helper import NamespaceHelper
from omni_tagger.modules.tagger.onnx import OnnxModel
from omni_tagger.modules.tagger.preprocessor import default_preprocess

tag_escape_pattern = re.compile(r"([\\()])")
use_cpu = True

Image.MAX_IMAGE_PIXELS = None
ImageFile.LOAD_TRUNCATED_IMAGES = True

if use_cpu:
    tf_device_name = "/cpu:0"
else:
    tf_device_name = "/gpu:0"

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


@dataclasses.dataclass
class TagResponse:
    """
    标注后的结果

    Attributes:
        is_error(bool): 发生报错，默认为False
        err_message(str): 报错信息，is_error为False时置空
        rating(str): 评级，包括safe , sensitive ,questionable ,explicit
        chars(list[str]): 角色标签
        tags(list[str]): 其他标签
    """

    is_error: bool = False
    err_message: str = ""

    rating: str
    tags: list[str] = dataclasses.field(default_factory=list)
    characters: list[str] = dataclasses.field(default_factory=list)


class TaggerModel:
    """
    OmniTagger 的模型层。

    实现模型初始化与配置，并为多媒体文件提供端到端的预测与标注能力。

    Attributes:
        REGISTRY (dict[str, dict[str, Any]]):
            本地自定义模型注册表。键为模型名称（model_name），值为对应模型的配置字典。

        NO_RATING_PREFIX_LIST (list[str]):
            不支持 rating 标签的模型前缀列表。

        IMGUTILS_MODEL_TAGFUNC_MAPPING (dict[str, tuple[str, str]]):
            `imgutils` 支持的模型映射。键为模型族名称，值为
            `(所属子模块名称, 标注函数名称)` 二元组。

        AVAILABLE_MODELS (dict[str, list[str]]):
            所有可用模型族及其支持的模型变体。
            键为模型族名称，值为对应模型名称列表。

    Examples:
        >>> TaggerModel.BUILD_REGISTRY(...)
        >>> model = TaggerModel()
        >>> model.batch_tag(files)  # 批量标注
        >>> model.tag_media("video",file_bytes,)   # 标注单个文件
    """

    REGISTRY: ClassVar[dict[str, dict[str, Any]]] = {}
    NO_RATING_PREFIXES: ClassVar[frozenset[str]] = "pixai"

    IMGUTILS_MODEL_TAGFUNC_MAPPING: ClassVar[dict[str, tuple[str, str]]] = {
        "wd": ("wd14", "get_wd14_tags"),
        "camie": ("camie", "get_camie_tags"),
        "pixai": ("pixai", "get_pixai_tags"),
    }

    AVAILABLE_MODELS: ClassVar[dict[str, list[str]]] = {
        "wd": list(WD14_MODEL_NAMES.keys()),
        "camie": ["initial", "refined"],
        "pixai": [],
        "custom": [],
    }

    def __init__(
        self,
        model_name: str,
        variant: str | None = None,
        preprocess: Callable | None = None,
    ):
        """
        初始化标注模型，

        Args:
            model_name (str): 模型所属的大类
            variant (str | None, optional): 模型的变种，当model_name=="custom"时指自定义模型名. Defaults to None.
            preprocess (Callable | None, optional): 自定义前处理函数，
                如果为自定义模型时且未给出前处理函数时会自定义为`omni_tagger.modules.tagger.preprocessor.default_preprocess`。
                Defaults to None.

        Raises:
            ValueError: 未给出给定参数或参数不合法
            NotImplementedError: model_name不为custom时model_name没有在IMGUTILS_MODEL_TAGFUNC_MAPPING中找到
        """
        if model_name == "custom":
            if variant is None:
                raise ValueError(
                    "Custom model name is not provided, please provide a model name in the registry."
                )
            logger.info(f"Loading custom model {variant} from registry...")
            self.use_custom_model = True
            self._load_from_onnx(variant)
        else:
            self.use_custom_model = False
            self.model_name = model_name
            self.variant = variant
            self.has_rating = True
            for no_rating_prefix in self.NO_RATING_PREFIX_LIST:
                if model_name.startswith(no_rating_prefix):
                    self.has_rating = False
                    break
            self.tag_function: Callable
            for prefix, imp_path in self.IMGUTILS_MODEL_TAGFUNC_MAPPING.items():
                if model_name.startswith(prefix):
                    module = importlib.import_module(f"imgutils.tagging.{imp_path[0]}")
                    self.tag_function = getattr(module, imp_path[1])
                    break
            else:
                raise NotImplementedError(
                    f"Model {model_name} is not supported in imgutils tagging yet."
                )
        if self.use_custom_model:
            if preprocess is None:
                self.preprocess: Callable = partial(
                    default_preprocess, size=self.model.height
                )
            else:
                self.preprocess: Callable = preprocess
        else:
            self.preprocess = None
            logger.warning(
                "Warning: Using imgutils tagging does not support custom preprocess function, ignoring the provided one."
            )

    def _load_from_onnx(self, model_name: str):
        """Load Model from customized model_path checkpoint

        Args:
            model_name (str): Name to the model checkpoint, currently only support ONNX format
        """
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
                f"Model {model_name} doesn't have a tag_path field in metainfo.yaml"
            )
        else:
            tag_path = Path(tag_path)
        if self.checkpoint_path is None:
            raise ValueError(
                f"Model {model_name} does not have a checkpoint_path field in metainfo.yaml."
            )
        else:
            self.checkpoint_path = Path(self.checkpoint_path)
            if not self.checkpoint_path.is_file():
                raise FileNotFoundError(self.checkpoint_path)

        # Prepare tag candidates
        self.tag_helper = NamespaceHelper(tag_path)
        self.tags = self.tag_helper.tags

        if self.checkpoint_path.suffix == ".onnx":
            self.model = OnnxModel(self.checkpoint_path, self.tag_helper.tables)
        else:
            raise NotImplementedError("Only support ONNX right now")

    def _tag_onnx(
        self,
        image: Image.Image,
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        threshold: float = 0.7,
    ) -> TagResponse:
        """使用Onnx模型/自定义模型进行标记，

        不是很推荐，因为无法识别人物。
        """
        image = self.preprocess(image)
        tag_confidents = self.model(image)
        rating = "none"
        if self.has_rating:
            # first X items are for rating
            ratings = dict(tag_confidents[: self.num_rating].values)

            # rest are regular tags
            tags = dict(tag_confidents[self.num_rating :].values)

            ratings["none"] = 0.0
            for tag in ratings.keys():  # noqa: PLC0206, SIM118
                if ratings[tag] > ratings[rating]:
                    rating = tag
        else:
            tags = dict(tag_confidents.values)  # all tags are regular tags

        clipped_tags = []
        characters = []
        # Drop tags which has lower score than threshold
        if not rating_only:
            for tag in tags:
                if tags[tag] < threshold:
                    # dropped
                    continue
                # _tag = tag
                try:
                    category = self.tag_helper.query(tag)
                except KeyError:
                    logger.error(f"{tag} is not found in selected_tag")
                    clipped_tags.append(tag)
                    continue
                tag = tag.replace("_", " ") if tag not in KAOMOJIS else tag

                if enable_auto_namespace:
                    if category == "rating":
                        continue
                    elif category != "general":
                        if category == "character":
                            characters.append(tag)
                        clipped_tags.append(category + ":" + tag)
                    else:
                        # general tag
                        clipped_tags.append(tag)

            if self.has_rating:
                clipped_tags.append("rating:" + rating)
                logger.debug(
                    "Tag Img/Frame:" + rating + "\nTags:" + ",".join(clipped_tags)
                )
            else:
                logger.debug("Tag Img/Frame:" + "\nTags:" + ",".join(clipped_tags))
        else:
            clipped_tags = [rating]
        return TagResponse(rating=rating, tags=clipped_tags, characters=characters)

    def _tag_by_imgutils(
        self,
        image: Image.Image,
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        character_threshold: float = 0.7,
        general_threshold: float = 0.7,
        force_rating: bool = False,
    ) -> TagResponse:
        if rating_only:
            rating, _ = anime_dbrating(image)
            return TagResponse(rating=rating)
        if self.variant is not None:
            logger.debug(f"Using model variant {self.variant}")
            self.tag_function = partial(self.tag_function, model_name=self.variant)

        chars: list[str] = []
        if self.has_rating:
            rating, general, chars = self.tag_function(
                image, fmt=("rating", "general", "character")
            )
            tags = list(general.keys()).copy()
            if enable_auto_namespace:
                tags.extend([f"character:{char}" for char in chars])
            else:
                tags.extend(chars)
            rating = max(rating, key=rating.get)
        else:
            rating, _ = anime_dbrating(image)
            if enable_auto_namespace:
                tags.append("rating:" + rating)
            if self.model_name.startswith("pixai"):
                general, ip2chars = self.tag_function(
                    image,
                    fmt=("general", "ips_mapping"),
                    thresholds={
                        "general": general_threshold,
                        "character": character_threshold,
                    },
                )
                tags = list(general.keys()).copy()
                for char, ips in ip2chars.items():
                    chars.append(char)
                    if enable_auto_namespace:
                        tags.append("character:" + char)
                        tags.extend([f"series:{ip}" for ip in ips])
                    else:
                        tags.append(char)
                        tags.extend(ips)
            else:
                general, chars = self.tag_function(image, fmt=("general", "character"))
                tags = general.copy()
                if enable_auto_namespace:
                    tags.extend(
                        [f"character:{char}" for char in chars if char not in KAOMOJIS]
                    )
                else:
                    tags.extend(chars)
        tags = list(set(tags))
        tags = list(map(remove_underline, tags))
        tags = drop_overlap_tags(tags)

        chars = list(map(remove_underline), chars)
        return TagResponse(rating=rating, tags=tags, characters=chars)

    def _tag_image(
        self,
        image: Image.Image,
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        character_threshold: float = 0.7,
        general_threshold: float = 0.7,
        force_rating: bool = False,
    ) -> TagResponse:
        """标注单个照片，根据是否为自定义模型模式进行推理,

        Returns:
            TagResponse
        """
        if self.use_custom_model:
            return self._tag_onnx(
                image, enable_auto_namespace, rating_only, general_threshold
            )
        else:
            return self._tag_by_imgutils(
                image,
                enable_auto_namespace,
                rating_only,
                character_threshold,
                general_threshold,
                force_rating,
            )

    def _tag_video(
        self,
        content: bytes,
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        character_threshold: float = 0.35,
        general_threshold: float = 0.7,
        force_rating: bool = False,
    ) -> TagResponse  :
        """标注视频内容，
        由于没有现成的专用标注模型，选择从视频均匀采样多张图片进行标注最后进行聚合。
        """
        rating_sequence = {
            "general": 0,
            "questionable": 1,
            "sensitive": 2,
            "explicit": 3,
        }
        # 1. 将视频 bytes 写入临时文件，以便 OpenCV 读取
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_video:
            temp_video.write(content)
            temp_video.flush()

            cap = cv2.VideoCapture(temp_video.name)
            # if hasattr(cv2, "CAP_PROP_HW_ACCELERATION"):    # Disable Hardware Acceleration
            #     cap.set(cv2.CAP_PROP_HW_ACCELERATION,
            #             cv2.VIDEO_ACCELERATION_NONE)
            #     cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

            # 设定采样策略：例如均匀采样 5-10 帧
            num_samples = min(8, max(3, total_frames // 30))
            interval = max(1, total_frames // num_samples)

            all_frame_tags = []
            highest_rating: str | None = None
            for i in track(
                range(num_samples), description="Tagging Video Frames", transient=True
            ):
                cap.set(cv2.CAP_PROP_POS_FRAMES, i * interval)
                ret, frame = cap.read()
                if not ret:
                    break

                # 2. 将 OpenCV 帧转为 PIL Image (即你原本代码需要的输入格式)
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = Image.fromarray(frame_rgb)

                # --- 以下进入你原来的逻辑 ---
                rating, tags = self._tag_image(
                    image,
                    enable_auto_namespace,
                    rating_only,
                    character_threshold,
                    general_threshold,
                    force_rating,
                )
                tags = [tag for tag in tags if not tag.startswith("rating")]

                # 处理 Rating (记录每一帧的最高评级)
                if self.has_rating:
                    current_rating = rating
                else:
                    current_rating = anime_dbrating(image)

                if (
                    highest_rating is None
                    or rating_sequence[current_rating] > rating_sequence[highest_rating]
                ):
                    highest_rating = current_rating

                tags = list(set(tags))
                tags = list(map(remove_underline, tags))
                tags = drop_overlap_tags(tags)
                # 处理 Tags
                all_frame_tags.extend(tags)

            cap.release()

        # 3. 汇总结果
        # 最终 Rating 取出现频率最高的一个
        final_rating = highest_rating

        # 最终 Tags 去重（或者你可以根据出现频率过滤，比如至少在两帧中出现的标签）
        unique_tags = list(set(all_frame_tags))
        unique_tags = drop_overlap_tags(unique_tags)

        if self.has_rating and final_rating is None:
            final_rating = "explicit"
            logger.info(
                f"No rating found?\n{','.join(unique_tags)}.\nAssumes it's explicit"
            )
        # --- 原有的输出逻辑 ---
        if final_rating is None:
            final_rating = ""
        else:
            unique_tags.append("rating:" + final_rating)

        logger.debug("Tag Video:" + final_rating + "\nTags:" + ",".join(unique_tags))

        return final_rating, unique_tags

    def batch_tag(
        self,
        contents: list[tuple[str, str, bytes]],
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        general_threshold: float = 0.7,
        character_threshold: float = 0.7,
        force_rating: bool = False,
    ) -> list[tuple[str, list[str]]]:
        """
        批量标注多媒体文件

        Args:
            contents (list[tuple[str, str, bytes]]): 多媒体文件信息的三元组，其内容分别是：
                1. 多媒体文件类别: `image`/`video`
                2. 多媒体文件名称：
                    - Hydrus会传递SHA256，仅为接口适配，本函数中实际未使用
                    - 文件会给无后缀名的文件名
                3. 多媒体文件内容：二进制
            enable_auto_namespace (bool, optional): 允许为标注内容自动添加所属的命名空间 (如`char:`、`series:`)。Defaults to False.
            rating_only (bool, optional): 仅进行评级. Defaults to False.
            general_threshold (float, optional): 通用标签的接受阈值. Defaults to 0.7.
            character_threshold (float, optional): 角色标签的接受阈值. Defaults to 0.7.
            force_rating (bool, optional): 强制评级. Defaults to False.

        Returns:
            list[tuple[str, list[str]]]: 包含标注结果的列表
        """
        results: list[tuple[str, list[str]]] = []
        for value in track(contents, description="Batch Tagging", transient=True):
            category, _, content = value
            match category:
                case "image":
                    try:
                        image = Image.open(BytesIO(content))
                    except OSError as e:
                        logger.error(f"Failed to open image: {e}, skipping...")
                        results.append(("error", []))  # 或根据业务处理
                        continue
                    results.append(
                        self._tag_image(
                            image,
                            enable_auto_namespace,
                            rating_only,
                            general_threshold,
                            character_threshold,
                            force_rating,
                        )
                    )
                case "video":
                    results.append(
                        self._tag_video(
                            content,
                            enable_auto_namespace,
                            rating_only,
                            general_threshold,
                            character_threshold,
                            force_rating,
                        )
                    )
        return results

    def tag_media(
        self,
        category: str,
        content: bytes,
        enable_auto_namespace: bool = False,
        rating_only: bool = False,
        general_threshold: float = 0.7,
        character_threshold: float = 0.7,
        force_rating: bool = False,
    ) -> list[tuple[str, list[str]]]:
        """
        批注单个媒体文件

        Args:
            category (str): 所属类别，`video`/`image`
            content (bytes): 文件二进制内容
            enable_auto_namespace (bool, optional): 允许为标注内容自动添加所属的命名空间 (如`char:`、`series:`)。Defaults to False.
            rating_only (bool, optional): 仅进行评级. Defaults to False.
            general_threshold (float, optional): 通用标签的接受阈值. Defaults to 0.7.
            character_threshold (float, optional): 角色标签的接受阈值. Defaults to 0.7.
            force_rating (bool, optional): 强制评级. Defaults to False.

        Returns:
            list[tuple[str, list[str]]]: 包含标注结果的列表
        """
        results: list[tuple[str, list[str]]] = []
        match category:
            case "image":
                try:
                    image = Image.open(BytesIO(content))
                except OSError as e:
                    logger.warning(f"Failed to open image: {e}, skipping...")
                    return [("error", [])]
                results.append(
                    self._tag_image(
                        image,
                        enable_auto_namespace,
                        rating_only,
                        general_threshold,
                        character_threshold,
                        force_rating,
                    )
                )
            case "video":
                results.append(
                    self._tag_video(
                        content,
                        enable_auto_namespace,
                        rating_only,
                        general_threshold,
                        character_threshold,
                        force_rating,
                    )
                )
        return results

    @classmethod
    def BUILD_REGISTRY(cls, model_root_path: Path):
        """Build the model registry by scanning the `models` directory."""
        for iter_path in model_root_path.iterdir():
            if not iter_path.is_dir():
                continue
            model_name = iter_path.name
            if not (iter_path / "metainfo.yaml").is_file():
                logger.error(
                    f"Path models/{model_name} does not have metainfo.yaml, skipping."
                )
                continue
            try:
                with open(iter_path / "metainfo.yaml", "r") as f:
                    metadata = yaml.safe_load(f)

            except yaml.YAMLError as e:
                # 捕获所有 YAML 语法错误
                meta_info_path = iter_path / "metainfo.yaml"
                logger.error(
                    f"Bad YAML Syntax in {meta_info_path}. Please check about indent and illegal character:\n {e}"
                )
                continue

            except UnicodeDecodeError:
                meta_info_path = iter_path / "metainfo.yaml"
                logger.error(
                    f"File Encoding Error in {meta_info_path}. Please save your YAML using UTF-8 encoding."
                )
                continue
            metadata["checkpoint_path"] = (
                iter_path / metadata["checkpoint_path"]
            ).as_posix()
            metadata["tag_path"] = (iter_path / metadata["tag_path"]).as_posix()
            cls.REGISTRY[model_name] = metadata
