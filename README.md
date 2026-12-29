# Visual Compiler Pipeline & Intermediate Code Generator

A complete, working visual compiler platform for **VisiLang**, a small
typed language designed for this project. Write source code, compile it,
and explore every phase — lexer, parser, AST, semantic analysis, symbol
table, three-address code, optimization, and target code — in an
interactive interface. Every phase runs on the real output of the
previous phase. Nothing is hardcoded.

## Quick start

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
# open http://127.0.0.1:8000
```

API docs (auto-generated): http://127.0.0.1:8000/docs

Run the tests:

```bash
cd backend
.venv/bin/python -m pytest tests/ -q
# 18 passed (verified 2026-11-17)
```

Compile from Python directly, without the server:

```python
from app.compiler import compile_source
result = compile_source("int a = 2 + 3 * 4;\nprint(a);")
print(result["success"])                 # True
print([i["text"] for i in result["tac"]])
print(result["target_code"])
```

## What it does

| Phase | What really happens |
|---|---|
| 1. Lexical analysis | `lexer.py` scans the source into tokens with type, category, line and column; invalid characters and unterminated strings/comments are reported with codes (LEX001–LEX003). |
| 2. Syntax analysis | `parser.py` is a recursive-descent (predictive, LL(1)-style) parser for the documented grammar. It builds a real AST, keeps a parser trace, and reports syntax errors with line/column and a suggested fix. |
| 3. Semantic analysis | `semantic.py` checks declaration-before-use, duplicate declarations, type compatibility (int widens to float), operator and condition types, and function arity/argument types. |
| 4. Symbol table | `symbol_table.py` keeps nested scopes, with id, name, type, scope, line, initial value and kind, plus a change log. |
| 5. Intermediate code | `ir.py` generates Three-Address Code, quadruples, triples and indirect triples from the AST — e.g. `a = b + c * d` becomes `t1 = c * d; t2 = b + t1; a = t2`. |
| 6. Optimization | `optimizer.py` performs constant folding, constant propagation, copy propagation, common-subexpression elimination, algebraic simplification, dead-code and unreachable-code elimination — each recorded with before/after and why. It also builds basic blocks and a control-flow graph. |
| 7. Target code | `target.py` emits a documented educational assembly language (MOV/ADD/SUB/MUL/DIV/LOAD/STORE/CMP/JMP/PRINT/CALL) with round-robin register allocation over R0–R3. |

If a phase fails, later phases do not run — the result reports
`failed_phase` and the exact diagnostics.

## API

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/health` | GET | Service status |
| `/api/compile` | POST | Full pipeline; body `{"source": "...", "save_history": true}` |
| `/api/tokenize` | POST | Live lexical analysis only |
| `/api/grammar` | GET | Grammar rules, FIRST/FOLLOW sets, LL(1) table |
| `/api/history` | GET | Recent compilations (`?limit=20`) |
| `/api/history/{id}` | GET / DELETE | Reopen / delete one compilation |

Every response is structured JSON; see `docs/api.md`.

## Project structure

```
visual-compiler-pipeline/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entry point, serves frontend
│   │   ├── api/routes.py           # /api/* endpoints
│   │   ├── core/database.py        # SQLite history (SQLAlchemy)
│   │   └── compiler/
│   │       ├── lexer.py  parser.py  ast_nodes.py
│   │       ├── semantic.py  symbol_table.py
│   │       ├── ir.py  optimizer.py  target.py
│   │       ├── grammar.py  pipeline.py  errors.py
│   ├── tests/                      # pytest: unit + API tests
│   └── requirements.txt
├── frontend/
│   ├── index.html  css/style.css  js/app.js
├── samples/                        # 5 VisiLang programs (04 = optimizer demo, 05 = errors)
├── docs/
│   ├── language-spec.md            # VisiLang specification
│   ├── architecture.md             # modules, data flow, diagrams
│   ├── api.md                      # API reference
│   └── user-manual.md              # how to use the app
└── scripts/run.sh                  # one-command start
```

## The language — VisiLang (summary)

Types `int, float, string, bool`; `if / else`, `while`, `for`,
`func`, `print`, `return`; operators `+ - * / % == != < <= > >= && || !`
and `= += -= *= /=`; `//` and `/* */` comments. Full specification:
`docs/language-spec.md`.

```visilang
int a = 2 + 3 * 4;
int b = a * 2;
if (b > 10) {
    print("big:", b);
} else {
    print("small:", b);
}
```

## Frontend

Dark/light themes, a dashboard overview (status, tokens, TAC,
optimized TAC, errors, compile time) with a 7-phase progress strip,
sample programs, live token view, step-by-step
compilation (Next / Previous / Reset), clickable pipeline, expandable
AST tree, token/symbol/TAC/quadruple/triple tables, before-and-after
optimization with reasons, basic blocks and CFG, target code,
educational-mode explanations, compilation history (reopen any run),
and JSON / text-report export. No build step — it is plain HTML/CSS/JS
served by the backend.

## Limitations (honest)

- VisiLang has no arrays, pointers, structs or user input at runtime;
  `input` is a reserved keyword for future work.
- The optimizer works on straight-line TAC plus labels/jumps; it does
  not do loop-invariant motion or register allocation beyond the
  documented round-robin strategy.
- `&&` / `||` are emitted as boolean TAC operations, not short-circuit
  jumps (documented in the language spec).
- The compiler does not execute VisiLang programs — it compiles and
  visualizes them; target code is educational assembly, not machine code.
- Source is limited to 50,000 characters per request.

## Security

Input is validated (length limit, Pydantic models); user source is
never executed on the host; compilation is pure string-to-string
transformation with no `eval`/`exec` of user code.
