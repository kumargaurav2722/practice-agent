# Evaluation report

## Objective and baseline

Compare validation and recovery against targets of 90% success, at most 5% false rejection, p95 at most 2 seconds and at most three recovery attempts. The previous shortened benchmark ignored scenario fixtures and therefore measured ordinary successful calls, falsely suggesting all configurations solved the injected failures.

## Method

Twelve dataset scenarios run for every configuration, each with fresh test-only fixture state. They include persistent incorrect results, malformed and valid-but-wrong arguments, a temporary failure that succeeds on the next call, permanent failure and timeout. Expected answers score observations and final outputs only; fixtures and runtime validation do not use them. Each call uses a 0.01-second timeout. End-to-end duration uses `perf_counter`; p95 is nearest rank. False rejection is the fraction of correct observed tool responses rejected, including retries. Python 3.12.16; one run per scenario, so timings and rejection estimates are noisy.

## Results

| Configuration | Correct / total | Success | False rejection (rejected/evaluated) | P95 seconds | Max retries | Meets targets |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | 3/12 | 25.0% | N/A | 0.012626 | 0 | No |
| A | 4/12 | 33.3% | 0.0% (0/4) | 0.050440 | 3 | No |
| B | 5/12 | 41.7% | 0.0% (0/5) | 0.050386 | 3 | No |
| C | 4/12 | 33.3% | 0.0% (0/4) | 0.048297 | 3 | No |
| D | 6/12 | 50.0% | 0.0% (0/6) | 0.050485 | 3 | No |
| E | 12/12 | 100.0% | 0.0% (0/12) | 0.012729 | 1 | Yes |

A and B use rules; C, D and E use independent checks. A and C retry the same arguments; B and D reparse the request; E reparses and invokes the built-in local fallback. Baseline disables both. E met all targets on this dataset, recovering 12/12 with at most one retry. This depends on the injected failing tools being separate from the healthy local fallback. It does not demonstrate recovery when the built-in fallback itself is faulty or unavailable. The fallback and independent validation are the current default.

## Regression and limitations

`../agent-venv/bin/python -m pytest -q`: 34 passed. A timeout does not cancel its background thread, and retries may repeat side effects. Independent lookup shares synthetic data with the tool. Exact comparison of selected arguments against the mock parser can reject semantically equivalent argument representations, and assumes this command syntax. Results describe a small synthetic, single-run dataset, not production performance.
