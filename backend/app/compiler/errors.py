"""Structured compiler diagnostics.

Every diagnostic carries a code, category, message, position and a
suggested correction, so the frontend can render it exactly like a
real compiler instead of a generic failure.
"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Diagnostic:
    code: str
    category: str  # LEXICAL | SYNTAX | SEMANTIC | TYPE | OPTIMIZATION | CODEGEN
    message: str
    line: int = 1
    column: int = 1
    suggestion: str = ""
    severity: str = "error"  # error | warning

    def to_dict(self):
        return {
            "code": self.code, "category": self.category,
            "message": self.message, "line": self.line,
            "column": self.column, "suggestion": self.suggestion,
            "severity": self.severity,
        }


@dataclass
class CompileError(Exception):
    diagnostics: list = field(default_factory=list)

    def __str__(self):
        return "; ".join(d.message for d in self.diagnostics)
