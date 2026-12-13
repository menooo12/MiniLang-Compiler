"""Shared helpers for literals and operators (used by the optimizer and both interpreters)."""
import math


class VMError(Exception):
    pass


def is_literal(o) -> bool:
    """Operand text: 5  1.5  -3  "text"  true  false  are literals; everything else is a name."""
    return (o in ("true", "false") or o[0] == '"' or o[0].isdigit()
            or (o[0] == "-" and len(o) > 1 and o[1].isdigit()))


def parse_literal(o):
    if o == "true":  return True
    if o == "false": return False
    if o[0] == '"':  return o[1:-1]
    return float(o) if "." in o else int(o)


def format_literal(v) -> str:
    """Python value -> operand text. Raises ValueError for values we do not want to write (inf, 1e-05)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    text = repr(v)
    if isinstance(v, float) and ("e" in text or "n" in text):
        raise ValueError(text)
    return text


def binary_op(op, a, b):
    if op == "+":  return a + b
    if op == "-":  return a - b
    if op == "*":  return a * b
    if op == "/":
        if b == 0:
            raise VMError("division by zero")
        return math.trunc(a / b) if type(a) is int and type(b) is int else a / b
    if op == "%":
        if b == 0:
            raise VMError("modulo by zero")
        return a % b
    if op == "**":
        return a ** b
    return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b,
            "==": a == b, "!=": a != b}[op]


def unary_op(op, a):
    return (not a) if op == "!" else -a


def show(v) -> str:
    return "true" if v is True else "false" if v is False else str(v)
