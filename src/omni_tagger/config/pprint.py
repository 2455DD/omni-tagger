from rich.table import Table
from rich.console import Console, Group
from rich.text import Text
from pydantic import BaseModel


def format_bool_rich(value: bool) -> Text:
    if value:
        return Text("✓", style="green bold")
    else:
        return Text("✗", style="red dim")


def render_model_table(data: dict, title: str) -> Table:
    """渲染一个字典为表格"""
    table = Table(title=title)
    table.add_column("Key")
    table.add_column("Value")

    for k, v in data.items():
        if isinstance(v, bool):
            v = format_bool_rich(v)
        elif not isinstance(v, Text):
            v = str(v)
        table.add_row(k, v)
    return table


def print_settings_nested(settings: BaseModel, title: str = "Configuration"):
    """
    打印嵌套配置，顶级字段显示在主表，嵌套模型单独显示子表格
    """
    data = settings.model_dump()
    tables = []

    # 主表（只包含非字典字段）
    main_data = {}
    nested_data = {}
    for k, v in data.items():
        if isinstance(v, dict):
            nested_data[k] = v
        else:
            main_data[k] = v

    if main_data:
        tables.append(render_model_table(main_data, f"{title} (Top Level)"))

    # 为每个嵌套模型创建子表格
    for name, sub_dict in nested_data.items():
        tables.append(render_model_table(sub_dict, f"{title} > {name}"))

    console = Console()
    console.print(Group(*tables))
