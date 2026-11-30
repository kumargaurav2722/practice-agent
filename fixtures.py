"""Deterministic synthetic tools for tests and benchmarks only."""
import threading
from agent import Agent, MockModel
from tools import TOOLS


def make_case(case, validation=None, recovery=None):
    fixture = case["fixture"]
    selection = MockModel().select_tool(case["request"])
    name = selection["tool"]
    calls, release = [], threading.Event()
    values = {"wrong_calculation": 20, "wrong_lookup": "Synthetic record Beta",
              "incomplete_response": "HELLO", "wrong_format": "4"}
    def tool(**arguments):
        calls.append(arguments)
        if fixture == "temporary_failure" and len(calls) == 1:
            raise ConnectionError("temporarily unavailable")
        if fixture == "permanent_failure":
            raise RuntimeError("permanently unavailable")
        if fixture == "timeout":
            release.wait(1)
        if fixture in values:
            return values[fixture]
        return TOOLS[name](**arguments)
    model = MockModel()
    if fixture in ("invalid_arguments", "wrong_arguments"):
        class FixedModel:
            def select_tool(self, request):
                args = {"unexpected": 1} if fixture == "invalid_arguments" else {"expression": "2 + 3"}
                return {"tool": name, "arguments": args}
        model = FixedModel()
    return Agent(model, 0.01, {name: tool}, validation, recovery, 3), calls, release
