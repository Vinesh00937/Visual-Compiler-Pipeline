"""Intermediate representation: Three-Address Code, quadruples,
triples and indirect triples — all generated from the same AST.
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class TACInstr:
    op: str          # e.g. +, *, =, goto, ifFalse, label, print, param, call
    arg1: str = ""
    arg2: str = ""
    result: str = ""

    def text(self):
        if self.op == "label":
            return f"{self.result}:"
        if self.op == "goto":
            return f"goto {self.result}"
        if self.op == "ifFalse":
            return f"ifFalse {self.arg1} goto {self.result}"
        if self.op == "if":
            return f"if {self.arg1} goto {self.result}"
        if self.op == "print":
            return f"print {self.arg1}"
        if self.op == "call":
            return f"{self.result} = call {self.arg1}, {self.arg2}"
        if self.op == "=":
            return f"{self.result} = {self.arg1}"
        if self.arg2:
            return f"{self.result} = {self.arg1} {self.op} {self.arg2}"
        if self.arg1:
            return f"{self.result} = {self.op} {self.arg1}"
        return f"{self.result} = {self.op}"

    def to_dict(self):
        return {"op": self.op, "arg1": self.arg1, "arg2": self.arg2,
                "result": self.result, "text": self.text()}


class IRGenerator:
    def __init__(self):
        self.code = []
        self._temp = 0
        self._label = 0

    def new_temp(self):
        self._temp += 1
        return f"t{self._temp}"

    def new_label(self):
        self._label += 1
        return f"L{self._label}"

    def emit(self, op, arg1="", arg2="", result=""):
        self.code.append(TACInstr(op, arg1, arg2, result))

    def generate(self, program):
        for stmt in program.children:
            self.gen_stmt(stmt)
        return self.code

    # -- statements ------------------------------------------------------
    def gen_stmt(self, node):
        if node is None:
            return
        fn = getattr(self, "gen_" + node.kind, None)
        if fn:
            fn(node)
        else:  # generic: walk children
            for c in node.children:
                if hasattr(c, "kind"):
                    self.gen_stmt(c)

    def gen_Program(self, node):
        for c in node.children:
            self.gen_stmt(c)

    def gen_Block(self, node):
        for c in node.children:
            self.gen_stmt(c)

    def gen_Decl(self, node):
        if node.children:
            val = self.gen_expr(node.children[0])
            self.emit("=", val, "", node.value)

    def gen_Assign(self, node):
        val = self.gen_expr(node.children[0]) if node.children else "0"
        op = node.extra.get("op", "=")
        if op == "=":
            self.emit("=", val, "", node.value)
        else:  # x += e  ->  x = x + e
            base = {"+=": "+", "-=": "-", "*=": "*", "/=": "/"}[op]
            t = self.new_temp()
            self.emit(base, node.value, val, t)
            self.emit("=", t, "", node.value)

    def gen_Print(self, node):
        for c in node.children:
            self.emit("print", self.gen_expr(c))

    def gen_If(self, node):
        cond = self.gen_expr(node.children[0])
        else_label = self.new_label()
        end_label = self.new_label()
        self.emit("ifFalse", cond, "", else_label)
        self.gen_stmt(node.children[1])
        self.emit("goto", "", "", end_label)
        self.emit("label", "", "", else_label)
        if len(node.children) > 2:
            self.gen_stmt(node.children[2])
        self.emit("label", "", "", end_label)

    def gen_While(self, node):
        start, end = self.new_label(), self.new_label()
        self.emit("label", "", "", start)
        cond = self.gen_expr(node.children[0])
        self.emit("ifFalse", cond, "", end)
        self.gen_stmt(node.children[1])
        self.emit("goto", "", "", start)
        self.emit("label", "", "", end)

    def gen_For(self, node):
        kids = node.children
        # children order: [init?, cond?, update?, body] — body is last
        body = kids[-1]
        rest = kids[:-1]
        init = rest[0] if node.extra.get("has_init") and rest else None
        cond = None
        update = None
        if node.extra.get("has_cond"):
            cond = rest[1] if len(rest) > 1 else (rest[0] if not init else None)
        if node.extra.get("has_update"):
            update = rest[-1]
        if init is not None:
            self.gen_stmt(init)
        start, end = self.new_label(), self.new_label()
        self.emit("label", "", "", start)
        if cond is not None:
            c = self.gen_expr(cond)
            self.emit("ifFalse", c, "", end)
        self.gen_stmt(body)
        if update is not None:
            self.gen_stmt(update)
        self.emit("goto", "", "", start)
        self.emit("label", "", "", end)

    def gen_Return(self, node):
        if node.children:
            self.emit("return", self.gen_expr(node.children[0]))

    def gen_FuncDecl(self, node):
        self.emit("label", "", "", f"func_{node.value}")
        for c in node.children:
            if c.kind == "Block":
                self.gen_stmt(c)

    def gen_CallStmt(self, node):
        for c in node.children:
            self.emit("param", self.gen_expr(c))
        t = self.new_temp()
        self.emit("call", node.value, str(len(node.children)), t)

    # -- expressions -----------------------------------------------------
    def gen_expr(self, node):
        if node.kind in ("IntLit", "FloatLit", "StringLit", "BoolLit"):
            return node.value
        if node.kind == "Var":
            return node.value
        if node.kind == "UnaryOp":
            v = self.gen_expr(node.children[0])
            t = self.new_temp()
            if node.value == "-":
                self.emit("-", "0", v, t)
            else:
                self.emit("!", v, "", t)
            return t
        if node.kind == "BinaryOp":
            # short-circuit && / || via jumps would complicate TAC;
            # emit them as ordinary boolean ops (documented in the spec)
            l = self.gen_expr(node.children[0])
            r = self.gen_expr(node.children[1])
            t = self.new_temp()
            self.emit(node.value, l, r, t)
            return t
        if node.kind == "Call":
            for c in node.children:
                self.emit("param", self.gen_expr(c))
            t = self.new_temp()
            self.emit("call", node.value, str(len(node.children)), t)
            return t
        # fallback: walk children
        last = "0"
        for c in node.children:
            if hasattr(c, "kind"):
                last = self.gen_expr(c)
        return last


def quadruples(code):
    return [{"index": i, "op": ins.op, "arg1": ins.arg1,
             "arg2": ins.arg2, "result": ins.result}
            for i, ins in enumerate(code)]


def triples(code):
    """Triples: result is implicit — the instruction index that holds it.
    Temporaries are referenced as (index)."""
    out = []
    temp_to_index = {}
    for i, ins in enumerate(code):
        def ref(x):
            return f"({temp_to_index[x]})" if x in temp_to_index else x
        out.append({"index": i, "op": ins.op,
                    "arg1": ref(ins.arg1), "arg2": ref(ins.arg2)})
        if ins.result.startswith("t"):
            temp_to_index[ins.result] = i
    return out


def indirect_triples(code):
    tri = triples(code)
    # statement list: pointers into the triple table, in execution order
    return {"triples": tri, "statement_list": list(range(len(tri)))}
