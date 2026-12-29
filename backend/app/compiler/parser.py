"""Recursive-descent parser for VisiLang (predictive, LL(1)-style).

Grammar (documented in docs/language-spec.md):
  Program      -> StmtList EOF
  StmtList     -> Stmt StmtList | epsilon
  Stmt         -> Decl | Assign | If | While | For | Print | Block | FuncDecl | Return | ExprStmt
  Decl         -> Type ID ( = Expr )? ;
  Assign       -> ID ( = | += | -= | *= | /= ) Expr ;
  If           -> if ( Expr ) Block ( else Block )?
  While        -> while ( Expr ) Block
  For          -> for ( Decl | Assign | ;  Expr? ; Assign? ) Block
  Print        -> print ( ExprList ) ;
  Block        -> { StmtList }
  Expr         -> OrExpr ; OrExpr -> AndExpr ( || AndExpr )*
  AndExpr      -> EqExpr ( && EqExpr )* ; EqExpr -> RelExpr ( (==|!=) RelExpr )*
  RelExpr      -> AddExpr ( (<|<=|>|>=) AddExpr )*
  AddExpr      -> MulExpr ( (+|-) MulExpr )* ; MulExpr -> Unary ( (*|/|%) Unary )*
  Unary        -> ( ! | - ) Unary | Primary
  Primary      -> INT | FLOAT | STRING | BOOL | ID ( ( Args )? )? | ( Expr )
"""
from __future__ import annotations
from .ast_nodes import Node
from .errors import Diagnostic
from .lexer import TYPE_KEYWORDS


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.diagnostics = []
        self.trace = []  # parser trace: rule applications

    # -- helpers ---------------------------------------------------------
    def peek(self, k=0):
        j = min(self.pos + k, len(self.tokens) - 1)
        return self.tokens[j]

    def cur(self):
        return self.peek()

    def advance(self):
        t = self.cur()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return t

    def at(self, lexeme=None, typ=None):
        t = self.cur()
        if lexeme is not None and t.lexeme != lexeme:
            return False
        if typ is not None and t.type != typ:
            return False
        return True

    def expect(self, lexeme, what=None):
        t = self.cur()
        if t.lexeme == lexeme:
            self.trace.append(f"match '{lexeme}' (line {t.line})")
            return self.advance()
        self.diagnostics.append(Diagnostic(
            "SYN001", "SYNTAX",
            f"Expected '{lexeme}'{(' (' + what + ')') if what else ''} but found '{t.lexeme}'",
            t.line, t.column, f"Insert '{lexeme}' here"))
        return t

    def error(self, code, msg, suggestion=""):
        t = self.cur()
        self.diagnostics.append(Diagnostic(code, "SYNTAX", msg, t.line, t.column, suggestion))

    def synchronize(self):
        while not self.at(";", ) and not self.at("}", ) and self.cur().type != "EOF":
            self.advance()
        if self.at(";"):
            self.advance()

    # -- entry -----------------------------------------------------------
    def parse(self):
        self.trace.append("Program -> StmtList EOF")
        prog = Node("Program", 1, 1, self.parse_stmt_list(stop={"}", "$"}))
        if self.cur().type != "EOF":
            t = self.cur()
            self.error("SYN002", f"Unexpected token '{t.lexeme}' at top level",
                       "Remove it or wrap it in a statement")
        return prog

    def parse_stmt_list(self, stop):
        stmts = []
        while self.cur().type != "EOF" and self.cur().lexeme not in stop:
            s = self.parse_stmt()
            if s is not None:
                stmts.append(s)
            if self.diagnostics and self.cur().lexeme in (";", "}"):
                # recover at statement boundary
                pass
        return stmts

    def parse_stmt(self):
        t = self.cur()
        self.trace.append(f"Stmt -> ... (starts with '{t.lexeme}', line {t.line})")
        if t.lexeme in TYPE_KEYWORDS:
            return self.parse_decl()
        if t.lexeme == "if":
            return self.parse_if()
        if t.lexeme == "while":
            return self.parse_while()
        if t.lexeme == "for":
            return self.parse_for()
        if t.lexeme == "print":
            return self.parse_print()
        if t.lexeme == "func":
            return self.parse_func()
        if t.lexeme == "return":
            return self.parse_return()
        if t.lexeme == "{":
            return self.parse_block()
        if t.type == "IDENTIFIER":
            return self.parse_assign_or_call()
        self.error("SYN003", f"Unexpected token '{t.lexeme}' — a statement was expected",
                   "Start the statement with a type, if, while, for, print, or a variable name")
        self.synchronize()
        return None

    def parse_block(self):
        t = self.expect("{")
        body = self.parse_stmt_list(stop={"}"})
        self.expect("}")
        return Node("Block", t.line, t.column, body)

    def parse_decl(self, in_for=False):
        typ = self.advance()
        name = self.cur()
        if name.type != "IDENTIFIER":
            self.error("SYN004", f"Expected a variable name after '{typ.lexeme}'",
                       "Write e.g.  int count;")
            self.synchronize(); return None
        self.advance()
        init = None
        if self.at("="):
            self.advance(); init = self.parse_expr()
        if not in_for:
            self.expect(";")
        node = Node("Decl", typ.line, typ.column,
                    [init] if init else [], value=name.lexeme,
                    extra={"type": typ.lexeme})
        return node

    def parse_assign_or_call(self):
        name = self.advance()
        if self.at("("):  # function call as a statement
            args = self.parse_args()
            self.expect(";")
            return Node("CallStmt", name.line, name.column, args, value=name.lexeme)
        if self.cur().lexeme in ("=", "+=", "-=", "*=", "/="):
            op = self.advance()
            expr = self.parse_expr()
            self.expect(";")
            return Node("Assign", name.line, name.column, [expr],
                        value=name.lexeme, extra={"op": op.lexeme})
        self.error("SYN005", f"Expected '=' after '{name.lexeme}'",
                   f"Write e.g.  {name.lexeme} = <expression>;")
        self.synchronize(); return None

    def parse_if(self):
        t = self.advance()
        self.expect("("); cond = self.parse_expr(); self.expect(")")
        then = self.parse_block() if self.at("{") else self.parse_stmt()
        els = None
        if self.at("else"):
            self.advance()
            els = self.parse_block() if self.at("{") else self.parse_stmt()
        kids = [cond, then] + ([els] if els else [])
        return Node("If", t.line, t.column, kids)

    def parse_while(self):
        t = self.advance()
        self.expect("("); cond = self.parse_expr(); self.expect(")")
        body = self.parse_block() if self.at("{") else self.parse_stmt()
        return Node("While", t.line, t.column, [cond, body])

    def parse_for(self):
        t = self.advance()
        self.expect("(")
        init = None
        if not self.at(";"):
            init = self.parse_decl(in_for=True) if self.cur().lexeme in TYPE_KEYWORDS \
                else self._for_assign()
        self.expect(";")
        cond = None if self.at(";") else self.parse_expr()
        self.expect(";")
        update = None
        if not self.at(")"):
            update = self._for_assign(no_semi=True)
        self.expect(")")
        body = self.parse_block() if self.at("{") else self.parse_stmt()
        kids = [x for x in (init, cond, update, body) if x is not None]
        return Node("For", t.line, t.column, kids,
                    extra={"has_init": init is not None, "has_cond": cond is not None,
                           "has_update": update is not None})

    def _for_assign(self, no_semi=False):
        name = self.advance()
        op = self.advance() if self.cur().lexeme in ("=", "+=", "-=", "*=", "/=") else None
        expr = self.parse_expr() if op else None
        return Node("Assign", name.line, name.column, [expr] if expr else [],
                    value=name.lexeme, extra={"op": op.lexeme if op else "="})

    def parse_print(self):
        t = self.advance()
        self.expect("(")
        args = []
        if not self.at(")"):
            args.append(self.parse_expr())
            while self.at(","):
                self.advance(); args.append(self.parse_expr())
        self.expect(")"); self.expect(";")
        return Node("Print", t.line, t.column, args)

    def parse_func(self):
        t = self.advance()
        ret = self.advance()  # return type keyword
        name = self.cur()
        if name.type == "IDENTIFIER":
            self.advance()
        self.expect("(")
        params = []
        while not self.at(")") and self.cur().type != "EOF":
            ptype = self.advance(); pname = self.advance()
            params.append(Node("Param", ptype.line, ptype.column, [],
                               value=pname.lexeme, extra={"type": ptype.lexeme}))
            if self.at(","):
                self.advance()
        self.expect(")")
        body = self.parse_block()
        return Node("FuncDecl", t.line, t.column, params + [body],
                    value=name.lexeme if name.type == "IDENTIFIER" else "?",
                    extra={"return_type": ret.lexeme})

    def parse_return(self):
        t = self.advance()
        expr = None if self.at(";") else self.parse_expr()
        self.expect(";")
        return Node("Return", t.line, t.column, [expr] if expr else [])

    def parse_args(self):
        self.expect("(")
        args = []
        if not self.at(")"):
            args.append(self.parse_expr())
            while self.at(","):
                self.advance(); args.append(self.parse_expr())
        self.expect(")")
        return args

    # -- expressions (precedence climbing) -------------------------------
    def parse_expr(self):
        return self.parse_or()

    def _binary(self, sub, ops, kind):
        left = sub()
        while self.cur().lexeme in ops:
            op = self.advance()
            right = sub()
            left = Node(kind, op.line, op.column, [left, right], value=op.lexeme)
        return left

    def parse_or(self):
        return self._binary(self.parse_and, ("||",), "BinaryOp")

    def parse_and(self):
        return self._binary(self.parse_eq, ("&&",), "BinaryOp")

    def parse_eq(self):
        return self._binary(self.parse_rel, ("==", "!="), "BinaryOp")

    def parse_rel(self):
        return self._binary(self.parse_add, ("<", "<=", ">", ">="), "BinaryOp")

    def parse_add(self):
        return self._binary(self.parse_mul, ("+", "-"), "BinaryOp")

    def parse_mul(self):
        return self._binary(self.parse_unary, ("*", "/", "%"), "BinaryOp")

    def parse_unary(self):
        t = self.cur()
        if t.lexeme in ("!", "-"):
            self.advance()
            return Node("UnaryOp", t.line, t.column, [self.parse_unary()], value=t.lexeme)
        return self.parse_primary()

    def parse_primary(self):
        t = self.cur()
        if t.type in ("INT_LITERAL", "FLOAT_LITERAL", "STRING_LITERAL", "BOOL_LITERAL"):
            self.advance()
            kind = {"INT_LITERAL": "IntLit", "FLOAT_LITERAL": "FloatLit",
                    "STRING_LITERAL": "StringLit", "BOOL_LITERAL": "BoolLit"}[t.type]
            return Node(kind, t.line, t.column, [], value=t.lexeme)
        if t.type == "IDENTIFIER":
            self.advance()
            if self.at("("):
                args = self.parse_args()
                return Node("Call", t.line, t.column, args, value=t.lexeme)
            return Node("Var", t.line, t.column, [], value=t.lexeme)
        if t.lexeme == "(":
            self.advance(); e = self.parse_expr(); self.expect(")"); return e
        self.error("SYN006", f"Expected an expression but found '{t.lexeme}'",
                   "Write a number, a string, a variable, or ( expression )")
        self.advance()
        return Node("IntLit", t.line, t.column, [], value="0")
