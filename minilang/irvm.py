"""A tiny interpreter for the IR, so you can RUN what you generated and check it."""
from .values import VMError, is_literal, parse_literal, binary_op, unary_op, show


def execute(instrs, max_steps=1_000_000):
    """Run `main`. Returns the list of printed lines."""
    funcs, cur = {}, None
    for ins in instrs:                                      # split the flat list into functions
        if ins.op == "func":
            cur = (ins.args, [], {})
            funcs[ins.dst] = cur
        elif ins.op == "endfunc":
            cur = None
        else:
            if ins.op == "label":
                cur[2][ins.dst] = len(cur[1])
            cur[1].append(ins)
    G = {}                                                  # global variables (= main's frame)
    global_names = {i.dst for i in funcs["main"][1] if i.op in ("copy", "bin", "un", "call") and i.dst}
    out, steps = [], [0]

    def val(frame, o):
        if is_literal(o):
            return parse_literal(o)
        if o in frame:
            return frame[o]
        if o in G:
            return G[o]
        raise VMError(f"variable {o!r} has no value")

    def run(name, argvals):
        params, body, labels = funcs[name]
        frame = G if name == "main" else dict(zip(params, argvals))
        pending, pc = [], 0

        def put(dst, v):
            (G if dst in global_names else frame)[dst] = v

        while pc < len(body):
            steps[0] += 1
            if steps[0] > max_steps:
                raise VMError("step limit exceeded (infinite loop?)")
            i = body[pc]; pc += 1
            if i.op == "copy":      put(i.dst, val(frame, i.a))
            elif i.op == "bin":     put(i.dst, binary_op(i.oper, val(frame, i.a), val(frame, i.b)))
            elif i.op == "un":      put(i.dst, unary_op(i.oper, val(frame, i.a)))
            elif i.op == "goto":    pc = labels[i.dst]
            elif i.op == "iffalse":
                if not val(frame, i.a): pc = labels[i.dst]
            elif i.op == "iftrue":
                if val(frame, i.a): pc = labels[i.dst]
            elif i.op == "param":   pending.append(val(frame, i.a))
            elif i.op == "call":
                n = int(i.b)
                args = pending[len(pending) - n:]
                del pending[len(pending) - n:]
                r = run(i.a, args)
                if i.dst:
                    put(i.dst, r)
            elif i.op == "ret":     return val(frame, i.a) if i.a else None
            elif i.op == "print":   out.append(show(val(frame, i.a)))
        return None

    run("main", [])
    return out
