"""A minimal tool-using agent with a replaceable model interface."""

import argparse
import json
import logging
import math
import queue
import threading
from pathlib import Path
from typing import Any, Callable, Protocol

from tools import TOOLS
from validation import validate
from recovery import recover

logger = logging.getLogger(__name__)


class Model(Protocol):
    def select_tool(self, request: str) -> dict[str, Any]:
        """Return a tool name and its keyword arguments."""
        ...


class MockModel:
    """Deterministic command parser standing in for an LLM; no network is used."""
    def select_tool(self, request: str) -> dict[str, Any]:
        command, _, value = request.strip().partition(" ")
        command = command.lower()
        if command in ("calculate", "calc"):
            return {"tool": "calculate", "arguments": {"expression": value}}
        if command == "lookup":
            return {"tool": "lookup", "arguments": {"key": value}}
        if command in ("uppercase", "word_count"):
            return {"tool": "process_text", "arguments": {"text": value, "operation": command}}
        raise ValueError("unsupported request; use calculate, lookup, uppercase, or word_count")


class Agent:
    def __init__(self, model: Model, timeout: float, tools: dict[str, Callable[..., Any]] | None = None,
                 validation: str | None = None, recovery: str | None = None, max_attempts: int = 3):
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a positive finite number")
        self.model, self.timeout = model, timeout
        self.tools = TOOLS if tools is None else tools
        if validation not in (None, "rule", "independent") or recovery not in (None, "retry", "correct_arguments", "fallback"):
            raise ValueError("unknown validation or recovery setting")
        if recovery == "fallback" and validation != "independent":
            raise ValueError("fallback requires independent validation")
        if type(max_attempts) is not int or not 0 <= max_attempts <= 3:
            raise ValueError("max_attempts must be an integer from 0 to 3")
        self.validation, self.recovery, self.max_attempts = validation, recovery, max_attempts
        self.last_attempts = 0
        self.observations = []

    def run(self, request: str) -> dict[str, Any]:
        try:
            if not isinstance(request, str) or not request.strip():
                raise ValueError("request must be a nonempty string")
            logger.info("Selecting a tool")
            selection = self.model.select_tool(request)
            if not isinstance(selection, dict):
                raise ValueError("model response must be an object")
            name, arguments = selection.get("tool"), selection.get("arguments")
            if not isinstance(name, str) or name not in self.tools:
                raise ValueError(f"unsupported tool: {name!r}")
            if not isinstance(arguments, dict) or not all(isinstance(key, str) for key in arguments):
                raise ValueError("tool arguments must be an object with string keys")
            self.last_attempts = 0
            self.observations = []
            def check(tool_name, args, value):
                accepted = validate(self.validation, tool_name, args, value)
                if accepted and self.validation == "independent":
                    expected_selection = MockModel().select_tool(request)
                    accepted = expected_selection == {"tool": tool_name, "arguments": args}
                self.observations.append((tool_name, args, value, accepted))
                return accepted
            try:
                result = self.execute(name, arguments)
                if not check(name, arguments, result):
                    raise ValueError("tool response failed validation")
            except Exception as error:
                if not self.recovery or not self.max_attempts:
                    raise
                result, self.last_attempts, error = recover(
                    (lambda tool, args: self.execute(tool, args, TOOLS)) if self.recovery == "fallback" else self.execute,
                    check, request, name, arguments, self.recovery, self.max_attempts, MockModel())
                if error is not None:
                    raise error
            logger.info("Tool execution completed")
            return {"ok": True, "tool": name, "result": result}
        except Exception as exc:
            logger.error("Agent execution failed: %s", exc)
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


    def execute(self, name: str, arguments: dict[str, Any], tools: dict[str, Callable[..., Any]] | None = None) -> Any:
        logger.info("Executing tool: %s", name)
        results: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)
        def invoke() -> None:
            try:
                results.put((True, (self.tools if tools is None else tools)[name](**arguments)))
            except Exception as exc:
                results.put((False, exc))
        threading.Thread(target=invoke, daemon=True).start()
        try:
            success, result = results.get(timeout=self.timeout)
        except queue.Empty as exc:
            raise TimeoutError(f"tool execution exceeded {self.timeout} seconds") from exc
        if not success:
            raise result
        if isinstance(result, bool) or not isinstance(result, (str, int, float)) or (isinstance(result, float) and not math.isfinite(result)):
            raise ValueError("invalid tool response: expected a finite number or string")
        return result


def load_agent(config_path: Path) -> Agent:
    with config_path.open(encoding="utf-8") as file:
        config = json.load(file)
    if config["model"]["provider"] != "mock":
        raise ValueError("only the mock model provider is implemented")
    return Agent(MockModel(), config["execution_timeout_seconds"],
                 validation=config.get("validation"), recovery=config.get("recovery"),
                 max_attempts=config.get("max_recovery_attempts", 3))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a local tool-using agent")
    parser.add_argument("request", help='e.g. "calculate 2 + 3"')
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        result = load_agent(args.config).run(args.request)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.error("Configuration error: %s", exc)
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
