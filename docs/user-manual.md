# User Manual

## Starting the app

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000 — the frontend is served by the same server,
so no separate frontend server is needed.

## Workflow

1. **Write or load code.** Type VisiLang in the editor, or click a
   sample on the left (01 Arithmetic, 02 If-else + while, 03 For +
   function, 04 Optimization demo, 05 Errors on purpose). Tokens
   appear live under the editor as you type.
2. **Compile.** Press **Compile**. The pipeline list on the left shows
   each phase with its status and a short detail line.
3. **Explore a phase.** Click a phase in the pipeline list, or a tab:
   Tokens, AST, Symbol Table, TAC / Quadruples / Triples,
   Optimization, Control Flow Graph, Target Code, Grammar.
4. **Step through.** Use **Next step** / **Previous step** to walk the
   pipeline one phase at a time; **Reset** clears the result.
5. **Read the explanations.** With Educational mode on, each tab
   starts with a plain-language explanation of that phase.
6. **Check errors.** Errors and warnings appear in the Errors panel
   with code, line/column and a suggested correction. If a phase
   fails, later phases are empty — fix the error and compile again.
7. **Reopen history.** Click any entry under Compilation history to
   reload that run (source + all phases).
8. **Export.** **Export JSON** downloads the full compilation result;
   **Download report** downloads a plain-text report (source, TAC,
   optimized TAC, target code).

## Themes

The **Light / Dark** button in the top bar switches the whole
interface. Your choice lasts for the page session.

## Tips for learning

- Start with sample 04 to see the optimizer: constant folding turns
  `2 + 3` into `5`, the repeated `a * 4` is eliminated once, and
  `b + 0` simplifies to `b`.
- Open sample 05 and read each error's suggestion — it tells you
  exactly how to fix it.
- In the Grammar tab, check the FIRST/FOLLOW sets against your
  Compiler Construction notes: `FIRST(E)`, `FOLLOW(E')` and the LL(1)
  table for the expression grammar are all there, with no conflicts.
- Compare the **Before / after** tables in the Optimization tab with
  the **Target code** tab: target code is generated from the
  *optimized* TAC, not the original.

## Troubleshooting

- **"Backend not reachable"** — the server is not running. Start it
  with the `uvicorn` command above and refresh.
- **Compile succeeds but a tab is empty** — that phase genuinely
  produced no output for this program (e.g. no optimization rules
  fired because the code was already minimal).
- **History is empty** — history is stored only when compilations
  are saved (the default). It lives in `backend/history.db`.
