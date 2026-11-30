"""Check response types and optionally verify answers independently."""
import ast
import operator
from tools import SAMPLE_DATA

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
def evaluate(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
        return evaluate(node.operand) * (1 if isinstance(node.op, ast.UAdd) else -1)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.left), evaluate(node.right))
    raise ValueError("unsupported expression")
def validate(method, name, arguments, result):
    if method is None: return True
    if name == "calculate": valid = type(result) in (int, float)
    elif name == "lookup": valid = isinstance(result, str) and bool(result.strip())
    elif name == "process_text" and arguments.get("operation") == "word_count": valid = type(result) is int and result >= 0
    elif name == "process_text": valid = isinstance(result, str) and bool(result or not arguments.get("text"))
    else: return False
    if not valid or method == "rule": return valid
    if method != "independent": raise ValueError("unknown validation method")
    try:
        if name == "calculate": return result == evaluate(ast.parse(arguments["expression"], mode="eval").body)
        if name == "lookup": return result == SAMPLE_DATA[arguments["key"].strip().lower()]
        text = arguments["text"]
        return result == (text.upper() if arguments["operation"] == "uppercase" else len(text.split()))
    except (KeyError, TypeError, ValueError, SyntaxError, ZeroDivisionError): return False
