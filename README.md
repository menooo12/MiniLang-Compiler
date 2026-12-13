# MiniLang Compiler

A small compiler for the MiniLang language, implemented in Python. It includes a
scanner, recursive-descent parser, semantic checker, three-address IR generator,
optimizer, stack-machine code generator, and two interpreters.

## New language features

- `float` numeric literals (`1.5`) with a dedicated `FLOAT` token
- Right-associative power operator `**`
- Compound assignments: `+=`, `-=`, `*=`, `/=`
- `for` loops (desugared to `Block([Let, While])`)
- `do ... while` loops
- Right-associative ternary operator `cond ? then : else`
- Unused-variable warnings
- Integer modulo operator `%`
- `break` and `continue`

## Requirements

- Python 3.9 or newer
- No third-party packages

## Usage

Run from this directory:

```bash
python mlc.py <file.mini> [flags]
```

Flags:

| Flag | Description |
| --- | --- |
| `--tokens` | Show scanner output |
| `--ast` | Show the parsed AST |
| `--checked` | Show the annotated tree and semantic warnings |
| `--ir` | Show generated three-address IR |
| `--opt` | Optimize the IR and show it |
| `--asm` | Show stack-machine assembly |
| `--run` | Execute the program |

With no flags, assembly is shown.

Examples:

```bash
python mlc.py test_all.mini --tokens
python mlc.py test_all.mini --ast
python mlc.py test_all.mini --checked
python mlc.py test_all.mini --ir
python mlc.py test_all.mini --opt
python mlc.py test_all.mini --asm
python mlc.py test_all.mini --run
```

Extra helpers:

```bash
python main.py fib.mini --tokens
python check.py fib.mini --tree
python genir.py fib.mini --run
```

## Sample programs

| File | Purpose |
| --- | --- |
| `fib.mini` | Fibonacci example |
| `test_all.mini` | Covers all new features |
| `test_float.mini` | Float arithmetic and typing |
| `unused.mini` | Unused-variable warnings |
| `opt_demo.mini` | Optimizer demonstration |
| `bad.mini` | Semantic error examples |
| `bad_float_mod.mini` | Reports `%` with float operands |

## Project layout

```text
mlc.py               compiler driver
main.py              scanner/parser demo
check.py             semantic analysis demo
genir.py             IR generation and IR interpreter demo
minilang/
  lexer.py           scanner
  ast_nodes.py       AST definitions and printers
  parser.py          recursive-descent parser
  semantic.py        scope and type checker
  irgen.py           three-address IR generator
  optimizer.py       IR optimization passes
  codegen.py         stack-machine assembly generator
  irvm.py            IR interpreter
  stackvm.py         assembly interpreter
  values.py          shared literal/operator helpers
```
