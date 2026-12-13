"""Usage: python genir.py file.mini [--run] [--stats]
Pipeline: scan -> parse -> semantic analysis -> IR generation (-> run the IR)."""
import sys
from minilang.lexer import scan, LexError
from minilang.parser import parse, ParseError
from minilang.semantic import analyze
from minilang.irgen import generate, format_ir, instruction_stats
from minilang.irvm import execute, VMError


def main(argv):
    if not argv:
        sys.exit(__doc__)
    try:
        program = parse(scan(open(argv[0], encoding="utf-8").read()))
    except (LexError, ParseError) as e:
        sys.exit(f"syntax error: {e}")
    errors, _ = analyze(program)
    if errors:
        print(*[f"semantic error: {e}" for e in errors], sep="\n")
        sys.exit(1)
    ir = generate(program)
    print(format_ir(ir))
    print(f"\n{len(ir)} instructions")
    if "--stats" in argv:
        stats = instruction_stats(ir)
        print("\n== STATS ==")
        print(", ".join(f"{op}: {n}" for op, n in sorted(stats.items(), key=lambda kv: (-kv[1], kv[0]))))
        print(f"total: {sum(stats.values())}")
    if "--run" in argv:
        print("\n== OUTPUT ==")
        try:
            print(*execute(ir), sep="\n")
        except VMError as e:
            sys.exit(f"runtime error: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
