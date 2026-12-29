"""Target code generation for a simple educational assembly language.

Instruction set (documented in docs/language-spec.md):
  MOV Rd, src     ; Rd = src (immediate, variable or register)
  ADD/SUB/MUL/DIV/MOD Rd, a, b
  LOAD Rd, var    ; STORE var, Rs
  CMP a, b        ; JMP/JE/JNE/JLT/JLE/JGT/JGE label
  JMP label       ; LABEL:
  PRINT x         ; CALL f, n   ; RET x
  PUSH x / POP Rd

Register assignment: a small pool R0..R3 with a documented
round-robin allocator; variables live in memory (STORE/LOAD).
"""
from __future__ import annotations
import re

REGISTERS = ["R0", "R1", "R2", "R3"]
NUM = re.compile(r"^-?\d+(\.\d+)?$")


class TargetGenerator:
    def __init__(self):
        self.lines = []
        self._reg = 0
        self.var_reg = {}   # variable -> register holding it (cache)
        self.alloc_log = []

    def alloc(self):
        r = REGISTERS[self._reg % len(REGISTERS)]
        self._reg += 1
        return r

    def reg_for(self, name):
        """Return a register holding `name`, loading it if needed."""
        if name in self.var_reg:
            return self.var_reg[name]
        r = self.alloc()
        if NUM.match(name or ""):
            self.lines.append(f"  MOV {r}, #{name}")
        elif name.startswith('"'):
            self.lines.append(f"  MOV {r}, {name}")
        else:
            self.lines.append(f"  LOAD {r}, {name}")
        self.var_reg[name] = r
        self.alloc_log.append(f"{name} -> {r}")
        return r

    def generate(self, code):
        self.lines = ["; --- Target code (educational assembly) ---",
                      "; Registers: R0-R3, round-robin allocation",
                      "; Variables live in memory; LOAD/STORE move them"]
        for ins in code:
            self.gen(ins)
        self.lines.append("  HALT")
        return self.lines

    def gen(self, ins):
        op, a1, a2, res = ins.op, ins.arg1, ins.arg2, ins.result
        if op == "label":
            self.lines.append(f"{res}:")
            return
        if op == "goto":
            self.lines.append(f"  JMP {res}")
            return
        if op == "ifFalse":
            r = self.reg_for(a1)
            self.lines.append(f"  CMP {r}, #0")
            self.lines.append(f"  JE {res}")
            return
        if op == "if":
            r = self.reg_for(a1)
            self.lines.append(f"  CMP {r}, #0")
            self.lines.append(f"  JNE {res}")
            return
        if op == "print":
            if NUM.match(a1 or "") or a1.startswith('"'):
                self.lines.append(f"  PRINT {a1}")
            else:
                self.lines.append(f"  PRINT {self.reg_for(a1)}")
            return
        if op == "param":
            self.lines.append(f"  PUSH {self.reg_for(a1) if a1 and not NUM.match(a1) else a1}")
            return
        if op == "call":
            r = self.alloc()
            self.lines.append(f"  CALL {a1}, {a2}")
            self.lines.append(f"  MOV {r}, R0   ; return value")
            self.var_reg[res] = r
            return
        if op == "return":
            self.lines.append(f"  RET {self.reg_for(a1) if a1 else ''}")
            return
        if op == "=":
            if NUM.match(a1 or "") or a1.startswith('"'):
                r = self.alloc()
                self.lines.append(f"  MOV {r}, #{a1}" if NUM.match(a1) else f"  MOV {r}, {a1}")
                self.lines.append(f"  STORE {res}, {r}")
                self.var_reg[res] = r
            else:
                r = self.reg_for(a1)
                self.lines.append(f"  STORE {res}, {r}")
                self.var_reg[res] = r
            return
        if op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">="):
            asm = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD"}.get(op)
            if asm:
                ra = self.reg_for(a1); rb = self.reg_for(a2)
                rd = self.alloc()
                self.lines.append(f"  {asm} {rd}, {ra}, {rb}")
                self.var_reg[res] = rd
            else:
                ra = self.reg_for(a1); rb = self.reg_for(a2)
                rd = self.alloc()
                self.lines.append(f"  CMP {ra}, {rb}")
                jmp = {"==": "JE", "!=": "JNE", "<": "JLT", "<=": "JLE",
                       ">": "JGT", ">=": "JGE"}[op]
                self.lines.append(f"  {jmp} __true_{rd}")
                self.lines.append(f"  MOV {rd}, #0")
                self.lines.append(f"  JMP __end_{rd}")
                self.lines.append(f"__true_{rd}:")
                self.lines.append(f"  MOV {rd}, #1")
                self.lines.append(f"__end_{rd}:")
                self.var_reg[res] = rd
            return
        if op in ("&&", "||"):
            ra = self.reg_for(a1); rb = self.reg_for(a2)
            rd = self.alloc()
            self.lines.append(f"  {'AND' if op == '&&' else 'OR'} {rd}, {ra}, {rb}")
            self.var_reg[res] = rd
            return
        if op == "!":
            ra = self.reg_for(a1); rd = self.alloc()
            self.lines.append(f"  NOT {rd}, {ra}")
            self.var_reg[res] = rd
            return
        # unknown op: keep a comment so nothing is silently dropped
        self.lines.append(f"  ; unhandled TAC: {ins.text()}")
