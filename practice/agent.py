"""Select a local tool, execute it once, and report the evidence for its result."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from tools import TOOLS
from validation import Mode, Outcome, Result, validate


CONFIG_PATH = Path(__file__).with_name("config.json")


class MockModel:
    def select_tool(self, request: str) -> tuple[str, dict]:
        match request.split():
            case ["count", trays, seeds_per_tray]:
                trays, seeds_per_tray = int(trays), int(seeds_per_tray)
                if not (0 <= trays <= 1000 and seeds_per_tray >= 0):
                    raise ValueError("use 0–1000 trays and a nonnegative seed count")
                return "seed_total", {"trays": trays, "seeds_per_tray": seeds_per_tray}
            case ["bin", name]:
                return "find_bin", {"name": name}
            case _:
                raise ValueError("use 'count TRAYS SEEDS_PER_TRAY' or 'bin NAME'")


class Agent:
    def __init__(self, mode: Mode | str, tools=None):
        self.mode = Mode(mode)
        self.model = MockModel()
        self.tools = TOOLS if tools is None else tools

    def run(self, request: str) -> Result:
        try:
            tool, arguments = self.model.select_tool(request)
        except ValueError as exc:
            return Result(Outcome.INVALID_REQUEST, error=str(exc))

        try:
            observed = self.tools[tool](**arguments)
        except Exception as exc:
            return Result(Outcome.EXECUTION_ERROR, error=f"{type(exc).__name__}: {exc}")

        return validate(self.mode, tool, arguments, observed)


def load_agent(config_path: Path = CONFIG_PATH) -> Agent:
    with config_path.open(encoding="utf-8") as file:
        return Agent(json.load(file)["validation_mode"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--mode", choices=[mode.value for mode in Mode])
    args = parser.parse_args()

    try:
        agent = Agent(args.mode) if args.mode else load_agent(args.config)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"invalid configuration: {exc}")

    result = agent.run(args.request)
    print(json.dumps(asdict(result)))
    return 0 if result.outcome in {
        Outcome.ACCEPTED_UNVERIFIED,
        Outcome.STRUCTURALLY_VALID,
        Outcome.VERIFIED,
    } else 1


if __name__ == "__main__":
    raise SystemExit(main())
