import json
from pathlib import Path

import pytest

from agent import Agent, load_agent
from tools import TOOLS
from validation import Mode, Outcome


CASES = json.loads(Path(__file__).with_name("test_cases.json").read_text(encoding="utf-8"))
DEFAULT_OUTCOMES = {
    Mode.BASELINE: Outcome.ACCEPTED_UNVERIFIED,
    Mode.STRUCTURAL: Outcome.STRUCTURALLY_VALID,
    Mode.INDEPENDENT: Outcome.VERIFIED,
}


@pytest.mark.parametrize("mode", list(Mode), ids=lambda mode: mode.value)
@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_scenario(case, mode):
    calls = []

    def observe_call(tool):
        def execute(**arguments):
            calls.append(tool)
            if case.get("simulate_error"):
                raise RuntimeError("simulated tool failure")
            if "simulate_return" in case:
                return case["simulate_return"]
            return TOOLS[tool](**arguments)
        return execute

    agent = Agent(mode, {tool: observe_call(tool) for tool in TOOLS})
    result = agent.run(case["request"])
    expected_tool = "seed_total" if case["request"].startswith("count ") else "find_bin"
    assert calls == [expected_tool]

    if "error_type" in case:
        assert result.outcome is Outcome.EXECUTION_ERROR
        assert result.error.startswith(case["error_type"] + ":")
        assert result.observed is None
        assert result.expected is None
        assert result.message is None
        return

    expected_outcome = Outcome(case.get(mode.value, DEFAULT_OUTCOMES[mode]))
    assert result.outcome is expected_outcome
    assert type(result.observed) is type(case["observed"])
    assert result.observed == case["observed"]
    expected_value = case.get("expected") if mode is Mode.INDEPENDENT else None
    assert result.expected == expected_value
    assert result.error is None
    expected_message = case.get("independent_message") if mode is Mode.INDEPENDENT else None
    assert result.message == expected_message


@pytest.mark.parametrize("mode", list(Mode), ids=lambda mode: mode.value)
def test_load_config(tmp_path, mode):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"validation_mode": mode.value}), encoding="utf-8")
    assert load_agent(config_path).mode is mode


def test_invalid_config_mode(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text('{"validation_mode": "typo"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_agent(config_path)


def test_invalid_request():
    assert Agent(Mode.INDEPENDENT, tools={}).run("count -1 13").outcome is Outcome.INVALID_REQUEST
