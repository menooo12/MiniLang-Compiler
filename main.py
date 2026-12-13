"""Usage: python main.py fib.mini [--tokens] [--sexpr] [--json]"""
import json, sys
from dataclasses import fields
from minilang.lexer import scan, LexError
from minilang.parser import parse, ParseError
from minilang import ast_nodes as A


def to_dict(n):
    if isinstance(n, A.Node):
        d = {"node": type(n).__name__}
        d.update({f.name: to_dict(getattr(n, f.name)) for f in fields(n)})
        return d
    if isinstance(n, list):
        return [to_dict(x) for x in n]
    return n


def main(argv):
    if not argv:
        sys.exit(__doc__)
    src = open(argv[0], encoding="utf-8").read()
    try:
        tokens = scan(src)
        if "--tokens" in argv:
            print("== TOKENS =="); print(*tokens, sep="\n"); print()
        ast = parse(tokens)
    except (LexError, ParseError) as e:
        sys.exit(f"error: {e}")
    if "--sexpr" in argv:
        print(A.to_sexpr(ast))
    elif "--json" in argv:
        print(json.dumps(to_dict(ast), indent=2))
    else:
        print("== AST =="); print(A.to_tree(ast))


if __name__ == "__main__":
    main(sys.argv[1:])
