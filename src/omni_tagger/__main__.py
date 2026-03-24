from omni_tagger.utils.pretty_print import print_dict
from omni_tagger.modules.tagger import TaggerModel
from omni_tagger.modules.hydrus import HydrusClient
from functools import partial
from typing import Annotated

import pyperclip
from loguru import logger
import typer
from rich import print
from rich.prompt import Prompt
from questionary import select

from omni_tagger.config.hydrus import get_config as get_hydrus_config
from omni_tagger.config.hydrus import HydrusConfig

app = typer.Typer(
    name="omni-tagger",
    help="A versatile media tagging tool that tags image, animation and video via custom models.")
hydrus = typer.Typer()
app.add_typer(hydrus, name="hydrus")


def prepare():
    setup_logger(enable_file_logging=True, enable_debug=False)
    TaggerModel.BUILD_REGISTRY()


def setup_logger(enable_file_logging: bool = True,
                 enable_debug: bool = False):
    # logger.remove()  # Remove default logger

    if enable_debug:
        logger.add(lambda msg: print(msg, end=''), level="DEBUG")
    if enable_file_logging:
        logger.add("logs/image-renamer.log", rotation="1 week",
                   retention="1 month", level="INFO")


def get_hashes_from_clipboard(limit: int = -1) -> list[str] | str:
    """default factory for hydrus-related media eval"""
    hashes = pyperclip.paste()
    hashes = hashes.splitlines()

    info = f"No Hashes given by argument, Read {len(hashes)} hashes from clipboard"
    if limit > 0 and len(hashes) > limit:
        hashes = hashes[:limit]
        info = f"No Hashes given by argument, Read First {len(hashes)} hashes from clipboard, skipping others"
    logger.info(info)
    print("**Media Hashes from clipboard:**\n[medium_orchid]\t" +
          "\n\t".join(hashes)+"[/medium_orchid]")
    return hashes


@hydrus.command(name="eval")
def hydrus_eval_tag(
    hashes: Annotated[list[str], typer.Argument(
        default_factory=get_hashes_from_clipboard,
        help="hashes of target media")],
    threshold: Annotated[float, typer.Option(
        "--threshold",
        help="threshold to accept tags")] = 0.35,
):
    prepare()
    model_select = select("Choose a registered model",
                          choices=list(TaggerModel.REGISTRY.keys()),
                          use_arrow_keys=True,
                          use_jk_keys=False,
                          use_search_filter=True,
                          ).ask()
    config:HydrusConfig = get_hydrus_config()
    client = HydrusClient(config.api_key, config.endpoint)
    tagger = TaggerModel(model_select)
    contents_dict = client.pull_medias(hashes)
    tagger.tag()


@app.command()
def main():
    logger.info("Hello from image-renamer!")


if __name__ == "__main__":

    app()
