# Seed library agent practice

This standalone Python project uses local synthetic data to show how a tool can
finish successfully and still return a wrong answer. It uses Python 3.10 or
later. The CLI uses the standard library and the test suite uses pytest.

## Run it

From the workspace root, enter the practice directory and run these commands.

```sh
cd practice
python -m pip install -r requirements.txt
python agent.py "count 7 13"
python agent.py --mode baseline "bin silver-fern"
python agent.py --mode structural "bin silver-fern"
python agent.py --mode independent "bin silver-fern"
python agent.py --mode independent "bin moon-reed"
python -m pytest -q test_agent.py
```

Set `validation_mode` in `config.json` to `baseline`, `structural`, or
`independent`. The CLI's `--mode` option overrides the file. To use a different
file, supply `--config PATH`.

## Execution and validation

The deterministic command parser selects a tool and supplies its arguments.
The agent calls the tool once. A raised exception becomes an `execution_error`
with its type and message. A returned value goes through the configured
validation mode.

- **Baseline** accepts any returned value and records that it is unverified.
- **Structural** checks that a seed total is a nonnegative integer (excluding
  booleans) or that a bin code has one uppercase letter and two ASCII digits.
  These checks are inexpensive and can detect format errors using the value alone.
- **Independent** applies the same structural checks, then computes the total
  by repeated addition and compares lookup answers against a separately
  maintained synthetic audit snapshot. Repeated addition uses the original
  inputs and avoids calling the multiplication tool. The parser bounds the
  tray count to keep that computation small. Verification depends on the
  correctness and coverage of the reference.

An arithmetic regression fixture returns 84 for 7 trays of 13. The value
passes the integer check, and independent verification computes 91. The
working catalog likewise returns the plausible code B04 for silver-fern,
while the audit snapshot gives B07. Moon-reed has a working catalog entry
and is absent from the audit snapshot, so the evidence is inconclusive.

## Read the outcome

`Result` is a frozen dataclass. Its `Outcome` enum gives callers a stable
value to branch on. The `observed` field records the raw tool response for
diagnostics, `expected` is populated when a trusted comparison is made,
and `error` carries details for request and execution failures. The
`message` field explains a mismatch or an unavailable reference. It is
`null` for baseline, structural, and other outcomes.

| Outcome | Meaning |
| --- | --- |
| `accepted_unverified` | The tool returned a value and baseline accepted it. |
| `structurally_valid` | The response meets the tool's format rules. |
| `verified` | The response matches the independent reference. |
| `mismatch` | The trusted reference confirms that the response is wrong. For silver-fern, the message identifies expected bin B07 and received bin B04. |
| `reference_unavailable` | The response passed the format rules and the audit entry is missing. The message is “Unable to verify: trusted reference data is unavailable” and `expected` is `null`. |
| `invalid_format` | The response failed a structural rule. |
| `execution_error` | The tool raised an exception. |
| `invalid_request` | The command parser rejected the request. |

The CLI prints the result as JSON. It exits with status 0 for the first
three outcomes and status 1 for the other outcomes, including inconclusive
verification. Read the outcome field to distinguish those cases.

## Tests

`test_cases.json` defines 11 scenarios, and pytest runs each under all three
modes. The scenarios cover correct values, silent arithmetic and lookup
errors, a zero-tray regression, missing audit data, malformed responses,
a missing working record, and a simulated tool exception. Each scenario
asserts one tool call and checks the outcome, the observed value and type,
and any expected value, explanatory message, or error details. Separate tests exercise config
loading and invalid requests. Fault fixtures are deterministic and the
verifier never consumes their expected test values.

## Exercises

1. Add a scenario where the lookup tool returns a lowercase bin code.
   Predict the outcome in each mode before running the tests.
2. Add an audited record with a matching working entry, then change only
   the working entry and assert the new independent outcome.
3. Add a zero-seeds-per-tray regression scenario. Inject an off-by-one
   result and assert which modes accept it.
