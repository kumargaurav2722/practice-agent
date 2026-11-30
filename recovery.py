"""Bounded retries, optionally rebuilding arguments from the original request."""


def recover(execute, validate, request, name, arguments, strategy, limit, model):
    if strategy not in ("retry", "correct_arguments", "fallback"):
        raise ValueError("unknown recovery strategy")
    for attempt in range(1, limit + 1):
        current = arguments
        if strategy in ("correct_arguments", "fallback"):
            try:
                selection = model.select_tool(request)
                if selection.get("tool") == name and isinstance(selection.get("arguments"), dict):
                    current = selection["arguments"]
            except (ValueError, TypeError, AttributeError):
                pass
        try:
            result = execute(name, current)
            if validate(name, current, result):
                return result, attempt, None
            error = ValueError("tool response failed validation")
        except Exception as exc:
            error = exc
    return None, limit, error
