from typing import NamedTuple


class Issue(NamedTuple):
    """One problem found in a file."""
    line: int
    message: str
