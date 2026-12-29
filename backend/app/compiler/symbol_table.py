"""Scoped symbol table with nested scopes."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Symbol:
    sid: int
    name: str
    type: str
    scope: str
    line: int
    initial: str = ""
    kind: str = "variable"  # variable | param | function

    def to_dict(self):
        return {"id": self.sid, "name": self.name, "type": self.type,
                "scope": self.scope, "line": self.line,
                "initial": self.initial, "kind": self.kind}


class SymbolTable:
    def __init__(self):
        self.scopes = [{}]          # stack of dicts, index 0 = global
        self.scope_names = ["global"]
        self.all_symbols = []
        self._next_id = 1
        self.changes = []           # human-readable change log

    @property
    def current_scope(self):
        return self.scope_names[-1]

    def enter_scope(self, name):
        self.scopes.append({})
        self.scope_names.append(name)
        self.changes.append(f"Enter scope '{name}'")

    def exit_scope(self):
        if len(self.scopes) > 1:
            name = self.scope_names.pop()
            self.scopes.pop()
            self.changes.append(f"Exit scope '{name}'")

    def declare(self, name, typ, line, initial="", kind="variable"):
        if name in self.scopes[-1]:
            return None  # duplicate in same scope
        sym = Symbol(self._next_id, name, typ, self.current_scope, line, initial, kind)
        self._next_id += 1
        self.scopes[-1][name] = sym
        self.all_symbols.append(sym)
        self.changes.append(
            f"Declare {kind} '{name}' : {typ} in scope '{self.current_scope}' (line {line})")
        return sym

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def to_dict(self):
        return [s.to_dict() for s in self.all_symbols]
