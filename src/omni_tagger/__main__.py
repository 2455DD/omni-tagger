from itertools import chain
from pathlib import Path
import sys

from omni_tagger.utils.pretty_print import print_dict
from omni_tagger.modules.tagger import TaggerModel
from omni_tagger.modules.hydrus import HydrusClient
from functools import partial
from typing import Annotated

import pyperclip
from loguru import logger
import typer
from rich import print
from rich.progress import Progress, SpinnerColumn, TextColumn, track
from questionary import select

from omni_tagger.config import HydrusConfig, cli_app, AppSetting
from omni_tagger.config.cli_app import config_app

app = typer.Typer(
    name="omni-tagger",
    help="A versatile media tagging tool that tags image, animation and video via custom models.")
hydrus = typer.Typer()

app.add_typer(hydrus, name="hydrus")
app.add_typer(config_app, name="config")


@hydrus.callback()
def prepare_for_hydrus():
    root_path = Path(__file__).parent.parent.parent
    print(f"[bold green]Detected Root Path:\t{root_path}[/bold green]")
    TaggerModel.BUILD_REGISTRY(root_path)


@app.callback()
def global_prepare(
    enable_verbose: bool = typer.Option(False, "--verbose")
):
    setup_logger(enable_file_logging=True, enable_debug=enable_verbose)


def setup_logger(enable_file_logging: bool = True,
                 enable_debug: bool = False,
                 root_path: Path = Path(__file__).parent.parent.parent):

    # 清除默认配置
    logger.remove()

    # 控制台日志（带颜色，DEBUG级别以上）
    if enable_debug:
        logger.add(
            sys.stderr,                          # 输出到标准错误流（带颜色）
            level="DEBUG",
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
                "<level>{message}</level>"
            ),
            colorize=True,                       # 启用颜色
            backtrace=True,                      # 显示异常堆栈
            diagnose=True                        # 显示变量值（DEBUG时有用）
        )
    else:
        # 非DEBUG模式，可以只输出INFO及以上，但通常还是需要控制台输出
        logger.add(
            sys.stderr,
            level="INFO",
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                "<level>{level: <8}</level> | "
                "{message}"
            ),
            colorize=True
        )

    # 文件日志（无颜色，保留更多信息）
    if enable_file_logging:
        logger.add(
            root_path/"logs/image-renamer.log",
            rotation="1 week",
            retention="1 month",
            level="INFO",
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
                "{name}:{function}:{line} - {message}"
            ),
            compression="gz"                     # 可选：日志压缩
        )


def get_hashes_from_clipboard(limit: int = -1) -> list[str] | str:
    """default factory for hydrus-related media eval"""
    hashes = pyperclip.paste()
    hashes = hashes.splitlines()
    for hash in hashes:
        try:
            int(hash, 16)
        except ValueError:
            logger.exception(
                "Found Illegal sha256 during getting hash from clipboard,Exiting")
            raise typer.Exit(-1)
    if len(hashes) == 0:
        logger.exception("No hash is given nor found in clipboard,Exiting")
        raise typer.Exit(0)

    info = f"No Hashes given by argument, Read {len(hashes)} hashes from clipboard"
    if limit > 0 and len(hashes) > limit:
        hashes = hashes[:limit]
        info = f"No Hashes given by argument, Read First {len(hashes)} hashes from clipboard, skipping others"
    logger.info(info)

    max_num = min(8, len(hashes))
    print("Media Hashes from clipboard:\n[medium_orchid]\t" +
          f"First {max_num} hashes\n\t" +
          "\n\t".join(hashes[:max_num])+"[/medium_orchid]")
    return hashes


@hydrus.command(name="print_model", help="Print Model Registry")
def hydrus_print_model():
    prepare_for_hydrus()
    for i, (k, v) in enumerate(TaggerModel.REGISTRY.items()):
        print("="*30)
        print_dict(v, title=f"第{i+1}个模型{k}注册表")
        print("="*30)


@hydrus.command(name="eval")
def hydrus_eval_tag(
    hashes: Annotated[list[str], typer.Argument(
        default_factory=get_hashes_from_clipboard,
        help="hashes of target media")],
    general_threshold: Annotated[float, typer.Option(
        "--general_threshold",
        help="threshold to accept tags")] = -1,
    character_threshold: Annotated[float, typer.Option(
        "--character_threshold",
        help="threshold to accept tags")] = -1,
    enable_auto_namespace: Annotated[bool, typer.Option(
        "--enable-auto-namespace",
        help="Let model decide auto namespace",)] = True,
    rating_only: Annotated[bool, typer.Option(
        "--rating-only",
        help="Let model decide auto namespace",)] = False

):
    prepare_for_hydrus()
    config: AppSetting = AppSetting()
    if config.last_used_model != "none":
        default_model = config.last_used_model.split("/", 1)
        if len(default_model) != 2:
            default_model = default_model[0]
        else:
            default_model, default_variant = default_model
    elif config.default_model != "none":
        default_model = config.default_model.split("/", 1)
        if len(default_model) != 2:
            default_model = default_model[0]
        else:
            default_model, default_variant = default_model
    else:
        default_model, default_variant = None, None
    model_select = select("Choose a model",
                          choices=list(TaggerModel.AVAILABLE_MODELS.keys()),
                          default=default_model if default_model in TaggerModel.AVAILABLE_MODELS else None,
                          use_arrow_keys=True,
                          use_jk_keys=False,
                          use_search_filter=True,
                          ).ask()
    if model_select == "custom":
        if (length := len(TaggerModel.REGISTRY)) == 0:
            raise ValueError("No Model Registration Found")
        elif length > 1:
            var_select = select("Choose a registered model",
                                choices=list(TaggerModel.REGISTRY.keys()),
                                use_arrow_keys=True,
                                use_jk_keys=False,
                                use_search_filter=True,
                                ).ask()
        else:
            model_select, _ = next(iter(TaggerModel.REGISTRY.items()))
    elif len(TaggerModel.AVAILABLE_MODELS[model_select]) != 0:
        var_select = select("Choose a model variant",
                            choices=TaggerModel.AVAILABLE_MODELS[model_select],
                            default=default_variant if default_variant in TaggerModel.AVAILABLE_MODELS[
                                model_select] else None,
                            use_arrow_keys=True,
                            use_jk_keys=False,
                            use_search_filter=True,
                            ).ask()
    else:
        var_select = None
    client = HydrusClient(config.hydrus.api_key,
                          config.hydrus.endpoint, config.hydrus.tag_service)
    config.last_used_model = f"{model_select}/{var_select}" if var_select else f"{model_select}/none"
    config.save()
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
                TextColumn(
                    "[progress.description]Working on {task.description}"),
                transient=True
            ) as progress:
                category, hash, content = content
                task = progress.add_task("Tagging", total=1)
                query_tags = tagger.tag_media(
                    category, content, enable_auto_namespace, rating_only, general_threshold, character_threshold)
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
            "[progress.description]{task.description} [sky_blue2]Non-video content[sky_blue3]"),
        transient=True
    ) as progress:
        task = progress.add_task("Tagging", total=1)
        query_tags = tagger.batch_tag(
            other_contents, enable_auto_namespace, rating_only, general_threshold, character_threshold)
        progress.update(task, completed=True, visible=False)
        task = progress.add_task("Pushing", total=len(hashes))
        for content, tags in track(zip(other_contents, query_tags), description="Pushing"):
            category, hash, content = content
            if tags[0] is not None:
                tags[1].append(f"rating:{tags[0]}")
            tags[1].append(f"meta:ai tagged")
            client.push_tag(hash, tags[1])
            progress.update(task)


@app.command()
def main():
    logger.info("Hello from image-renamer!")


if __name__ == "__main__":

    app()
