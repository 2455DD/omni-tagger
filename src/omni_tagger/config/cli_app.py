import yaml
import typer
from omni_tagger.config.pprint import print_settings_nested
from omni_tagger.config.config import AppSetting, get_config_path
from omni_tagger.config.interactive import interactive_config

config_app = typer.Typer(
    name="config", help="Configuration management for Omni Tagger")
current_config = AppSetting()


@config_app.command("set")
def set_config():
    """交互式配置向导"""
    yaml_path = get_config_path()
    current_data = {}
    if yaml_path.exists():
        with open(yaml_path, "r", encoding="utf-8") as f:
            current_data = yaml.safe_load(f) or {}
    else:
        typer.echo(
            "[bold red]No existing config found. Starting with default values.[/bold red]")

    new_data = interactive_config(AppSetting, current_data)

    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(new_data, f, default_flow_style=False,
                       allow_unicode=True)

    typer.echo("配置已保存到 config.yaml")


@config_app.command("show")
def show_config():
    print_settings_nested(current_config, title="Current Configuration")
