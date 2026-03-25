from rich.table import Table
from rich.console import Console
from rich.text import Text


def format_bool_rich(value: bool) -> Text:
    """将布尔值格式化为带颜色的文本"""
    if value:
        return Text("✓", style="green bold")
    else:
        return Text("✗", style="red dim")


def print_dict(var: dict, title: str = None):
    """打印字典到表格，自动处理布尔值和整数的显示"""
    table = Table(title=title)
    table.add_column("Key")
    table.add_column("Value")

    for k, v in var.items():
        if isinstance(v, bool):
            v = format_bool_rich(v)
        else:
            # 将所有非 Text 对象转为字符串（包括 int、float、list 等）
            if not isinstance(v, Text):
                v = str(v)
        table.add_row(k, v)

    console = Console()
    console.print(table)
