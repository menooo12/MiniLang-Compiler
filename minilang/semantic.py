"""Semantic analysis: names (scopes + symbol table) and types.

Input : AST from parser.py
Output: the same AST, annotated (node.type, node.symbol), the list of scopes
        (symbol tables), and a list of SemanticError (all of them, not just the first).

Types: int, float, string, bool, void (function returns nothing) and
       any (untyped parameters such as `n` in fib(n): compatible with everything).
"""
from dataclasses import dataclass
from . import ast_nodes as A

INT, FLOAT, STRING, BOOL, VOID, ANY = "int", "float", "string", "bool", "void", "any"


@dataclass
class Symbol:
    name: str
    kind: str          # "var" | "param" | "fn"
    type: str          # for fn: "fn"
    line: int
    arity: int = 0     # functions only
    ret: str = ANY     # functions only: inferred return type
    used: bool = False # set to True when the name is READ (writes do not count)


class Scope:
    def __init__(self, name, parent=None):
        self.name, self.parent, self.syms = name, parent, {}
        self.depth = 0 if parent is None else parent.depth + 1

    def declare(self, sym: Symbol) -> bool:
        if sym.name in self.syms:
            return False
        self.syms[sym.name] = sym
        return True

    def lookup(self, name):                 # current scope first, then outward
        s = self
        while s is not None:
            if name in s.syms:
                return s.syms[name]
            s = s.parent
        return None


@dataclass
class SemanticError:
    line: int
    message: str

    def __str__(self):
        return f"line {self.line}: {self.message}"


def is_num(t):
    return t in (INT, FLOAT, ANY)


def assignable(target, value):
    return target == value or ANY in (target, value) or (target == FLOAT and value == INT)


class Checker:
    def __init__(self):
        self.errors, self.warnings, self.scope, self.scopes = [], [], None, []
        self.fn_returns = None              # None = not inside a function
        self.loop_depth = 0                 # break/continue are only legal inside a loop

    # ---- helpers -----------------------------------------------------------
    def error(self, node, msg):
        self.errors.append(SemanticError(node.line, msg))

    def push(self, name):
        self.scope = Scope(name, self.scope)
        self.scopes.append(self.scope)

    def pop(self):
        for sym in self.scope.syms.values():          # scope is closing: look for unused variables
            if sym.kind == "var" and not sym.used:
                self.warnings.append(SemanticError(sym.line, f"'{sym.name}' is never used"))
        self.scope = self.scope.parent

    def visit(self, node):
        return getattr(self, "visit_" + type(node).__name__)(node)

    def expr(self, node):                   # visit an expression, remember its type
        node.type = self.visit(node)
        return node.type

    def condition(self, node, kw):
        t = self.expr(node)
        if t not in (BOOL, ANY):
            self.error(node, f"{kw} condition must be bool, found {t}")

    # ---- program / declarations --------------------------------------------
    def visit_Program(self, node):
        self.push("global")
        for d in node.body:
            self.visit(d)
        self.pop()

    def visit_FnDecl(self, node):
        sym = Symbol(node.name, "fn", "fn", node.line, arity=len(node.params))
        if not self.scope.declare(sym):
            self.error(node, f"'{node.name}' already declared in this scope "
                             f"(line {self.scope.syms[node.name].line})")
        node.symbol = sym                    # declared BEFORE the body: recursion works
        outer, self.fn_returns = self.fn_returns, []
        outer_loop, self.loop_depth = self.loop_depth, 0
        self.push(f"fn {node.name}")
        node.param_symbols = []              # the IR generator needs the parameter symbols
        for p in node.params:
            ps = Symbol(p, "param", ANY, node.line)
            if not self.scope.declare(ps):
                self.error(node, f"duplicate parameter '{p}'")
            node.param_symbols.append(ps)
        for st in node.body.body:            # params and body share one scope
            self.visit(st)
        self.pop()
        rets, self.fn_returns = self.fn_returns, outer
        self.loop_depth = outer_loop
        sym.ret = VOID if not rets else (rets[0] if all(r == rets[0] for r in rets) else ANY)

    # ---- statements --------------------------------------------------------
    def visit_Block(self, node):
        self.push("block")
        for st in node.body:
            self.visit(st)
        self.pop()

    def visit_Let(self, node):
        t = self.expr(node.init)             # init first: `let a = a;` sees the OUTER a
        if t == VOID:
            self.error(node, "initializer is a call that returns no value")
            t = ANY
        sym = Symbol(node.name, "var", t, node.line)
        if not self.scope.declare(sym):
            self.error(node, f"'{node.name}' already declared in this scope "
                             f"(line {self.scope.syms[node.name].line})")
        node.symbol, node.type = sym, t

    def visit_Assign(self, node):
        vt = self.expr(node.value)
        sym = self.scope.lookup(node.name)
        node.type = vt
        if sym is None:
            self.error(node, f"undefined name '{node.name}'")
            return
        node.symbol = sym
        if sym.kind == "fn":
            self.error(node, f"cannot assign to function '{node.name}'")
        elif not assignable(sym.type, vt):
            self.error(node, f"cannot assign {vt} to '{node.name}' ({sym.type})")
        else:
            node.type = sym.type

    def visit_Print(self, node):
        if self.expr(node.value) == VOID:
            self.error(node, "cannot print a call that returns no value")

    def visit_ExprStmt(self, node):
        self.expr(node.expr)

    def visit_Return(self, node):
        if self.fn_returns is None:
            self.error(node, "'return' outside of a function")
        t = VOID if node.value is None else self.expr(node.value)
        if self.fn_returns is not None:
            self.fn_returns.append(t)

    def visit_If(self, node):
        self.condition(node.cond, "if")
        self.visit(node.then)
        if node.orelse:
            self.visit(node.orelse)

    def visit_While(self, node):
        self.condition(node.cond, "while")
        self.loop_depth += 1
        self.visit(node.body)
        self.loop_depth -= 1

    def visit_DoWhile(self, node):
        self.loop_depth += 1
        self.visit(node.body)
        self.loop_depth -= 1
        self.condition(node.cond, "do-while")

    def visit_Break(self, node):
        node.type = VOID
        if self.loop_depth == 0:
            self.error(node, "'break' outside of a loop")

    def visit_Continue(self, node):
        node.type = VOID
        if self.loop_depth == 0:
            self.error(node, "'continue' outside of a loop")

    # ---- expressions: each returns its type --------------------------------
    def visit_Literal(self, node):
        v = node.value
        if isinstance(v, bool):              # check bool BEFORE int (bool is an int in Python)
            return BOOL
        return INT if isinstance(v, int) else FLOAT if isinstance(v, float) else STRING

    def visit_Variable(self, node):
        sym = self.scope.lookup(node.name)
        if sym is None:
            self.error(node, f"undefined name '{node.name}'")
            return ANY                       # ANY avoids a cascade of follow-up errors
        node.symbol = sym
        sym.used = True                      # a Variable node is a READ
        return sym.type

    def visit_Unary(self, node):
        t = self.expr(node.operand)
        if node.op == "-":
            if is_num(t):
                return t
            self.error(node, f"cannot apply '-' to {t}")
            return ANY
        if t not in (BOOL, ANY):
            self.error(node, f"cannot apply '!' to {t}")
        return BOOL

    def visit_Ternary(self, node):
        self.condition(node.cond, "ternary")
        at, bt = self.expr(node.then), self.expr(node.orelse)
        if at == bt:
            return at
        if ANY in (at, bt):
            return ANY
        if is_num(at) and is_num(bt):
            return FLOAT if FLOAT in (at, bt) else INT
        self.error(node, f"ternary branches have different types ({at} and {bt})")
        return ANY

    def visit_Binary(self, node):
        op = node.op
        lt, rt = self.expr(node.left), self.expr(node.right)
        if op in ("&&", "||"):
            if lt not in (BOOL, ANY) or rt not in (BOOL, ANY):
                self.error(node, f"'{op}' needs bool operands, found {lt} and {rt}")
            return BOOL
        if op in ("==", "!="):
            if not (lt == rt or ANY in (lt, rt) or (is_num(lt) and is_num(rt))):
                self.error(node, f"cannot compare {lt} with {rt}")
            return BOOL
        if op in ("<", "<=", ">", ">="):
            if not (is_num(lt) and is_num(rt)):
                self.error(node, f"cannot apply '{op}' to {lt} and {rt}")
            return BOOL
        if op == "%":
            if ANY in (lt, rt):
                return ANY
            if lt != INT or rt != INT:
                self.error(node, f"'%' needs int operands, found {lt} and {rt}")
                return ANY
            return INT
        # arithmetic: + - * / **
        if op == "+" and STRING in (lt, rt) and {lt, rt} <= {STRING, ANY}:
            return STRING
        if is_num(lt) and is_num(rt):
            if ANY in (lt, rt):
                return ANY
            return FLOAT if FLOAT in (lt, rt) else INT
        self.error(node, f"cannot apply '{op}' to {lt} and {rt}")
        return ANY

    def visit_Call(self, node):
        if not isinstance(node.callee, A.Variable):
            self.error(node, "only named functions can be called")
            return ANY
        self.expr(node.callee)               # resolves the name (reports if undefined)
        for a in node.args:
            self.expr(a)
        sym = getattr(node.callee, "symbol", None)
        if sym is None:
            return ANY
        if sym.kind != "fn":
            self.error(node, f"'{sym.name}' is not a function")
            return ANY
        if len(node.args) != sym.arity:
            self.error(node, f"'{sym.name}' expects {sym.arity} argument(s), got {len(node.args)}")
        return sym.ret


def analyze(program: A.Program, warnings=None):
    """Returns (errors, scopes). The program is annotated in place.
    Pass a list as `warnings` to also receive the unused-variable warnings."""
    c = Checker()
    c.visit(program)
    if warnings is not None:
        warnings.extend(c.warnings)
    return c.errors, c.scopes


# ---- printers ----------------------------------------------------------------
def format_scopes(scopes) -> str:
    out = []
    for sc in scopes:
        if not sc.syms and sc.name != "global":
            continue
        out.append(f"{'  ' * sc.depth}[{sc.name}]")
        for s in sc.syms.values():
            extra = f"  ({s.arity} param(s), returns {s.ret})" if s.kind == "fn" else ""
            out.append(f"{'  ' * sc.depth}  {s.name:<8} {s.kind:<6} {s.type:<6} line {s.line}{extra}")
    return "\n".join(out)


def _note(node):
    parts = []
    t = getattr(node, "type", None)
    if t:
        parts.append(f": {t}")
    sym = getattr(node, "symbol", None)
    if sym:
        parts.append(f"[{sym.kind} '{sym.name}', declared line {sym.line}]")
    return " ".join(parts)


def to_checked_tree(node, prefix="", label="") -> str:
    """Like to_tree(), but every expression shows its type and every name its symbol."""
    if isinstance(node, list):
        return "\n".join(to_checked_tree(x, prefix + "  ") for x in node)
    if not isinstance(node, A.Node):
        return f"{prefix}{label}{node!r}"
    kids = [(k, v) for k, v in A._children(node) if isinstance(v, (A.Node, list))]
    scalars = [(k, v) for k, v in A._children(node) if not isinstance(v, (A.Node, list))]
    head = f"{prefix}{label}{type(node).__name__}"
    if scalars:
        head += " " + " ".join(f"{k}={v!r}" for k, v in scalars)
    note = _note(node)
    out = [head + ("   " + note if note else "")]
    for k, v in kids:
        if isinstance(v, list):
            out.append(f"{prefix}  {k}:")
            out.extend(to_checked_tree(x, prefix + "    ") for x in v)
        else:
            out.append(to_checked_tree(v, prefix + "  ", f"{k}: "))
    return "\n".join(out)
