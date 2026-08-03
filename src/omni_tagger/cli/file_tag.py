"""
A CLI entrypoint for media FILE tagging

Author: Cannedfish

"""

from pathlib import Path
from string import Formatter
from typing import Annotated

import typer
from loguru import logger
from questionary import select
from rich import print
from rich.progress import Progress, SpinnerColumn, TextColumn, track

from omni_tagger.config import AppSetting
from omni_tagger.config.state import QuestionaryState
from omni_tagger.modules.tagger import TaggerModel, TagResponse
from omni_tagger.utils.literals import (
    FILE_EXTENSIONS_IMAGE,
    FILE_EXTENSIONS_VIDEO,
    SUPPORT_RENAME_TEMPLATE_FIELDS,
)
from omni_tagger.utils.pretty_print import print_dict

file_tag_typer = typer.Typer(help="Tag media files located in given paths")
config: AppSetting = AppSetting()


@file_tag_typer.callback()
def _initialze():
    """
    初始化软件，包括读取设置，读取自定义模型路径并建立注册表等等
    """
    config = AppSetting()
    model_root = Path(config.custom_model_dir)
    print(f"[bold green]Model root Path:\t{model_root}[/bold green]")
    TaggerModel.BUILD_REGISTRY(model_root)


@file_tag_typer.command(name="print_model", help="Print Model Registry")
def print_model():
    """
    打印现在可用的模型，包括ImgUtils提供的可用模型以及在注册表中自定义的本地模型。\n
    通过`print_model`子命令激活
    """
    print("=" * 10 + "[bold cyan]0: Imgutils   Models:[/bold cyan]", "=" * 10)
    print_dict(
        TaggerModel.IMGUTILS_MODEL_TAGFUNC_MAPPING, title="Imgutils Model Mapping"
    )
    print("=" * 10 + "[bold cyan]1: Registered Models:[/bold cyan]", "=" * 10)
    for i, (k, v) in enumerate(TaggerModel.REGISTRY.items()):
        print("=" * 30)
        print_dict(v, title=f"第{i + 1}个模型{k}注册表")
        print("=" * 30)


def _validate_path(paths: list[Path] | Path):
    """
    检查路径合法性

    Args:
        paths (list[Path] | Path):

    Raises:
        typer.BadParameter: 路径不合法
    """
    if (paths is list and any(not path.exists() for path in paths)) or (
        isinstance(paths, Path) and not paths.exists()
    ):
        raise typer.BadParameter("Path doesn't exist")


@file_tag_typer.command(name="eval")
def file_eval_tag(
    paths: Annotated[
        list[Path] | Path,
        typer.Argument(
            help="Path(s) of the target files/folders", callback=_validate_path
        ),
    ],
    general_threshold: Annotated[
        float,
        typer.Option("--general-threshold", help="threshold to accept tags"),
    ] = -1,
    character_threshold: Annotated[
        float,
        typer.Option("--character-threshold", help="threshold to accept tags"),
    ] = -1,
    enable_auto_namespace: Annotated[
        bool,
        typer.Option(
            "--enable-auto-namespace",
            help="Let model decide auto namespace",
        ),
    ] = True,
    rating_only: Annotated[
        bool,
        typer.Option(
            "--rating-only",
            help="Let model decide auto namespace",
        ),
    ] = False,
    rename_file: Annotated[
        bool,
        typer.Option(
            "--rename",
            help="Enable file rename following the template set in the config file",
        ),
    ] = False,
    template_str: Annotated[
        str,
        typer.Option(
            "--template",
            help=(
                "Set renaming template."
                "Only works when enable --rename."
                "Use `omni_tagger help "
            ),
        ),
    ] = config.template,
):
    """
    为文件系统中的多媒体文件进行标注

    对给定路径的所有多媒体文件进行标注，标注结果保存为Sidecar文件（原文件名.json），
    当启用`--recursive`时递归所有子文件夹至给定`--depth N`，不给出深度则无限递归。
    当启用`--rename`时会使用配置中设定的模板进行插值重命名后再保存Sidecar
    """

    _initialze()
    # Read Config
    if general_threshold < 0:
        general_threshold = config.general_threshold
    if character_threshold < 0:
        character_threshold = config.character_threshold
    if rename_file:
        formatter: Formatter = Formatter()
        # Validation
        for literal, field_name, field_spec, conv in formatter.parse(template_str):
            if field_name:
                if not field_name in SUPPORT_RENAME_TEMPLATE_FIELDS:
                    raise typer.BadParameter(
                        f"Field `{field_name}` in template `{template_str}` is not supported,check `omni_tagger man template`"
                    )

    questionary_state = QuestionaryState()

    last_used_model, last_used_variant = None, None
    if questionary_state.last_selected_model != "none":
        last_used_model = questionary_state.last_selected_model
    if questionary_state.last_selected_variant != "none":
        last_used_variant = questionary_state.last_selected_variant

    model_select = select(
        "Choose a model",
        choices=list(TaggerModel.AVAILABLE_MODELS.keys()),
        default=last_used_model,
        use_arrow_keys=True,
        use_jk_keys=False,
        use_search_filter=True,
    ).ask()
    questionary_state.last_selected_model = model_select
    if model_select == "custom":
        if (length := len(TaggerModel.REGISTRY)) == 0:
            raise ValueError("No Model Registration Found")
        elif length > 1:
            var_select = select(
                "Choose a registered model",
                choices=list(TaggerModel.REGISTRY.keys()),
                use_arrow_keys=True,
                use_jk_keys=False,
                use_search_filter=True,
            ).ask()
        else:
            model_select, _ = next(iter(TaggerModel.REGISTRY.items()))
    elif len(TaggerModel.AVAILABLE_MODELS[model_select]) != 0:
        if (
            last_used_variant
            and last_used_variant in TaggerModel.AVAILABLE_MODELS[model_select]
        ):
            default_variant = last_used_variant
        else:
            default_variant = None
        var_select = select(
            "Choose a model variant",
            choices=TaggerModel.AVAILABLE_MODELS[model_select],
            default=default_variant,
            use_arrow_keys=True,
            use_jk_keys=False,
            use_search_filter=True,
        ).ask()
        questionary_state.last_selected_variant = var_select
    else:
        var_select = None

    questionary_state.save_state()

    video_contents: list[tuple[str, str, bytes]] = []
    other_contents: list[tuple[str, str, bytes]] = []
    # Prepare File IO and Tuples
    if isinstance(paths, list):
        for path in paths:
            file_content = path.read_bytes()
            if path.suffix in FILE_EXTENSIONS_IMAGE:
                other_contents.append(("image", path.stem, file_content))
            elif path.suffix in FILE_EXTENSIONS_VIDEO:
                video_contents.append(("video", path.stem, file_content))
    elif isinstance(paths, Path):
        path: Path = paths
        if path.suffix in FILE_EXTENSIONS_IMAGE:
            other_contents.append(("image", path.stem, file_content))
        elif path.suffix in FILE_EXTENSIONS_VIDEO:
            video_contents.append(("video", path.stem, file_content))

    tagger = TaggerModel(model_select, var_select)

    def _save_metadata(data, path):
        pass

    # Videos Tagging
    if len(video_contents) != 0:
        for content in track(video_contents, description="Tagging Video"):
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]Working on {task.description}"),
                transient=True,
            ) as progress:
                category, hash, content = content
                task = progress.add_task("Tagging", total=1)
                query_tags = tagger.tag_media(
                    category,
                    content,
                    enable_auto_namespace,
                    rating_only,
                    general_threshold,
                    character_threshold,
                )
                if query_tags[0] == "error":
                    logger.error(f"Error for {hash}")
                    continue
                progress.update(task, completed=True, visible=False)
                task = progress.add_task("Pushing", total=1)
                query_tags[0][1].append("meta:ai tagged")
                progress.update(task, completed=True)

                _save_metadata()

                client.push_tag(hash, query_tags[0][1])
    with Progress(
        SpinnerColumn(),
        TextColumn(
            "[progress.description]{task.description} [sky_blue2]Non-video content[sky_blue3]"
        ),
        transient=True,
    ) as progress:
        task = progress.add_task("Tagging", total=1)
        query_tags = tagger.batch_tag(
            other_contents,
            enable_auto_namespace,
            rating_only,
            general_threshold,
            character_threshold,
        )
        progress.update(task, completed=True, visible=False)
        task = progress.add_task("Pushing", total=len(hashes))
        for content, tags in track(
            zip(other_contents, query_tags), description="Pushing"
        ):
            category, hash, content = content
            if tags[0] is not None:
                tags[1].append(f"rating:{tags[0]}")
            tags[1].append("meta:ai tagged")
            client.push_tag(hash, tags[1])
            progress.update(task)
