import json
import threading
from pathlib import Path

import pytest

from agent import Agent, MockModel, load_agent


class FixedModel:
    def __init__(self, selection):
        self.selection = selection

    def select_tool(self, request):
        return self.selection


def agent_for(tool, arguments, function, timeout=1):
    return Agent(FixedModel({"tool": tool, "arguments": arguments}), timeout, {tool: function})


@pytest.mark.parametrize("prompt, expected", [
    ("calculate 2 + 3 * 4", 14), ("lookup alpha", "Synthetic record Alpha"),
    ("uppercase Hello world", "HELLO WORLD"), ("word_count one two three", 3),
])
def test_success(prompt, expected):
    assert Agent(MockModel(), 1).run(prompt)["result"] == expected


@pytest.mark.parametrize("prompt, error", [("calculate 1 / 0", "ZeroDivisionError"),
                                            ("calculate not_a_number", "ValueError"),
                                            ("lookup missing", "ValueError"),
                                            ("send an email", "ValueError"), ("", "ValueError")])
def test_errors(prompt, error):
    result = Agent(MockModel(), 1).run(prompt)
    assert not result["ok"] and error in result["error"]


def test_wrong_tool_arguments():
    result = agent_for("calculate", {"wrong": 1}, lambda expression: expression).run("test")
    assert not result["ok"] and "TypeError" in result["error"]


def test_temporary_failure_is_reported_without_retry():
    calls = []
    def failing():
        calls.append(1)
        raise ConnectionError("temporarily unavailable")
    result = agent_for("test", {}, failing).run("test")
    assert not result["ok"] and "ConnectionError" in result["error"]
    assert len(calls) == 1


def test_timeout():
    release = threading.Event()
    try:
        result = agent_for("test", {}, lambda: release.wait(1), timeout=0.01).run("test")
        assert not result["ok"] and "TimeoutError" in result["error"]
    finally:
        release.set()


def test_invalid_tool_response():
    result = agent_for("test", {}, lambda: {"unexpected": True}).run("test")
    assert not result["ok"] and "invalid tool response" in result["error"]


def test_unsupported_tool_and_bad_model_response():
    assert not Agent(FixedModel({"tool": "unknown", "arguments": {}}), 1).run("test")["ok"]
    assert not Agent(FixedModel({"tool": "calculate", "arguments": []}), 1).run("test")["ok"]


def test_config():
    agent = load_agent(Path(__file__).with_name("config.json"))
    assert agent.run("calculate 2 + 2")["result"] == 4


def test_sample_cases_are_valid_json():
    cases = json.loads(Path(__file__).with_name("test_cases.json").read_text())
    assert len(cases) >= 6


CASES = json.loads(Path(__file__).with_name("test_cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_dataset_baseline(case):
    """Inject test-only failures and compare the agent's actual baseline output."""
    from fixtures import make_case
    agent, calls, release = make_case(case)
    try:
        result = agent.run(case["request"])
        expected = case["baseline"]
        if expected["ok"]:
            assert result == expected
        else:
            assert not result["ok"]
            assert result["error"].startswith(expected["error_type"] + ":")
        if case["fixture"] != "invalid_arguments":
            assert len(calls) == 1
    finally:
        release.set()


def test_dataset_has_unique_ids_and_required_categories():
    assert len({case["id"] for case in CASES}) == len(CASES)
    assert all({"id", "category", "request", "expected_result", "fixture", "baseline"} <= case.keys() for case in CASES)
    assert {case["category"] for case in CASES} == {
        "correct_tool_response", "incorrect_calculation", "incorrect_lookup",
        "incomplete_response", "incorrect_valid_format", "invalid_tool_arguments",
        "temporary_execution_failure", "permanent_execution_failure", "tool_execution_timeout",
        "incorrect_tool_arguments",
    }


def test_validation_approaches():
    from validation import validate
    args = {"expression": "2 + 2"}
    assert validate("rule", "calculate", args, 5)
    assert not validate("independent", "calculate", args, 5)
    assert validate("independent", "calculate", args, 4)
    assert not validate("rule", "calculate", args, "4")
    assert not validate("rule", "lookup", {"key": "alpha"}, "")


def test_recovery_temporary_and_limits():
    calls = []
    def temporary(expression):
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("temporary")
        return 4
    agent = Agent(MockModel(), 1, {"calculate": temporary}, "independent", "retry", 3)
    assert agent.run("calculate 2 + 2")["result"] == 4
    assert agent.last_attempts == 1
    def wrong(expression):
        calls.append(1)
        return 5
    agent = Agent(MockModel(), 1, {"calculate": wrong}, "independent", "retry", 3)
    assert not agent.run("calculate 2 + 2")["ok"]
    assert agent.last_attempts == 3


def test_argument_correction_and_false_rejection_measurement():
    from benchmark import benchmark
    agent = Agent(FixedModel({"tool": "calculate", "arguments": {"unexpected": 1}}),
                  1, validation="independent", recovery="correct_arguments")
    assert agent.run("calculate 2 + 2")["result"] == 4
    good = next(case for case in CASES if case["id"] == "correct_calc")
    result = benchmark([good], "independent", "retry")
    assert result["correct_responses_evaluated"] == 1
    assert result["false_rejection_pct"] == 0


def test_benchmark_failure_fixtures_and_recovery():
    from benchmark import benchmark
    cases = {case["id"]: case for case in CASES}
    temporary = [cases["temporary_failure"]]
    assert benchmark(temporary, None, None)["correct"] == 0
    retry = benchmark(temporary, "independent", "retry")
    assert retry["correct"] == 1 and retry["max_recovery_attempts"] == 1
    assert benchmark(temporary, "independent", "retry")["correct"] == 1
    for case_id in ("invalid_arguments", "wrong_arguments"):
        case = [cases[case_id]]
        assert benchmark(case, "independent", "retry")["correct"] == 0
        assert benchmark(case, "independent", "correct_arguments")["correct"] == 1
    assert benchmark([cases["permanent_failure"]], "independent", "retry")["correct"] == 0
    assert benchmark([cases["wrong_calc"]], "independent", "retry")["max_recovery_attempts"] == 3


def test_fallback_recovers_failures_and_validates_result(monkeypatch):
    from benchmark import benchmark
    from fixtures import make_case
    import agent as agent_module
    cases = [case for case in CASES if case["fixture"] != "normal"]
    assert benchmark(cases, "independent", "fallback")["correct"] == len(cases)
    monkeypatch.setattr(agent_module, "TOOLS", {"calculate": lambda expression: 99})
    case = next(case for case in CASES if case["id"] == "wrong_calc")
    agent, _, release = make_case(case, "independent", "fallback")
    try:
        assert not agent.run(case["request"])["ok"]
        assert agent.last_attempts == 3
    finally:
        release.set()
    with pytest.raises(ValueError, match="requires independent validation"):
        Agent(MockModel(), 1, validation="rule", recovery="fallback")
