from rich.console import Console
_console = Console()
class log:
    @staticmethod
    def info(msg: str): _console.print(f"[bold cyan]{msg}[/]")
    @staticmethod
    def warn(msg: str): _console.print(f"[bold yellow]{msg}[/]")
    @staticmethod
    def error(msg: str): _console.print(f"[bold red]{msg}[/]")
