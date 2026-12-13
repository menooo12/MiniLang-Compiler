"""Recursive-descent parser: Token list -> AST.

Grammar (EBNF)                      -- one method per rule
  program     -> declaration* EOF
  declaration -> fnDecl | statement
  fnDecl      -> "fn" IDENT "(" params? ")" block
  params      -> IDENT ( "," IDENT )*
  statement   -> letStmt | printStmt | returnStmt | ifStmt | whileStmt
               | forStmt | doWhileStmt | breakStmt | continueStmt
               | block | exprStmt
  letStmt     -> "let" IDENT "=" expr ";"
  printStmt   -> "print" expr ";"          // print(a); is print + grouping
  returnStmt  -> "return" expr? ";"
  ifStmt      -> "if" "(" expr ")" block ( "else" (ifStmt | block) )?
  whileStmt   -> "while" "(" expr ")" block
  forStmt     -> "for" "(" (letStmt | initStmt) cond ";" update ")" block
                 // initStmt/update are assignments/expressions; desugars to
                 // Block([init, While(cond, Block([...body, update]))])
  doWhileStmt -> "do" block "while" "(" expr ")" ";"
  breakStmt   -> "break" ";"
  continueStmt-> "continue" ";"
  block       -> "{" declaration* "}"
  exprStmt    -> expr ( ("=" | "+=" | "-=" | "*=" | "/=") expr )? ";"
  expr        -> ternary
  ternary     -> or ( "?" expr ":" ternary )?     // right-associative
  or          -> and ( "||" and )*
  and         -> equality ( "&&" equality )*
  equality    -> comparison ( ("==" | "!=") comparison )*
  comparison  -> term ( ("<" | "<=" | ">" | ">=") term )*
  term        -> factor ( ("+" | "-") factor )*
  factor      -> unary ( ("*" | "/" | "%") unary )*
  unary       -> ("-" | "!") unary | power
  power       -> call ( "**" unary )?            // right-associative
  call        -> primary ( "(" args? ")" )*
  primary     -> NUMBER | FLOAT | STRING | "true" | "false" | IDENT | "(" expr ")"
"""
import copy

from .lexer import TT, Token
from . import ast_nodes as A


class ParseError(Exception):
    def __init__(self, tok: Token, expected: str):
        found = "end of file" if tok.type is TT.EOF else repr(tok.lexeme)
        super().__init__(f"line {tok.line}, col {tok.col}: expected {expected}, found {found}")
        self.token = tok


class Parser:
    def __init__(self, tokens: list[Token]):
        self.toks = tokens
        self.pos = 0

    # ---- token helpers -----------------------------------------------------
    def peek(self) -> Token:
        return self.toks[self.pos]

    def previous(self) -> Token:
        return self.toks[self.pos - 1]

    def at_end(self) -> bool:
        return self.peek().type is TT.EOF

    def check(self, *types) -> bool:
        return self.peek().type in types

    def advance(self) -> Token:
        if not self.at_end():
            self.pos += 1
        return self.previous()

    def match(self, *types) -> bool:
        if self.check(*types):
            self.advance()
            return True
        return False

    def expect(self, tt: TT, what: str) -> Token:
        if self.check(tt):
            return self.advance()
        raise ParseError(self.peek(), what)

    # ---- program / declarations -------------------------------------------
    def parse(self) -> A.Program:
        body = []
        while not self.at_end():
            body.append(self.declaration())
        return A.Program(body, line=1)

    def declaration(self):
        if self.match(TT.FN):
            return self.fn_decl()
        return self.statement()

    def fn_decl(self):
        line = self.previous().line
        name = self.expect(TT.IDENT, "function name").lexeme
        self.expect(TT.LPAREN, "'('")
        params = []
        if not self.check(TT.RPAREN):
            params.append(self.expect(TT.IDENT, "parameter name").lexeme)
            while self.match(TT.COMMA):
                params.append(self.expect(TT.IDENT, "parameter name").lexeme)
        self.expect(TT.RPAREN, "')'")
        self.expect(TT.LBRACE, "'{' before function body")
        return A.FnDecl(name, params, self.block_rest(line), line)

    # ---- statements --------------------------------------------------------
    def statement(self):
        if self.match(TT.LET):
            return self.let_stmt()
        if self.match(TT.PRINT):
            line = self.previous().line
            value = self.expression()
            self.expect(TT.SEMI, "';' after print")
            return A.Print(value, line)
        if self.match(TT.RETURN):
            line = self.previous().line
            value = None if self.check(TT.SEMI) else self.expression()
            self.expect(TT.SEMI, "';' after return")
            return A.Return(value, line)
        if self.match(TT.IF):
            return self.if_stmt()
        if self.match(TT.WHILE):
            return self.while_stmt()
        if self.match(TT.FOR):
            return self.for_stmt()
        if self.match(TT.DO):
            return self.do_while_stmt()
        if self.match(TT.BREAK):
            line = self.previous().line
            self.expect(TT.SEMI, "';' after break")
            return A.Break(line)
        if self.match(TT.CONTINUE):
            line = self.previous().line
            self.expect(TT.SEMI, "';' after continue")
            return A.Continue(line)
        if self.match(TT.LBRACE):
            return self.block_rest(self.previous().line)
        return self.expr_stmt()

    def let_stmt(self):
        line = self.previous().line
        name = self.expect(TT.IDENT, "variable name").lexeme
        self.expect(TT.ASSIGN, "'=' in let")
        init = self.expression()
        self.expect(TT.SEMI, "';' after let")
        return A.Let(name, init, line)

    def if_stmt(self):
        line = self.previous().line
        self.expect(TT.LPAREN, "'(' after if")
        cond = self.expression()
        self.expect(TT.RPAREN, "')' after condition")
        self.expect(TT.LBRACE, "'{' to start if-body")
        then = self.block_rest(self.previous().line)
        orelse = None
        if self.match(TT.ELSE):
            if self.match(TT.IF):
                orelse = A.Block([self.if_stmt()], self.previous().line)  # else-if chain
            else:
                self.expect(TT.LBRACE, "'{' or 'if' after else")
                orelse = self.block_rest(self.previous().line)
        return A.If(cond, then, orelse, line)

    def while_stmt(self):
        line = self.previous().line
        self.expect(TT.LPAREN, "'(' after while")
        cond = self.expression()
        self.expect(TT.RPAREN, "')' after condition")
        self.expect(TT.LBRACE, "'{' to start loop body")
        return A.While(cond, self.block_rest(self.previous().line), line)

    def for_stmt(self):
        line = self.previous().line
        self.expect(TT.LPAREN, "'(' after for")
        if self.match(TT.LET):
            init = self.let_stmt()                  # consumes its ';'
        else:
            start = self.peek()
            init = self.assign_tail(self.expression(), start)
            self.expect(TT.SEMI, "';' after for initializer")
        cond = self.expression()
        self.expect(TT.SEMI, "';' after for condition")
        start = self.peek()
        update = self.assign_tail(self.expression(), start)
        self.expect(TT.RPAREN, "')' after for update")
        self.expect(TT.LBRACE, "'{' to start for-body")
        body = self.block_rest(self.previous().line)
        # No new node type: for -> { let ...; while (cond) { body; update; } }
        # A continue in the body must still run the update before re-testing.
        stmts = self._continue_runs_update(body.body, update)
        loop = A.While(cond, A.Block(stmts + [update], body.line), line)
        return A.Block([init, loop], line)

    def _continue_runs_update(self, stmts, update):
        """Rewrite `continue` in a for-body to `{ update; continue; }` (not into inner loops)."""
        out = []
        for st in stmts:
            if isinstance(st, A.Continue):
                out.append(A.Block([copy.deepcopy(update), st], st.line))
            elif isinstance(st, A.Block):
                out.append(A.Block(self._continue_runs_update(st.body, update), st.line))
            elif isinstance(st, A.If):
                then = A.Block(self._continue_runs_update(st.then.body, update), st.then.line)
                orelse = (A.Block(self._continue_runs_update(st.orelse.body, update), st.orelse.line)
                          if st.orelse else None)
                out.append(A.If(st.cond, then, orelse, st.line))
            else:                          # nested while/do-while/function: leave it alone
                out.append(st)
        return out

    def do_while_stmt(self):
        line = self.previous().line
        self.expect(TT.LBRACE, "'{' to start do-body")
        body = self.block_rest(self.previous().line)
        self.expect(TT.WHILE, "'while' after do-body")
        self.expect(TT.LPAREN, "'(' after while")
        cond = self.expression()
        self.expect(TT.RPAREN, "')' after condition")
        self.expect(TT.SEMI, "';' after do-while")
        return A.DoWhile(cond, body, line)

    def block_rest(self, line) -> A.Block:
        """Parse after '{' has been consumed."""
        body = []
        while not self.check(TT.RBRACE) and not self.at_end():
            body.append(self.declaration())
        self.expect(TT.RBRACE, "'}'")
        return A.Block(body, line)

    def expr_stmt(self):
        start = self.peek()
        expr = self.expression()
        stmt = self.assign_tail(expr, start)
        self.expect(TT.SEMI, "';' after expression")
        return stmt

    def assign_tail(self, expr, start):
        """Finish an expression statement: plain expression or (compound) assignment."""
        if self.match(TT.ASSIGN):
            if not isinstance(expr, A.Variable):
                raise ParseError(start, "assignable name on the left of '='")
            value = self.expression()
            return A.Assign(expr.name, value, start.line)
        compound = {TT.PLUS_ASSIGN: "+", TT.MINUS_ASSIGN: "-",
                    TT.STAR_ASSIGN: "*", TT.SLASH_ASSIGN: "/"}
        for tt, op in compound.items():
            if self.match(tt):
                if not isinstance(expr, A.Variable):
                    raise ParseError(start, f"assignable name on the left of '{op}='")
                value = self.expression()
                # x += 1  =>  Assign("x", Binary("+", Variable("x"), 1))
                read = A.Variable(expr.name, start.line)
                return A.Assign(expr.name, A.Binary(op, read, value, start.line), start.line)
        return A.ExprStmt(expr, start.line)

    # ---- expressions (one level of precedence per method) -------------------
    def expression(self):
        return self.ternary()

    def ternary(self):
        cond = self.or_expr()
        if self.match(TT.QUESTION):
            line = self.previous().line
            then = self.expression()
            self.expect(TT.COLON, "':' in ternary expression")
            orelse = self.ternary()          # recurse on the right: a ? b : c ? d : e
            return A.Ternary(cond, then, orelse, line)
        return cond

    def _binary(self, next_level, *op_types):
        left = next_level()
        while self.match(*op_types):          # left recursion -> loop
            op = self.previous()
            right = next_level()
            left = A.Binary(op.lexeme, left, right, op.line)
        return left

    def or_expr(self):    return self._binary(self.and_expr, TT.OR)
    def and_expr(self):   return self._binary(self.equality, TT.AND)
    def equality(self):   return self._binary(self.comparison, TT.EQ, TT.NEQ)
    def comparison(self): return self._binary(self.term, TT.LT, TT.LE, TT.GT, TT.GE)
    def term(self):       return self._binary(self.factor, TT.PLUS, TT.MINUS)
    def factor(self):     return self._binary(self.unary, TT.STAR, TT.SLASH, TT.PERCENT)

    def unary(self):
        if self.match(TT.MINUS, TT.NOT):
            op = self.previous()
            return A.Unary(op.lexeme, self.unary(), op.line)
        return self.power()

    def power(self):
        """Right-associative **: 2 ** 3 ** 2 parses as 2 ** (3 ** 2)."""
        left = self.call()
        if self.match(TT.POWER):
            op = self.previous()
            right = self.unary()             # recurse on the RIGHT, unlike _binary
            return A.Binary(op.lexeme, left, right, op.line)
        return left

    def call(self):
        expr = self.primary()
        while self.match(TT.LPAREN):
            line = self.previous().line
            args = []
            if not self.check(TT.RPAREN):
                args.append(self.expression())
                while self.match(TT.COMMA):
                    args.append(self.expression())
            self.expect(TT.RPAREN, "')' after arguments")
            expr = A.Call(expr, args, line)
        return expr

    def primary(self):
        t = self.peek()
        if self.match(TT.NUMBER, TT.FLOAT, TT.STRING):
            return A.Literal(t.literal, t.line)
        if self.match(TT.TRUE):
            return A.Literal(True, t.line)
        if self.match(TT.FALSE):
            return A.Literal(False, t.line)
        if self.match(TT.IDENT):
            return A.Variable(t.lexeme, t.line)
        if self.match(TT.LPAREN):
            inner = self.expression()
            self.expect(TT.RPAREN, "')'")
            return inner                      # grouping leaves no node in the AST
        raise ParseError(t, "an expression")


def parse(tokens: list[Token]) -> A.Program:
    return Parser(tokens).parse()
