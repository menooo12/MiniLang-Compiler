"""Simulator for the stack-machine assembly produced by codegen.py."""
from .values import VMError, parse_literal, binary_op, unary_op, show
from .codegen import BIN, UN

BIN_REV = {v: k for k, v in BIN.items()}
UN_REV = {v: k for k, v in UN.items()}


def run_asm(code, max_steps=1_000_000):
    """Run `main`. Returns the list of printed lines."""
    funcs, cur = {}, None
    for ins in code:
        if ins.op == "FUNC":
            cur = (list(ins.args[1:]), [], {})
            funcs[ins.args[0]] = cur
        elif ins.op == "ENDFUNC":
            cur = None
        else:
            if ins.op == "LABEL":
                cur[2][ins.args[0]] = len(cur[1])
            cur[1].append(ins)
    G, st, out, steps = {}, [], [], [0]
    global_names = {i.args[0] for i in funcs["main"][1] if i.op == "STORE"}

    def run(name, argvals):
        params, body, labels = funcs[name]
        frame = G if name == "main" else dict(zip(params, argvals))
        base, pc = len(st), 0
        while pc < len(body):
            steps[0] += 1
            if steps[0] > max_steps:
                raise VMError("step limit exceeded (infinite loop?)")
            i = body[pc]; pc += 1
            op = i.op
            if op == "PUSH":      st.append(parse_literal(i.args[0]))
            elif op == "LOAD":
                x = i.args[0]
                if x in frame:   st.append(frame[x])
                elif x in G:     st.append(G[x])
                else: raise VMError(f"variable {x!r} has no value")
            elif op == "STORE":   (G if i.args[0] in global_names else frame)[i.args[0]] = st.pop()
            elif op in BIN_REV:
                b, a = st.pop(), st.pop()
                st.append(binary_op(BIN_REV[op], a, b))
            elif op in UN_REV:    st.append(unary_op(UN_REV[op], st.pop()))
            elif op == "JMP":     pc = labels[i.args[0]]
            elif op == "JF":
                if not st.pop(): pc = labels[i.args[0]]
            elif op == "JT":
                if st.pop(): pc = labels[i.args[0]]
            elif op == "CALL":
                n = int(i.args[1])
                args = st[len(st) - n:]
                del st[len(st) - n:]
                st.append(run(i.args[0], args))
            elif op == "POP":     st.pop()
            elif op == "RET":
                v = st.pop()
                del st[base:]
                return v
            elif op == "PRINT":   out.append(show(st.pop()))
        return 0

    run("main", [])
    return out
