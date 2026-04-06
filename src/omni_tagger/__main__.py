from pathlib import Path
import sys

from loguru import logger
import platformdirs
import typer

from omni_tagger.config import HydrusConfig, AppSetting
from omni_tagger.cli.config import config_app
from omni_tagger.cli.hydrus import hydrus_app
from omni_tagger.cli.logs import log_app

from omni_tagger.utils.get_pkg_metadata import get_my_pkg_metadata
app = typer.Typer(
    name="omni-tagger",
    help="A versatile media tagging tool that tags image, animation and video via custom models.")

app.add_typer(hydrus_app, name="hydrus")
app.add_typer(config_app, name="config")
app.add_typer(log_app, name="log")


@app.callback()
def global_prepare(
    enable_verbose: bool = typer.Option(False, "--verbose")
):
    setup_logger(enable_file_logging=True, enable_debug=enable_verbose)


def setup_logger(enable_file_logging: bool = True,
                 enable_debug: bool = False,):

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
        metadata = get_my_pkg_metadata()
        log_path = platformdirs.user_log_path(metadata.get(
            "Name", "omni-anime-tagger"), appauthor=False, ensure_exists=True)
        logger.add(
            log_path/"tagger.log",
            rotation="1 week",
            retention="1 month",
            level="INFO",
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
                "{name}:{function}:{line} - {message}"
            ),
            compression="gz"                     # 可选：日志压缩
        )


@app.command()
def main():
    logger.info("Hello from image-renamer!")


if __name__ == "__main__":
    app()
