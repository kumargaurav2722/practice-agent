# Minimal reliability experiment agent

A small Python 3.12 agent for experimenting with tool execution and failures. It uses only synthetic, in-memory records and a deterministic mock model; it makes no external API calls. Validation and bounded recovery can be configured or disabled to reproduce the original baseline.

## Setup (macOS)

Install Python 3.12, then from this directory:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

```sh
python agent.py "calculate 2 + 3 * 4"
python agent.py "lookup alpha"
python agent.py "uppercase Hello world"
python agent.py "word_count one two three"
python agent.py "calculate 1 / 0"
python -m pytest -q
```

The mock understands these explicit commands, not arbitrary natural language. It supports arithmetic with numbers, parentheses, `+`, `-`, `*`, `/`, and unary signs. Lookup keys are `alpha` and `beta`. Results are JSON on stdout; basic logs go to stderr. A failure returns JSON containing the exception type and message and a nonzero exit status. An alternate config can be supplied with `--config path/to/config.json`.

## Design and files

- `agent.py`: `Model` protocol, deterministic `MockModel`, agent flow, CLI and config loading. The agent selects a tool, executes it with a timeout, and optionally validates and retries its result. To experiment with another model, implement `select_tool(request)` returning `{"tool": "name", "arguments": {...}}` and pass it to `Agent`; no real LLM adapter is included. `model.name` is descriptive metadata, while `model.provider` selects the supported mock provider.
- `tools.py`: arithmetic evaluator, synthetic lookup, and text operations, registered by name. Arithmetic uses a restricted AST rather than `eval`.
- `config.json`: mock model settings and tool execution timeout in seconds.
- `test_agent.py`: pytest checks normal operations and errors, and runs the dataset using deterministic injected tools and model selections. These fixtures are test-only and do not change normal tools. The baseline tests assert that injected tools are called once.
- `test_cases.json`: scenarios consumed by the pytest suite. Each has a unique `id`, `category`, input `request`, independently specified `expected_result`, fixture name, and `baseline` response. The expected result describes the correct answer even when a simulated tool fails; baseline describes what the agent reports with validation and recovery disabled. For error cases it records the exception type. Fixtures cover wrong calculations and lookups, incomplete answers, a string in place of a numeric answer, invalid arguments, temporary and permanent failures, and timeouts.
- `requirements.txt`: pytest, the only third-party dependency; the application itself uses the standard library.

The timeout applies only to tool execution, not model selection. It stops waiting but cannot terminate the daemon thread running a tool; a timed-out tool can continue and produce side effects until it finishes or the process exits. Use only trusted, short-lived local tools for this baseline. Error messages are reported directly for learning and may contain tool details. This is not a production security boundary or a sandbox for untrusted tools.

## Current limitations

With validation and recovery disabled, the agent accepts any string or finite number returned by a tool and reports failures without retrying. Rule validation can still accept incorrect or incomplete values; independent verification has the limitations described below. The temporary and permanent failure labels describe test fixtures; the agent does not distinguish them. Expected answers are test data, not checks performed by the agent.

## Validation, recovery and benchmarking

`config.json` selects `validation` as `null`, `rule`, or `independent`, and `recovery` as `null`, `retry`, `correct_arguments`, or `fallback`. Set `max_recovery_attempts` from 0 to 3. Set both methods to `null` to reproduce the original baseline. The default uses independent verification and `fallback`: it reparses the request and calls the built-in local tool registry when the selected tool fails or produces an invalid result. The fallback result must pass independent validation. This only provides an alternative when the selected tool differs from the healthy built-in registry; if the built-in tool itself is faulty or unavailable, fallback may also fail. The parser cannot fix arbitrary model choices or malformed requests.

```sh
../agent-venv/bin/python -m pytest -q
../agent-venv/bin/python benchmark.py
```

The benchmark injects the fixture named by each case, with fresh state for each configuration and case. Temporary failure succeeds on the next call; wrong responses, permanent failure and timeout persist. An additional case selects valid but wrong calculation arguments. Independent validation checks that selected tool and arguments match the original command as parsed by `MockModel` before accepting a result. Run from this directory with `../agent-venv/bin/python benchmark.py` and `../agent-venv/bin/python -m pytest -q`.

Each request uses a 0.01-second timeout. P95 uses nearest rank, ceil(0.95 × number of requests); the sample is small and timings are noisy. False rejection counts correct tool responses rejected divided by correct responses evaluated, including retries. The dataset's expected result is used only for benchmark scoring. The timeout stops waiting, not the background tool threads; retrying can leave multiple calls running. The lookup validator shares synthetic reference data with the tool, and exact argument matching can reject semantically equivalent arguments.

The benchmark adds configuration E (independent validation plus fallback). Its injected faulty tools are separate from the healthy built-in registry, so E tests recovery when a trusted local alternative exists. In normal operation the default selected and fallback tools use the same registry, and a defect shared by both will not be repaired.
