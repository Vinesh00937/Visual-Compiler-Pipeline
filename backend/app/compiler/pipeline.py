"""The compilation pipeline: runs each phase on the previous
phase's real output, gates later phases on earlier success, and
returns one structured result the API and the frontend share.
"""
from __future__ import annotations
import time
from .lexer import tokenize
from .parser import Parser
from .semantic import SemanticAnalyzer
from .ir import IRGenerator, quadruples, triples, indirect_triples
from .optimizer import optimize, basic_blocks, control_flow_graph
from .target import TargetGenerator
from .grammar import grammar_data

PHASES = ["lexical", "syntax", "semantic", "symbol_table",
          "intermediate", "optimization", "target"]


def compile_source(source: str):
    t0 = time.perf_counter()
    steps = []  # timeline entries
    errors, warnings = [], []

    def step(phase, status, detail=""):
        steps.append({"phase": phase, "status": status, "detail": detail})

    # Phase 1 — Lexical
    tokens, lex_diags = tokenize(source)
    errors += [d.to_dict() for d in lex_diags]
    step("lexical", "error" if lex_diags else "ok",
         f"{len(tokens)-1} tokens" if not lex_diags else f"{len(lex_diags)} lexical error(s)")
    if lex_diags:
        return _fail(source, tokens, errors, warnings, steps, t0, "lexical")

    # Phase 2 — Syntax
    parser = Parser(tokens)
    ast = parser.parse()
    errors += [d.to_dict() for d in parser.diagnostics]
    step("syntax", "error" if parser.diagnostics else "ok",
         "AST built" if not parser.diagnostics else f"{len(parser.diagnostics)} syntax error(s)")
    if parser.diagnostics:
        return _fail(source, tokens, errors, warnings, steps, t0, "syntax",
                     ast=ast, parser_trace=parser.trace)

    # Phase 3 — Semantic + Phase 4 — Symbol table
    analyzer = SemanticAnalyzer()
    table, sem_diags, sem_warns = analyzer.analyze(ast)
    errors += [d.to_dict() for d in sem_diags]
    warnings += [d.to_dict() for d in sem_warns]
    step("semantic", "error" if sem_diags else "ok",
         "No semantic errors" if not sem_diags else f"{len(sem_diags)} semantic error(s)")
    step("symbol_table", "ok", f"{len(table.all_symbols)} symbol(s), {len(table.changes)} change(s)")
    if sem_diags:
        return _fail(source, tokens, errors, warnings, steps, t0, "semantic",
                     ast=ast, parser_trace=parser.trace,
                     symbol_table=table.to_dict(), symbol_changes=table.changes)

    # Phase 5 — IR
    gen = IRGenerator()
    tac = gen.generate(ast)
    step("intermediate", "ok", f"{len(tac)} three-address instruction(s)")
    quads = quadruples(tac)
    tris = triples(tac)
    ind = indirect_triples(tac)

    # Phase 6 — Optimization + CFG
    opt = optimize(tac)
    blocks = basic_blocks(opt.code)
    cfg = control_flow_graph(opt.code, blocks)
    step("optimization", "ok",
         f"{opt.stats['rules_applied']} rule(s) applied, "
         f"{opt.stats['original_instructions']} -> {opt.stats['optimized_instructions']} instructions")
    step("target", "ok", "")  # filled below

    # Phase 7 — Target code
    target = TargetGenerator().generate(opt.code)
    steps[-1]["detail"] = f"{len(target)} assembly line(s)"

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "success": True, "source": source,
        "tokens": [t.to_dict() for t in tokens],
        "ast": ast.to_dict(), "parser_trace": parser.trace,
        "symbol_table": table.to_dict(), "symbol_changes": table.changes,
        "tac": [i.to_dict() for i in tac],
        "quadruples": quads, "triples": tris, "indirect_triples": ind,
        "optimized_tac": [i.to_dict() for i in opt.code],
        "optimizations": opt.applied, "optimization_stats": opt.stats,
        "basic_blocks": blocks, "cfg": cfg,
        "target_code": target,
        "grammar": grammar_data(),
        "errors": errors, "warnings": warnings,
        "steps": steps, "failed_phase": None,
        "metrics": {"tokens": len(tokens) - 1, "errors": len(errors),
                    "warnings": len(warnings), "tac_instructions": len(tac),
                    "optimized_instructions": len(opt.code),
                    "symbols": len(table.all_symbols),
                    "compile_time_ms": elapsed_ms},
    }


def _fail(source, tokens, errors, warnings, steps, t0, failed_phase,
          ast=None, parser_trace=None, symbol_table=None, symbol_changes=None):
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "success": False, "source": source,
        "tokens": [t.to_dict() for t in tokens],
        "ast": ast.to_dict() if ast else None,
        "parser_trace": parser_trace or [],
        "symbol_table": symbol_table or [], "symbol_changes": symbol_changes or [],
        "tac": [], "quadruples": [], "triples": [],
        "indirect_triples": {"triples": [], "statement_list": []},
        "optimized_tac": [], "optimizations": [],
        "optimization_stats": {"original_instructions": 0,
                               "optimized_instructions": 0, "removed": 0,
                               "rules_applied": 0},
        "basic_blocks": [], "cfg": {"nodes": [], "edges": []},
        "target_code": [], "grammar": grammar_data(),
        "errors": errors, "warnings": warnings,
        "steps": steps, "failed_phase": failed_phase,
        "metrics": {"tokens": len(tokens) - 1, "errors": len(errors),
                    "warnings": len(warnings), "tac_instructions": 0,
                    "optimized_instructions": 0,
                    "symbols": len(symbol_table or []),
                    "compile_time_ms": elapsed_ms},
    }
