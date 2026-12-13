"""AST node classes, S-expression printer, and indented-tree printer."""
from dataclasses import dataclass, field, fields
from typing import Optional


class Node:
    line: int = 0


# ---- expressions -----------------------------------------------------------
@dataclass
class Literal(Node):
    value: object; line: int = 0

@dataclass
class Variable(Node):
    name: str; line: int = 0

@dataclass
class Unary(Node):
    op: str; operand: Node; line: int = 0

@dataclass
class Binary(Node):          # arithmetic, comparison, && and ||
    op: str; left: Node; right: Node; line: int = 0

@dataclass
class Ternary(Node):         # cond ? then : orelse
    cond: Node; then: Node; orelse: Node; line: int = 0

@dataclass
class Call(Node):
    callee: Node; args: list; line: int = 0

# ---- statements ------------------------------------------------------------
@dataclass
class Let(Node):
    name: str; init: Node; line: int = 0

@dataclass
class Assign(Node):
    name: str; value: Node; line: int = 0

@dataclass
class Print(Node):
    value: Node; line: int = 0

@dataclass
class ExprStmt(Node):
    expr: Node; line: int = 0

@dataclass
class Return(Node):
    value: Optional[Node]; line: int = 0

@dataclass
class Block(Node):
    body: list; line: int = 0

@dataclass
class If(Node):
    cond: Node; then: Block; orelse: Optional[Block]; line: int = 0

@dataclass
class While(Node):
    cond: Node; body: Block; line: int = 0

@dataclass
class DoWhile(Node):
    cond: Node; body: Block; line: int = 0

@dataclass
class Break(Node):
    line: int = 0

@dataclass
class Continue(Node):
    line: int = 0

@dataclass
class FnDecl(Node):
    name: str; params: list; body: Block; line: int = 0

@dataclass
class Program(Node):
    body: list; line: int = 0


# ---- printers --------------------------------------------------------------
def _children(node):
    """(label, value) pairs for every field except line."""
    return [(f.name, getattr(node, f.name)) for f in fields(node) if f.name != "line"]


def to_sexpr(node) -> str:
    """Compact one-line form: (Binary + (Variable a) (Variable b))"""
    if isinstance(node, Node):
        parts = [type(node).__name__]
        for _, v in _children(node):
            parts.append(to_sexpr(v))
        return "(" + " ".join(parts) + ")"
    if isinstance(node, list):
        return "[" + " ".join(to_sexpr(x) for x in node) + "]"
    return "nil" if node is None else repr(node)


def to_tree(node, prefix="", label="") -> str:
    """Indented tree, one node per line (good for screenshots / reports)."""
    if isinstance(node, list):
        out = [f"{prefix}{label}[]"] if label else []
        for x in node:
            out.append(to_tree(x, prefix + "  "))
        return "\n".join(out)
    if not isinstance(node, Node):
        return f"{prefix}{label}{node!r}"
    scalars = [(k, v) for k, v in _children(node) if not isinstance(v, (Node, list))]
    kids = [(k, v) for k, v in _children(node) if isinstance(v, (Node, list))]
    head = f"{prefix}{label}{type(node).__name__}"
    if scalars:
        head += " " + " ".join(f"{k}={v!r}" for k, v in scalars)
    out = [head]
    for k, v in kids:
        if isinstance(v, list):
            out.append(f"{prefix}  {k}:")
            out.extend(to_tree(x, prefix + "    ") for x in v)
        else:
            out.append(to_tree(v, prefix + "  ", f"{k}: "))
    return "\n".join(out)
