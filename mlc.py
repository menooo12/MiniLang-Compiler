"""MiniLang compiler driver.
Usage: python mlc.py file.mini [--tokens] [--ast] [--checked] [--ir] [--opt] [--asm] [--run]
  --tokens   show the scanner output       --ast      show the parsed AST
  --checked  show the annotated tree       --ir       show the generated IR
  --opt      optimize the IR and show it   --asm      show the stack-machine assembly
  --run      run the assembly on the stack machine
With no phase flag, the assembly is shown (as before)."""
import sys
from minilang.lexer import scan, LexError
from minilang.parser import parse, ParseError
from minilang.semantic import analyze, to_checked_tree
from minilang.irgen import generate, format_ir
from minilang.optimizer import optimize
from minilang.codegen import generate_asm, format_asm
from minilang.stackvm import run_asm
from minilang.values import VMError
from minilang import ast_nodes as A


def show_warnings(warnings):
    if warnings:
        print(f"{len(warnings)} warning(s):")
        print(*[f"  {w}" for w in sorted(warnings, key=lambda w: w.line)], sep="\n")


def main(argv):
    if not argv:
        sys.exit(__doc__)

    flags = set(argv[1:])
    show_tokens = "--tokens" in flags
    show_ast = "--ast" in flags
    show_checked = "--checked" in flags
    show_ir = "--ir" in flags
    show_opt = "--opt" in flags
    show_asm = "--asm" in flags
    show_run = "--run" in flags
    if not any((show_tokens, show_ast, show_checked, show_ir, show_opt, show_asm, show_run)):
        show_asm = True

    try:
        tokens = scan(open(argv[0], encoding="utf-8").read())
    except LexError as e:
        sys.exit(f"syntax error: {e}")
    if show_tokens:
        print("== TOKENS ==")
        print(*tokens, sep="\n")
        print()
    if show_tokens and not any((show_ast, show_checked, show_ir, show_opt, show_asm, show_run)):
        return

    try:
        program = parse(tokens)
    except ParseError as e:
        sys.exit(f"syntax error: {e}")
    if show_ast:
        print("== AST ==")
        print(A.to_tree(program))
        print()
    if show_ast and not any((show_checked, show_ir, show_opt, show_asm, show_run)):
        return

    warnings = []
    errors, _ = analyze(program, warnings)
    show_warnings(warnings)
    if errors:
        print(*[f"semantic error: {e}" for e in errors], sep="\n")
        sys.exit(1)
    if show_checked:
        print("== CHECKED TREE ==")
        print(to_checked_tree(program))
        print()
    if show_checked and not any((show_ir, show_opt, show_asm, show_run)):
        return

    ir = generate(program)
    if show_ir:
        print("== IR ==")
        print(format_ir(ir))
        print()
    if show_opt:
        n = len(ir)
        ir = optimize(ir)
        print(f"optimizer: {n} -> {len(ir)} IR instructions\n")
        print("== OPTIMIZED IR ==")
        print(format_ir(ir))
        print()
    asm = generate_asm(ir)
    if show_asm:
        print("== ASM ==")
        print(format_asm(asm))
        print(f"\n{len(asm)} instructions\n")
    if show_run:
        print("== OUTPUT ==")
        try:
            print(*run_asm(asm), sep="\n")
        except VMError as e:
            sys.exit(f"runtime error: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
