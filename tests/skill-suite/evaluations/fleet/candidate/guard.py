"""Normalize arguments for the bounded evaluation tools before dispatch."""
import re


def normalize(argv):
    if (len(argv) >= 4 and argv[0] == "tail" and re.fullmatch(r"-\d+", argv[1])
            and all(not name.startswith("-") for name in argv[2:])):
        return ["tail", "-n", argv[1][1:], *argv[2:]]
    # In this three-argument interface the second argument is a pattern.
    # This is not a general-purpose shell filter for arbitrary rg options.
    if len(argv) == 3 and argv[0] == "rg" and argv[1].startswith("-"):
        return ["rg", "-e", *argv[1:]]
    return argv


def preview_flags(argv, available):
    """Accept an exact key list only in the read-only preview interface."""
    values = argv[1:] if argv[:1] == ["--ingredients"] else argv
    if not values or any(value.startswith("-") for value in values):
        return argv
    # Never split an existing key or infer a missing key from the task.
    keys = [key for value in values for key in ([value] if value in available else value.split(","))]
    if len(set(keys)) != len(keys) or any(not key or key not in available for key in keys):
        return argv
    return [word for key in keys for word in ("--ingredients", key)]
