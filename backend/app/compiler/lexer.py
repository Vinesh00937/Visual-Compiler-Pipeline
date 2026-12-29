"""Lexical analyzer for VisiLang.

Recognises keywords, identifiers, int/float/string/bool literals,
arithmetic / relational / logical / assignment operators, delimiters,
line & block comments, and reports invalid characters with line/column.
"""
from __future__ import annotations
from dataclasses import dataclass
from .errors import Diagnostic

KEYWORDS = {
    "int", "float", "string", "bool", "if", "else", "while", "for",
    "print", "input", "return", "func", "true", "false", "void",
}
TYPE_KEYWORDS = {"int", "float", "string", "bool", "void"}

# token-type -> category, used for colouring in the UI
CATEGORIES = {
    "KEYWORD": "Keyword", "IDENTIFIER": "Identifier",
    "INT_LITERAL": "Constant", "FLOAT_LITERAL": "Constant",
    "STRING_LITERAL": "Constant", "BOOL_LITERAL": "Constant",
    "OPERATOR": "Operator", "DELIMITER": "Delimiter",
    "ASSIGN": "Operator", "EOF": "Delimiter", "INVALID": "Invalid",
}

MULTI_OPS = ["==", "!=", "<=", ">=", "&&", "||", "+=", "-=", "*=", "/="]
SINGLE_OPS = set("+-*/%<>!&|=")
DELIMITERS = set(";,(){}")


@dataclass
class Token:
    number: int
    lexeme: str
    type: str
    category: str
    line: int
    column: int

    def to_dict(self):
        return {"number": self.number, "lexeme": self.lexeme,
                "type": self.type, "category": self.category,
                "line": self.line, "column": self.column}


def tokenize(source: str):
    """Return (tokens, diagnostics). Never raises on bad input."""
    tokens, diagnostics = [], []
    i, line, col, n = 0, 1, 1, 1
    L = len(source)

    def advance(k=1):
        nonlocal i, line, col
        for _ in range(k):
            if i < L and source[i] == "\n":
                line += 1; col = 1
            else:
                col += 1
            i += 1

    def add(lexeme, typ, l, c):
        nonlocal n
        tokens.append(Token(n, lexeme, typ, CATEGORIES.get(typ, typ), l, c))
        n += 1

    while i < L:
        ch = source[i]
        if ch in " \t\r":
            advance(); continue
        if ch == "\n":
            advance(); continue
        # // comment
        if source.startswith("//", i):
            while i < L and source[i] != "\n":
                advance()
            continue
        # /* ... */ comment
        if source.startswith("/*", i):
            sl, sc = line, col
            advance(2); closed = False
            while i < L:
                if source.startswith("*/", i):
                    advance(2); closed = True; break
                advance()
            if not closed:
                diagnostics.append(Diagnostic("LEX001", "LEXICAL",
                    "Unterminated block comment", sl, sc,
                    "Close the comment with */"))
            continue
        sl, sc = line, col
        # string literal
        if ch == '"':
            advance(); buf = []
            while i < L and source[i] != '"':
                if source[i] == "\n":
                    break
                if source[i] == "\\" and i + 1 < L and source[i+1] in '"\\n':
                    buf.append({"n": "\n"}.get(source[i+1], source[i+1]))
                    advance(2); continue
                buf.append(source[i]); advance()
            if i < L and source[i] == '"':
                advance(); add('"' + "".join(buf) + '"', "STRING_LITERAL", sl, sc)
            else:
                diagnostics.append(Diagnostic("LEX002", "LEXICAL",
                    "Unterminated string literal", sl, sc,
                    'Close the string with a "'))
                add('"' + "".join(buf), "STRING_LITERAL", sl, sc)
            continue
        # number: int / float
        if ch.isdigit():
            start = i
            while i < L and source[i].isdigit():
                advance()
            is_float = False
            if i < L and source[i] == "." and i + 1 < L and source[i+1].isdigit():
                is_float = True; advance()
                while i < L and source[i].isdigit():
                    advance()
            add(source[start:i], "FLOAT_LITERAL" if is_float else "INT_LITERAL", sl, sc)
            continue
        # identifier / keyword
        if ch.isalpha() or ch == "_":
            start = i
            while i < L and (source[i].isalnum() or source[i] == "_"):
                advance()
            word = source[start:i]
            if word in ("true", "false"):
                add(word, "BOOL_LITERAL", sl, sc)
            elif word in KEYWORDS:
                add(word, "KEYWORD", sl, sc)
            else:
                add(word, "IDENTIFIER", sl, sc)
            continue
        # multi-char operators
        two = source[i:i+2]
        if two in MULTI_OPS:
            typ = "ASSIGN" if two.endswith("=") and two not in ("==", "!=", "<=", ">=") else "OPERATOR"
            add(two, typ, sl, sc); advance(2); continue
        if ch in SINGLE_OPS:
            add(ch, "ASSIGN" if ch == "=" else "OPERATOR", sl, sc); advance(); continue
        if ch in DELIMITERS:
            add(ch, "DELIMITER", sl, sc); advance(); continue
        diagnostics.append(Diagnostic("LEX003", "LEXICAL",
            f"Invalid character '{ch}'", sl, sc,
            "Remove this character or replace it with a valid token"))
        add(ch, "INVALID", sl, sc); advance()

    add("$", "EOF", line, col)
    return tokens, diagnostics
