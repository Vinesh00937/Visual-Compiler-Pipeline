"""Grammar documentation data: FIRST / FOLLOW sets and the LL(1) table
for the expression sub-grammar of VisiLang (the part that is LL(1)).

E  -> T E'        E' -> + T E' | - T E' | epsilon
T  -> F T'        T' -> * F T' | / F T' | % F T' | epsilon
F  -> ( E ) | id | num | string | true | false | ! F | - F
"""
FIRST = {
    "E": ["(", "id", "num", "string", "true", "false", "!", "-"],
    "E'": ["+", "-", "epsilon"],
    "T": ["(", "id", "num", "string", "true", "false", "!", "-"],
    "T'": ["*", "/", "%", "epsilon"],
    "F": ["(", "id", "num", "string", "true", "false", "!", "-"],
}
FOLLOW = {
    "E": [")", "$", ";", ","],
    "E'": [")", "$", ";", ","],
    "T": ["+", "-", ")", "$", ";", ","],
    "T'": ["+", "-", ")", "$", ";", ","],
    "F": ["*", "/", "%", "+", "-", ")", "$", ";", ","],
}
# LL(1) table: (non-terminal, terminal) -> production
LL1_TABLE = {
    ("E", "("): "E -> T E'", ("E", "id"): "E -> T E'", ("E", "num"): "E -> T E'",
    ("E", "string"): "E -> T E'", ("E", "true"): "E -> T E'",
    ("E", "false"): "E -> T E'", ("E", "!"): "E -> T E'", ("E", "-"): "E -> T E'",
    ("E'", "+"): "E' -> + T E'", ("E'", "-"): "E' -> - T E'",
    ("E'", ")"): "E' -> epsilon", ("E'", "$"): "E' -> epsilon",
    ("E'", ";"): "E' -> epsilon", ("E'", ","): "E' -> epsilon",
    ("T", "("): "T -> F T'", ("T", "id"): "T -> F T'", ("T", "num"): "T -> F T'",
    ("T", "string"): "T -> F T'", ("T", "true"): "T -> F T'",
    ("T", "false"): "T -> F T'", ("T", "!"): "T -> F T'", ("T", "-"): "T -> F T'",
    ("T'", "*"): "T' -> * F T'", ("T'", "/"): "T' -> / F T'",
    ("T'", "%"): "T' -> % F T'",
    ("T'", "+"): "T' -> epsilon", ("T'", "-"): "T' -> epsilon",
    ("T'", ")"): "T' -> epsilon", ("T'", "$"): "T' -> epsilon",
    ("T'", ";"): "T' -> epsilon", ("T'", ","): "T' -> epsilon",
    ("F", "("): "F -> ( E )", ("F", "id"): "F -> id",
    ("F", "num"): "F -> num", ("F", "string"): "F -> string",
    ("F", "true"): "F -> true", ("F", "false"): "F -> false",
    ("F", "!"): "F -> ! F", ("F", "-"): "F -> - F",
}
GRAMMAR_RULES = [
    "Program  -> StmtList EOF",
    "StmtList -> Stmt StmtList | epsilon",
    "Stmt     -> Decl | Assign | If | While | For | Print | Block | FuncDecl | Return",
    "Decl     -> Type ID ( = Expr )? ;",
    "Assign   -> ID ( = | += | -= | *= | /= ) Expr ;",
    "If       -> if ( Expr ) Block ( else Block )?",
    "While    -> while ( Expr ) Block",
    "For      -> for ( Decl | Assign | ;  Expr? ; Assign? ) Block",
    "Print    -> print ( ExprList ) ;",
    "Block    -> { StmtList }",
    "Expr     -> OrExpr   ( || has lowest precedence )",
    "E  -> T E'     E' -> + T E' | - T E' | epsilon",
    "T  -> F T'     T' -> * F T' | / F T' | % F T' | epsilon",
    "F  -> ( Expr ) | ID | INT | FLOAT | STRING | BOOL | ! F | - F",
]


def grammar_data():
    rows = []
    for (nt, term), prod in sorted(LL1_TABLE.items()):
        rows.append({"non_terminal": nt, "terminal": term, "production": prod})
    return {"rules": GRAMMAR_RULES, "first": FIRST, "follow": FOLLOW,
            "ll1_table": rows, "conflicts": []}
