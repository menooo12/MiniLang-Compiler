"""IR optimizer: small passes over the three-address code, repeated until nothing changes.

  fold_and_propagate   2 + 3 -> 5,  y = x; print y -> print x      (inside one basic block)
  simplify_branches    ifFalse true goto L -> (nothing),  ifFalse false goto L -> goto L
  remove_unreachable   code after goto / return, up to the next label
  remove_unused_labels / remove_jump_to_next
  remove_dead_assignments   assignments whose variable is never read anywhere

Relies on IR names being unique per program (irgen.py guarantees it).
"""
from dataclasses import replace
from .irgen import Instr
from .values import VMError, is_literal, parse_literal, format_literal, binary_op, unary_op

JUMPS = ("goto", "iffalse", "iftrue")


def reads_of(ins):
    """Operands this instruction reads (call's b is an argument COUNT, not an operand)."""
    if ins.op in ("copy", "un", "iffalse", "iftrue", "param", "ret", "print"):
        return [ins.a] if ins.a is not None else []
    if ins.op == "bin":
        return [ins.a, ins.b]
    return []


# ---- pass 1: constant folding + propagation ------------------------------------------
def fold_and_propagate(code):
    out, env = [], {}                       # env: name -> literal or other name it currently equals

    def kill(name):                         # `name` is being overwritten: forget what we knew about it
        env.pop(name, None)
        for k in [k for k, v in env.items() if v == name]:
            del env[k]

    for ins in code:
        if ins.op in ("func", "label"):     # a label can be reached from elsewhere: forget everything
            env.clear()
            out.append(ins)
            continue
        ins = replace(ins)
        if ins.op in ("copy", "un", "iffalse", "iftrue", "param", "ret", "print"):
            ins.a = env.get(ins.a, ins.a)
        elif ins.op == "bin":
            ins.a, ins.b = env.get(ins.a, ins.a), env.get(ins.b, ins.b)
        try:                                # constant folding
            if ins.op == "bin" and is_literal(ins.a) and is_literal(ins.b):
                v = binary_op(ins.oper, parse_literal(ins.a), parse_literal(ins.b))
                ins = Instr("copy", dst=ins.dst, a=format_literal(v))
            elif ins.op == "un" and is_literal(ins.a):
                ins = Instr("copy", dst=ins.dst, a=format_literal(unary_op(ins.oper, parse_literal(ins.a))))
        except (VMError, ValueError, TypeError):
            pass                            # e.g. 1 / 0: leave it for run time
        if ins.op == "call":
            env.clear()                     # the callee may change global variables
        elif ins.op in ("copy", "bin", "un") and ins.dst:
            kill(ins.dst)
            if ins.op == "copy" and ins.a != ins.dst:
                env[ins.dst] = ins.a
        out.append(ins)
    return out


# ---- pass 2: constant conditions -----------------------------------------------------
def simplify_branches(code):
    out = []
    for ins in code:
        if ins.op in ("iffalse", "iftrue") and is_literal(ins.a):
            v = bool(parse_literal(ins.a))
            jumps = (not v) if ins.op == "iffalse" else v
            if jumps:
                out.append(Instr("goto", dst=ins.dst))
            continue                        # never jumps: drop it
        out.append(ins)
    return out


# ---- pass 3: unreachable code --------------------------------------------------------
def remove_unreachable(code):
    out, dead = [], False
    for ins in code:
        if ins.op in ("label", "func", "endfunc"):
            dead = False
        if dead:
            continue
        out.append(ins)
        if ins.op in ("goto", "ret"):
            dead = True
    return out


# ---- pass 4: labels and jumps --------------------------------------------------------
def remove_unused_labels(code):
    targets = {i.dst for i in code if i.op in JUMPS}
    return [i for i in code if i.op != "label" or i.dst in targets]


def remove_jump_to_next(code):
    out = []
    for k, ins in enumerate(code):
        if ins.op == "goto":
            j = k + 1
            while j < len(code) and code[j].op == "label":
                if code[j].dst == ins.dst:
                    break
                j += 1
            else:
                out.append(ins)
                continue
            if j < len(code) and code[j].op == "label":
                continue                    # jumps to the very next label: pointless
        out.append(ins)
    return out


# ---- pass 5: dead assignments ----------------------------------------------------------
def remove_dead_assignments(code):
    while True:
        read = {o for i in code for o in reads_of(i) if not is_literal(o)}
        out, changed = [], False
        for ins in code:
            pure = ins.op in ("copy", "un") or (ins.op == "bin" and ins.oper not in ("/", "%"))   # / and % may fail at run time
            if pure and ins.dst not in read:
                changed = True
                continue
            if ins.op == "call" and ins.dst and ins.dst not in read:
                ins = replace(ins, dst=None)          # keep the call (side effects), drop the result
                changed = True
            out.append(ins)
        code = out
        if not changed:
            return code


def optimize(code, max_rounds=10):
    for _ in range(max_rounds):
        before = [str(i) for i in code]
        code = fold_and_propagate(code)
        code = simplify_branches(code)
        code = remove_unreachable(code)
        code = remove_unused_labels(code)
        code = remove_jump_to_next(code)
        code = remove_dead_assignments(code)
        if [str(i) for i in code] == before:
            break
    return code
