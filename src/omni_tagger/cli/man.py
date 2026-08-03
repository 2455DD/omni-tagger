import typer

man_app = typer.Typer(
    name="man",
)


@man_app.command("template")
def help_template():
    typer.echo_via_pager(
        """
        
        """
    )
