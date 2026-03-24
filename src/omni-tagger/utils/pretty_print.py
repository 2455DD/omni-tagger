from rich.table import Table
from rich.console import Console


def print_dict(var: dict, title: str = "Dict") -> None:
    tab = Table(title=title)
    console = Console()
    tab.add_column("Key", justify="middle", style="cyan", no_wrap=True)
    tab.add_column("Value", justify="left", style="blue", no_wrap=False)
    for k, v in var.items():
        tab.add_row(k, v)
    console.print(tab)
