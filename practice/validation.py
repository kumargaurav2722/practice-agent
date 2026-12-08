"""Structural checks and reference comparisons for seed library responses."""

import re
from dataclasses import dataclass
from enum import Enum


class Mode(str, Enum):
    BASELINE = "baseline"
    STRUCTURAL = "structural"
    INDEPENDENT = "independent"


class Outcome(str, Enum):
    ACCEPTED_UNVERIFIED = "accepted_unverified"
    STRUCTURALLY_VALID = "structurally_valid"
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    REFERENCE_UNAVAILABLE = "reference_unavailable"
    INVALID_FORMAT = "invalid_format"
    EXECUTION_ERROR = "execution_error"
    INVALID_REQUEST = "invalid_request"


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    observed: object = None
    expected: int | str | None = None
    error: str | None = None
    message: str | None = None


# Synthetic audit snapshot maintained separately from the working catalog.
AUDITED_BINS = {"copper-lark": "C12", "silver-fern": "B07"}
BIN_CODE = re.compile(r"[A-Z][0-9]{2}")


def validate(mode: Mode, tool: str, arguments: dict, observed: object) -> Result:
    if mode is Mode.BASELINE:
        return Result(Outcome.ACCEPTED_UNVERIFIED, observed)

    if tool == "seed_total":
        valid = type(observed) is int and observed >= 0
    else:
        valid = isinstance(observed, str) and BIN_CODE.fullmatch(observed) is not None
    if not valid:
        return Result(Outcome.INVALID_FORMAT, observed)
    if mode is Mode.STRUCTURAL:
        return Result(Outcome.STRUCTURALLY_VALID, observed)

    if tool == "seed_total":
        expected = sum(arguments["seeds_per_tray"] for _ in range(arguments["trays"]))
    else:
        expected = AUDITED_BINS.get(arguments["name"])
    if expected is None:
        return Result(
            Outcome.REFERENCE_UNAVAILABLE,
            observed,
            message="Unable to verify: trusted reference data is unavailable",
        )
    if observed == expected:
        return Result(Outcome.VERIFIED, observed, expected)
    return Result(
        Outcome.MISMATCH,
        observed,
        expected,
        message=f"Trusted reference confirms a mismatch: expected {expected!r}, received {observed!r}.",
    )
