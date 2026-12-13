"""Usage: python check.py file.mini [--tree]
Pipeline: scan -> parse -> semantic analysis. Prints errors, or symbol tables (+ checked tree)."""
import sys
from minilang.lexer import scan, LexError
from minilang.parser import parse, ParseError
from minilang.semantic import analyze, format_scopes, to_checked_tree


def show_warnings(warnings):
    if warnings:
        print(f"{len(warnings)} warning(s):")
        print(*[f"  {w}" for w in sorted(warnings, key=lambda w: w.line)], sep="\n")


def main(argv):
    if not argv:
        sys.exit(__doc__)
    try:
        program = parse(scan(open(argv[0], encoding="utf-8").read()))
    except (LexError, ParseError) as e:
        sys.exit(f"syntax error: {e}")
    warnings = []
    errors, scopes = analyze(program, warnings)
    if errors:
        print(f"{len(errors)} semantic error(s):")
        print(*[f"  {e}" for e in sorted(errors, key=lambda e: e.line)], sep="\n")
        show_warnings(warnings)
        sys.exit(1)
    print("OK: no semantic errors")
    show_warnings(warnings)
    print()
    print("== SYMBOL TABLES =="); print(format_scopes(scopes))
    if "--tree" in argv:
        print("\n== CHECKED TREE =="); print(to_checked_tree(program))


if __name__ == "__main__":
    main(sys.argv[1:])
