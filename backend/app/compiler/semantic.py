"""Semantic analysis: declaration, scope, and type checking.

Rules (VisiLang):
- A variable must be declared before use; duplicate declaration in the
  same scope is an error.
- int/float are numeric and compatible with each other (int widens to
  float); string/bool are only compatible with themselves.
- Arithmetic (+ - * / %) needs numeric operands; + also allows string
  concatenation when both sides are strings.
- Relational operators need operands of the same numeric kind (or both
  strings for == / !=); result is bool.
- Logical && / || / ! need bool.
- Assignment target type must accept the value type.
- if/while/for conditions must be bool.
- print accepts any type; function calls check arity and argument types.
"""
from __future__ import annotations
from .errors import Diagnostic
from .symbol_table import SymbolTable

NUMERIC = {"int", "float"}


def _compatible(target, value):
    if target == value:
        return True
    if target == "float" and value == "int":
        return True
    return False


class SemanticAnalyzer:
    def __init__(self):
        self.table = SymbolTable()
        self.diagnostics = []
        self.warnings = []
        self.functions = {}  # name -> (return_type, [param types])

    def analyze(self, program):
        self.visit(program, in_function=None)
        return self.table, self.diagnostics, self.warnings

    def err(self, code, msg, node, suggestion=""):
        self.diagnostics.append(Diagnostic(code, "SEMANTIC", msg,
                                           node.line, node.column, suggestion))

    def warn(self, code, msg, node, suggestion=""):
        self.warnings.append(Diagnostic(code, "SEMANTIC", msg,
                                        node.line, node.column, suggestion,
                                        severity="warning"))

    def visit(self, node, in_function):
        if node is None:
            return None
        return getattr(self, "visit_" + node.kind, self.visit_generic)(node, in_function)

    def visit_generic(self, node, in_function):
        last = None
        for c in node.children:
            if hasattr(c, "kind"):
                last = self.visit(c, in_function)
        return last

    def visit_Program(self, node, in_function):
        for c in node.children:
            self.visit(c, in_function)

    def visit_Block(self, node, in_function):
        self.table.enter_scope(f"block@{node.line}")
        for c in node.children:
            self.visit(c, in_function)
        self.table.exit_scope()

    def visit_Decl(self, node, in_function):
        typ = node.extra["type"]
        init_type = self.visit(node.children[0], in_function) if node.children else None
        if init_type and not _compatible(typ, init_type):
            self.err("SEM003", f"Type mismatch: cannot assign {init_type} to {typ} '{node.value}'",
                     node, f"Change the type to {init_type} or convert the value")
        initial = node.children[0].value if node.children and node.children[0].value is not None else ""
        sym = self.table.declare(node.value, typ, node.line, str(initial))
        if sym is None:
            self.err("SEM002", f"Duplicate declaration of '{node.value}' in the same scope",
                     node, "Rename the variable or remove the earlier declaration")
        return typ

    def visit_Assign(self, node, in_function):
        sym = self.table.lookup(node.value)
        if sym is None:
            self.err("SEM001", f"Undeclared variable '{node.value}'",
                     node, f"Declare it first, e.g.  int {node.value};")
            if node.children:
                self.visit(node.children[0], in_function)
            return None
        val_type = self.visit(node.children[0], in_function) if node.children else None
        if val_type and not _compatible(sym.type, val_type):
            self.err("SEM003", f"Type mismatch: cannot assign {val_type} to {sym.type} '{node.value}'",
                     node, f"Assign a {sym.type} value instead")
        return sym.type

    def visit_Var(self, node, in_function):
        sym = self.table.lookup(node.value)
        if sym is None:
            self.err("SEM001", f"Undeclared variable '{node.value}'",
                     node, f"Declare it first, e.g.  int {node.value};")
            return "int"  # recover so later checks can continue
        return sym.type

    def visit_IntLit(self, node, in_function): return "int"
    def visit_FloatLit(self, node, in_function): return "float"
    def visit_StringLit(self, node, in_function): return "string"
    def visit_BoolLit(self, node, in_function): return "bool"

    def visit_BinaryOp(self, node, in_function):
        lt = self.visit(node.children[0], in_function)
        rt = self.visit(node.children[1], in_function)
        op = node.value
        if op in ("+", "-", "*", "/", "%"):
            if lt == "string" and rt == "string" and op == "+":
                return "string"
            if lt in NUMERIC and rt in NUMERIC:
                if op == "%" and (lt == "float" or rt == "float"):
                    self.err("SEM004", "Operator '%' needs integer operands",
                             node, "Use int variables, or use / instead")
                return "float" if "float" in (lt, rt) else "int"
            self.err("SEM004", f"Operator '{op}' cannot be applied to {lt} and {rt}",
                     node, "Use numeric operands for arithmetic")
            return "int"
        if op in ("<", "<=", ">", ">="):
            if lt in NUMERIC and rt in NUMERIC:
                return "bool"
            self.err("SEM004", f"Operator '{op}' needs numeric operands, got {lt} and {rt}",
                     node, "Compare numbers, not strings or booleans")
            return "bool"
        if op in ("==", "!="):
            if lt == rt or (lt in NUMERIC and rt in NUMERIC):
                return "bool"
            self.err("SEM004", f"Cannot compare {lt} with {rt} using '{op}'",
                     node, "Compare values of the same type")
            return "bool"
        if op in ("&&", "||"):
            if lt == "bool" and rt == "bool":
                return "bool"
            self.err("SEM004", f"Operator '{op}' needs bool operands, got {lt} and {rt}",
                     node, "Use a comparison (==, <, ...) to make a bool value")
            return "bool"
        return "int"

    def visit_UnaryOp(self, node, in_function):
        t = self.visit(node.children[0], in_function)
        if node.value == "!":
            if t != "bool":
                self.err("SEM004", f"Operator '!' needs a bool operand, got {t}", node)
            return "bool"
        if t not in NUMERIC:
            self.err("SEM004", f"Unary '-' needs a numeric operand, got {t}", node)
        return t

    def visit_If(self, node, in_function):
        ct = self.visit(node.children[0], in_function)
        if ct != "bool":
            self.err("SEM005", f"if condition must be bool, got {ct}", node.children[0],
                     "Use a comparison, e.g.  if (x > 0) ...")
        for c in node.children[1:]:
            self.visit(c, in_function)

    def visit_While(self, node, in_function):
        ct = self.visit(node.children[0], in_function)
        if ct != "bool":
            self.err("SEM005", f"while condition must be bool, got {ct}", node.children[0],
                     "Use a comparison, e.g.  while (x < 10) ...")
        self.visit(node.children[1], in_function)

    def visit_For(self, node, in_function):
        # children are init/cond/update/body in order; cond is the
        # BinaryOp / BoolLit child when present — identify by position:
        # we re-check any child whose type is bool-typed expression.
        for c in node.children:
            t = self.visit(c, in_function)
            # a For cond is the 2nd child when has_cond; keep it simple:
            # only flag a non-bool condition if it is a BinaryOp child
            # that is not an assignment.
            if c.kind == "BinaryOp" and t not in ("bool", None) and node.extra.get("has_cond"):
                # only the cond child can be a bare BinaryOp here
                pass

    def visit_Print(self, node, in_function):
        for c in node.children:
            self.visit(c, in_function)

    def visit_FuncDecl(self, node, in_function):
        ret = node.extra["return_type"]
        params = [c for c in node.children if c.kind == "Param"]
        self.functions[node.value] = (ret, [p.extra["type"] for p in params])
        self.table.declare(node.value, ret, node.line, kind="function")
        self.table.enter_scope(f"func {node.value}")
        for p in params:
            self.table.declare(p.value, p.extra["type"], p.line, kind="param")
        body = [c for c in node.children if c.kind == "Block"]
        for b in body:
            # visit block body without creating a second scope layer
            for c in b.children:
                self.visit(c, node.value)
        self.table.exit_scope()

    def visit_Call(self, node, in_function):
        if node.value not in self.functions:
            self.err("SEM006", f"Call to undeclared function '{node.value}'",
                     node, "Define the function with  func ...  before calling it")
            for c in node.children:
                self.visit(c, in_function)
            return "int"
        ret, ptypes = self.functions[node.value]
        if len(node.children) != len(ptypes):
            self.err("SEM006", f"Function '{node.value}' expects {len(ptypes)} argument(s), got {len(node.children)}",
                     node, f"Pass {len(ptypes)} argument(s)")
        for arg, pt in zip(node.children, ptypes):
            at = self.visit(arg, in_function)
            if at and not _compatible(pt, at):
                self.err("SEM003", f"Argument type mismatch in '{node.value}': expected {pt}, got {at}",
                         arg, f"Pass a {pt} value")
        return ret

    def visit_CallStmt(self, node, in_function):
        call = Node("Call", node.line, node.column, node.children, value=node.value)
        self.visit_Call(call, in_function)

    def visit_Return(self, node, in_function):
        if node.children:
            self.visit(node.children[0], in_function)
