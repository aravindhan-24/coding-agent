"""Terminal interaction, kept in one place."""


def confirm(question: str) -> bool:
    """Ask a yes/no question; anything but 'y' means no."""
    return input(f"{question} [y/N] ").strip().lower() == "y"


def prompt(text: str) -> str:
    return input(text).strip()
