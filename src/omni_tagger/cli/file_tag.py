"""
A CLI entrypoint for media FILE tagging

Author: Cannedfish

"""

from pathlib import Path
from typing import Annotated

import typer
from loguru import logger
from questionary import select
from rich import print
from rich.progress import Progress, SpinnerColumn, TextColumn, track

from omni_tagger.config import AppSetting
from omni_tagger.config.state import QuestionaryState
from omni_tagger.modules.hydrus import HydrusClient
from omni_tagger.modules.tagger import TaggerModel
from omni_tagger.utils.pretty_print import print_dict

file_tag_typer = typer.Typer()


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

@file_tag_typer.command(name="eval")
def file_eval_tag(
    paths: Annotated[
        list[str],
        typer.Argument(
            default_factory=get_hashes_from_clipboard,
            help="hashes of target media",
            callback=
        ),
    ],
    general_threshold: Annotated[
        float,
        typer.Option("--general_threshold", help="threshold to accept tags"),
    ] = -1,
    character_threshold: Annotated[
        float,
        typer.Option("--character_threshold", help="threshold to accept tags"),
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
):
    _initialze()
    config: AppSetting = AppSetting()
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

    client = HydrusClient(
        config.hydrus.api_key, config.hydrus.endpoint, config.hydrus.tag_service
    )

    tagger = TaggerModel(model_select, var_select)

    if general_threshold < 0:
        general_threshold = config.general_threshold
    if character_threshold < 0:
        character_threshold = config.character_threshold

    contents = client.pull_medias(hashes)
    video_contents = [content for content in contents if content[0] == "video"]
    other_contents = [content for content in contents if content[0] != "video"]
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
