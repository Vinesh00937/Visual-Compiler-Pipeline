# Architecture

## Overview

```
User ──► Frontend (HTML/CSS/JS, no build step)
              │  fetch /api/compile, /api/tokenize, /api/history
              ▼
         FastAPI (backend/app/main.py)
              │  POST /api/compile
              ▼
         pipeline.compile_source(source)
              │
   ┌──────────┼──────────┬──────────┬──────────┬──────────┬──────────┐
   ▼          ▼          ▼          ▼          ▼          ▼          ▼
 Lexer →   Parser → Semantic → Symbol →   IR    → Optimizer →  Target
(tokenize) (AST)   (types)    (table)   (TAC)   (CFG, blocks) (assembly)
              │                                    │
              └──── SQLite history ─────────────────┘
```

Each phase consumes the previous phase's output and nothing else.
If a phase reports errors, `pipeline.py` stops and returns
`failed_phase`; later phases are not run and return empty results.

## Modules

| File | Responsibility |
|---|---|
| `compiler/errors.py` | `Diagnostic` (code, category, message, line, column, suggestion, severity) |
| `compiler/lexer.py` | Scanner: tokens, categories, line/column, comments, invalid-token diagnostics |
| `compiler/ast_nodes.py` | `Node` dataclass (kind, value, extra, children, `to_dict`) |
| `compiler/parser.py` | Recursive-descent parser, parser trace, syntax diagnostics, error recovery (`synchronize`) |
| `compiler/semantic.py` | Declaration, scope and type checking |
| `compiler/symbol_table.py` | Scoped symbol table + change log |
| `compiler/ir.py` | TAC generation, quadruples, triples, indirect triples |
| `compiler/optimizer.py` | 7 optimization passes, basic blocks, CFG |
| `compiler/target.py` | Educational assembly, round-robin R0–R3 allocation |
| `compiler/grammar.py` | FIRST/FOLLOW sets, LL(1) table, grammar rules |
| `compiler/pipeline.py` | Orchestration, phase gating, timing, result shape |
| `api/routes.py` | `/api/compile`, `/tokenize`, `/grammar`, `/history` |
| `core/database.py` | SQLAlchemy `Compilation` model (SQLite) |
| `main.py` | FastAPI app, CORS, static frontend serving |

## Data flow — one compile

1. `tokenize(source)` → `(tokens, lex_diagnostics)`.
2. `Parser(tokens).parse()` → AST + trace + syntax diagnostics.
3. `SemanticAnalyzer.analyze(ast)` → symbol table + semantic diagnostics.
4. `IRGenerator.generate(ast)` → TAC list.
5. `optimize(tac)` → optimized TAC + applied rules + stats;
   `basic_blocks` + `control_flow_graph` from optimized TAC.
6. `TargetGenerator.generate(optimized_tac)` → assembly lines.
7. Result JSON (tokens, AST, symbol table, TAC/quad/triple,
   optimizations, blocks, CFG, target code, errors, warnings,
   steps, metrics) is returned and, unless disabled, stored in SQLite.

## Design decisions

- **No build step for the frontend** — plain HTML/CSS/JS served by
  FastAPI, so the project runs with `uvicorn` alone.
- **One result shape** — the API, the history store and the frontend
  all use the dictionary returned by `compile_source`.
- **Pure transformations** — the compiler never executes user code;
  there is no `eval`/`exec` of source, and input is length-limited
  (50,000 chars).
- **SQLite for history** — local, zero-setup, one table.

## Diagrams

Use-case: a user writes/loads VisiLang code, compiles, steps through
phases, inspects a phase, reopens history, exports JSON/report.
Class diagram (core): `Parser` uses `Token`; `SemanticAnalyzer`
uses `SymbolTable`; `IRGenerator` produces `TACInstr`; `Optimizer`
consumes/produces `TACInstr`; `TargetGenerator` consumes `TACInstr`.
Sequence: Frontend → `POST /api/compile` → `compile_source` →
phases in order → SQLite insert → JSON response → frontend renders
per-phase panels.
