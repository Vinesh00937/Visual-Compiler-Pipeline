"""Unit + integration tests for the real compiler pipeline.
Run:  pytest -q   (from backend/)
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.compiler import compile_source, tokenize
from app.compiler.lexer import tokenize as lex

VALID = "int a = 2 + 3 * 4;\nprint(a);"
LOOP = "int i = 0;\nint s = 0;\nwhile (i < 5) { s = s + i; i = i + 1; }\nprint(s);"


def test_lexer_tokens():
    toks, diags = lex("int x = 42; // hi\nfloat y = 3.5;")
    assert not diags
    lexemes = [t.lexeme for t in toks]
    assert lexemes[:5] == ["int", "x", "=", "42", ";"]
    assert any(t.type == "FLOAT_LITERAL" for t in toks)


def test_lexer_invalid_char():
    _, diags = lex("int x = @;")
    assert diags and diags[0].code == "LEX003"


def test_lexer_line_column():
    toks, _ = lex("int a;\nint b;")
    b = [t for t in toks if t.lexeme == "b"][0]
    assert (b.line, b.column) == (2, 5)


def test_valid_program_compiles():
    r = compile_source(VALID)
    assert r["success"], r["errors"]
    assert r["metrics"]["tokens"] > 0
    assert r["ast"]["kind"] == "Program"
    assert any(s["name"] == "a" for s in r["symbol_table"])
    assert r["tac"], "TAC must be generated"
    assert r["target_code"], "target code must be generated"


def test_tac_example_from_spec():
    # a = b + c * d  ->  t1 = c * d ; t2 = b + t1 ; a = t2
    r = compile_source("int b = 2;\nint c = 3;\nint d = 4;\nint a = b + c * d;")
    assert r["success"], r["errors"]
    texts = [i["text"] for i in r["tac"]]
    assert any("c * d" in t for t in texts)
    assert any(t.startswith("a =") for t in texts)


def test_undeclared_variable():
    r = compile_source("x = 1;")
    assert not r["success"]
    assert any(e["code"] == "SEM001" for e in r["errors"])


def test_duplicate_declaration():
    r = compile_source("int x = 1;\nint x = 2;")
    assert not r["success"]
    assert any(e["code"] == "SEM002" for e in r["errors"])


def test_type_mismatch():
    r = compile_source('string s = 42;')
    assert not r["success"]
    assert any(e["code"] == "SEM003" for e in r["errors"])


def test_syntax_error_blocks_later_phases():
    r = compile_source("int x = ;")
    assert not r["success"] and r["failed_phase"] == "syntax"
    assert r["tac"] == [] and r["target_code"] == []


def test_loop_and_if():
    r = compile_source(LOOP)
    assert r["success"], r["errors"]
    assert any(i["op"] == "ifFalse" for i in r["tac"])
    assert r["cfg"]["nodes"]


def test_constant_folding():
    r = compile_source("int a = 2 + 3;\nprint(a);")
    assert r["success"]
    assert any(o["rule"] == "Constant Folding" for o in r["optimizations"])
    assert r["optimization_stats"]["optimized_instructions"] <= r["optimization_stats"]["original_instructions"]


def test_dead_code_elimination():
    r = compile_source("int a = 2 + 3;\nint unused = 99;\nprint(a);")
    assert r["success"]
    assert any(o["rule"] == "Dead Code Elimination" for o in r["optimizations"])


def test_quadruples_triples_match_tac():
    r = compile_source(VALID)
    assert len(r["quadruples"]) == len(r["tac"])
    assert len(r["triples"]) == len(r["tac"])
    assert r["indirect_triples"]["statement_list"] == list(range(len(r["tac"])))


def test_all_samples_compile():
    samples = os.path.join(os.path.dirname(__file__), "..", "..", "samples")
    for name in sorted(os.listdir(samples)):
        if name.startswith("05"):  # deliberate errors
            continue
        src = open(os.path.join(samples, name)).read()
        r = compile_source(src)
        assert r["success"], f"{name}: {r['errors']}"
