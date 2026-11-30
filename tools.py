"""Small, local tools operating only on synthetic data."""

import ast
import operator
from typing import Any

SAMPLE_DATA = {"alpha": "Synthetic record Alpha", "beta": "Synthetic record Beta"}
_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv}


def calculate(expression: str) -> float | int:
    """Evaluate a simple arithmetic expression without executing Python code."""
    if not isinstance(expression, str) or len(expression) > 200:
        raise ValueError("expression must be a string of at most 200 characters")
    def evaluate(node: ast.AST) -> float | int:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](evaluate(node.left), evaluate(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        raise ValueError("only numbers and +, -, *, / are supported")
    return evaluate(ast.parse(expression, mode="eval").body)


def lookup(key: str) -> str:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("key must be a nonempty string")
    try:
        return SAMPLE_DATA[key.strip().lower()]
    except KeyError as exc:
        raise ValueError(f"no record found for {key!r}") from exc


def process_text(text: str, operation: str) -> str | int:
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if operation == "uppercase":
        return text.upper()
    if operation == "word_count":
        return len(text.split())
    raise ValueError("operation must be uppercase or word_count")


TOOLS: dict[str, Any] = {"calculate": calculate, "lookup": lookup, "process_text": process_text}
