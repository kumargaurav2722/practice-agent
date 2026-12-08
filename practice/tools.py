"""Local tools for a seed library with a simulated stale working catalog."""

WORKING_CATALOG = {
    "copper-lark": "C12",
    "silver-fern": "B04",
    "moon-reed": "D09",
}


def seed_total(trays: int, seeds_per_tray: int) -> int:
    return trays * seeds_per_tray


def find_bin(name: str) -> str:
    return WORKING_CATALOG[name]


TOOLS = {"seed_total": seed_total, "find_bin": find_bin}
