# API Reference

Base URL when running locally: `http://127.0.0.1:8000`
Interactive docs: `/docs` (Swagger UI), `/redoc`.

## `GET /api/health`

```json
{"status": "ok", "service": "visual-compiler-pipeline"}
```

## `POST /api/compile`

Request:

```json
{"source": "int a = 2 + 3;\nprint(a);", "save_history": true}
```

Response (abridged — full shape is the `compile_source` result):

```json
{
  "success": true,
  "failed_phase": null,
  "tokens": [{"number": 1, "lexeme": "int", "type": "KEYWORD",
              "category": "Keyword", "line": 1, "column": 1}],
  "ast": {"kind": "Program", "children": []},
  "parser_trace": ["Program -> StmtList EOF"],
  "symbol_table": [{"id": 1, "name": "a", "type": "int",
                    "scope": "global", "line": 1, "initial": "", "kind": "variable"}],
  "tac": [{"op": "=", "arg1": "5", "arg2": "", "result": "a", "text": "a = 5"}],
  "quadruples": [{"index": 0, "op": "=", "arg1": "5", "arg2": "", "result": "a"}],
  "triples": [{"index": 0, "op": "=", "arg1": "5", "arg2": ""}],
  "indirect_triples": {"triples": [], "statement_list": []},
  "optimized_tac": [],
  "optimizations": [{"rule": "Constant Folding", "before": "t1 = 2 + 3",
                     "after": "t1 = 5", "why": "..."}],
  "optimization_stats": {"original_instructions": 3,
                         "optimized_instructions": 2, "removed": 1,
                         "rules_applied": 1},
  "basic_blocks": [{"id": "B0", "instructions": []}],
  "cfg": {"nodes": ["B0"], "edges": []},
  "target_code": ["  MOV R0, #5", "  HALT"],
  "grammar": {"rules": [], "first": {}, "follow": {}, "ll1_table": []},
  "errors": [], "warnings": [],
  "steps": [{"phase": "lexical", "status": "ok", "detail": "9 tokens"}],
  "metrics": {"tokens": 9, "errors": 0, "warnings": 0,
              "tac_instructions": 3, "optimized_instructions": 2,
              "symbols": 1, "compile_time_ms": 0.82},
  "history_id": 1
}
```

Errors carry `code` (e.g. `LEX003`, `SYN001`, `SEM001`), `category`,
`message`, `line`, `column`, `suggestion`, `severity`.

## `POST /api/tokenize`

```json
{"source": "int x = 1;"}
→ {"tokens": [...], "diagnostics": [...]}
```

## `GET /api/grammar`

Returns `{"rules": [...], "first": {...}, "follow": {...},
"ll1_table": [{"non_terminal": "E", "terminal": "id",
"production": "E -> T E'"}], "conflicts": []}`.

## `GET /api/history?limit=20`

List of compilation summaries (no full result JSON).

## `GET /api/history/{id}`

Full stored compilation result, for reopening in the UI.

## `DELETE /api/history/{id}`

Deletes one stored compilation. Returns `{"deleted": id}`.
