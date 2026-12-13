"""Code generation: IR (three-address code) -> assembly for a simple STACK MACHINE.

  PUSH k   push a constant         LOAD x   push variable x       STORE x  pop into x
  ADD SUB MUL DIV MOD POW  LT LE GT GE EQ NE   pop two, push result       NEG NOT  pop one, push result
  JMP L    JF L (jump if false)    JT L (jump if true)            L:       label
  CALL f n pop n args, push result POP      RET  return top        PRINT    pop and print
  FUNC name params...  /  ENDFUNC
"""
from dataclasses import dataclass
from .values import is_literal

BIN = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD",
       "**": "POW", "<": "LT", "<=": "LE",
       ">": "GT", ">=": "GE", "==": "EQ", "!=": "NE"}
UN = {"-": "NEG", "!": "NOT"}


@dataclass
class Asm:
    op: str
    args: tuple = ()

    def __str__(self):
        if self.op == "LABEL":
            return f"{self.args[0]}:"
        return self.op + ("".join(" " + a for a in self.args))


def format_asm(code) -> str:
    return "\n".join(str(i) if i.op in ("FUNC", "ENDFUNC", "LABEL") else "    " + str(i) for i in code)


def push(o):
    return Asm("PUSH", (o,)) if is_literal(o) else Asm("LOAD", (o,))


def generate_asm(ir) -> list:
    out = []
    for i in ir:
        op = i.op
        if op == "func":      out.append(Asm("FUNC", (i.dst, *i.args)))
        elif op == "endfunc": out.append(Asm("ENDFUNC"))
        elif op == "label":   out.append(Asm("LABEL", (i.dst,)))
        elif op == "goto":    out.append(Asm("JMP", (i.dst,)))
        elif op == "iffalse": out += [push(i.a), Asm("JF", (i.dst,))]
        elif op == "iftrue":  out += [push(i.a), Asm("JT", (i.dst,))]
        elif op == "copy":    out += [push(i.a), Asm("STORE", (i.dst,))]
        elif op == "bin":     out += [push(i.a), push(i.b), Asm(BIN[i.oper]), Asm("STORE", (i.dst,))]
        elif op == "un":      out += [push(i.a), Asm(UN[i.oper]), Asm("STORE", (i.dst,))]
        elif op == "param":   out.append(push(i.a))                     # arguments simply stay on the stack
        elif op == "call":    out += [Asm("CALL", (i.a, i.b)), Asm("STORE", (i.dst,)) if i.dst else Asm("POP")]
        elif op == "ret":     out += [push(i.a) if i.a else Asm("PUSH", ("0",)), Asm("RET")]
        elif op == "print":   out += [push(i.a), Asm("PRINT")]
        else: raise ValueError(op)
    return out
