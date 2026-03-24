from loguru import logger
import typer
from rich import print

from omni_tagger.modules.tagger import TaggerModel
from omni_tagger.utils.pretty_print import print_dict
app = typer.Typer(
    name="omni-tagger",
    help="A versatile media tagging tool that tags image, animation and video via custom models.")
hydrus = typer.Typer()
app.add_typer(hydrus, name="hydrus")


def setup_logger(enable_file_logging: bool = True,
                 enable_debug: bool = False):
    # logger.remove()  # Remove default logger

    if enable_debug:
        logger.add(lambda msg: print(msg, end=''), level="DEBUG")
    if enable_file_logging:
        logger.add("logs/image-renamer.log", rotation="1 week",
                   retention="1 month", level="INFO")


@hydrus.command(name="eval")
def hydrus_eval_tag():
    logger.info("Hello from hydrus command!")
    print("[bold green]This is a message from the hydrus command![/bold green]")
    TaggerModel.BUILD_REGISTRY()
    for i, (k, v) in enumerate(TaggerModel.REGISTRY.items()):
        print("="*30)
        print_dict(v, title=f"第{i+1}个模型{k}注册表")
        print("="*30)


@hydrus.command(name="batch_eval")
def hydrus_batch_eval_tags(hajimi: int):
    logger.error("Hello! I'm still being borned!")
    raise typer.Exit(0)


@app.command()
def main():
    setup_logger(enable_file_logging=True, enable_debug=False)
    logger.info("Hello from image-renamer!")


if __name__ == "__main__":
    app()
