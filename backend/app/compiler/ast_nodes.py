"""Abstract Syntax Tree node definitions for VisiLang."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Node:
    kind: str
    line: int = 1
    column: int = 1
    children: list = field(default_factory=list)
    value: Any = None
    extra: dict = field(default_factory=dict)

    def to_dict(self):
        return {"kind": self.kind, "line": self.line, "column": self.column,
                "value": self.value, "extra": self.extra,
                "children": [c.to_dict() if isinstance(c, Node) else c
                             for c in self.children]}

    def label(self):
        if self.value is not None:
            return f"{self.kind}: {self.value}"
        return self.kind
