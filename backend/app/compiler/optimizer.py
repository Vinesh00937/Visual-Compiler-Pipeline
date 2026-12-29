"""Code optimization + basic blocks + control-flow graph.

Every transformation is real: it inspects the TAC list, rewrites it,
and records exactly which rule fired and why. Nothing is reported
unless it was actually performed.
"""
from __future__ import annotations
import re
from .ir import TACInstr

NUM = re.compile(r"^-?\d+(\.\d+)?$")


def _is_num(s):
    return bool(s) and NUM.match(s) is not None


def _num(s):
    return float(s) if "." in s else int(s)


def _fmt(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _eval(op, a, b):
    a, b = _num(a), _num(b)
    return {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b != 0 else None,
            "%": a % b if b != 0 else None, "==": int(a == b),
            "!=": int(a != b), "<": int(a < b), "<=": int(a <= b),
            ">": int(a > b), ">=": int(a >= b),
            "&&": int(bool(a) and bool(b)), "||": int(bool(a) or bool(b))}.get(op)


class OptimizationResult:
    def __init__(self, code, applied, stats):
        self.code, self.applied, self.stats = code, applied, stats


def optimize(code):
    """Run passes in order; return (new code, applied rules, stats)."""
    applied = []
    code = [TACInstr(i.op, i.arg1, i.arg2, i.result) for i in code]
    original_len = len(code)

    # 1. Constant folding + algebraic simplification
    for ins in code:
        if ins.op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||") \
                and _is_num(ins.arg1) and _is_num(ins.arg2):
            v = _eval(ins.op, ins.arg1, ins.arg2)
            if v is not None:
                applied.append({"rule": "Constant Folding",
                                "before": ins.text(),
                                "after": f"{ins.result} = {_fmt(v)}",
                                "why": f"Both operands are constants, so {ins.arg1} {ins.op} {ins.arg2} is known at compile time."})
                ins.op, ins.arg1, ins.arg2 = "=", _fmt(v), ""
        elif ins.op == "*" and (ins.arg1 in ("0", "1") or ins.arg2 in ("0", "1")):
            if ins.arg1 == "0" or ins.arg2 == "0":
                applied.append({"rule": "Algebraic Simplification", "before": ins.text(),
                                "after": f"{ins.result} = 0", "why": "x * 0 is always 0."})
                ins.op, ins.arg1, ins.arg2 = "=", "0", ""
            elif ins.arg1 == "1":
                applied.append({"rule": "Algebraic Simplification", "before": ins.text(),
                                "after": f"{ins.result} = {ins.arg2}", "why": "1 * x is x."})
                ins.op, ins.arg1, ins.arg2 = "=", ins.arg2, ""
            elif ins.arg2 == "1":
                applied.append({"rule": "Algebraic Simplification", "before": ins.text(),
                                "after": f"{ins.result} = {ins.arg1}", "why": "x * 1 is x."})
                ins.op, ins.arg1, ins.arg2 = "=", ins.arg1, ""
        elif ins.op == "+" and (ins.arg1 == "0" or ins.arg2 == "0"):
            keep = ins.arg2 if ins.arg1 == "0" else ins.arg1
            applied.append({"rule": "Algebraic Simplification", "before": ins.text(),
                            "after": f"{ins.result} = {keep}", "why": "x + 0 is x."})
            ins.op, ins.arg1, ins.arg2 = "=", keep, ""

    # 2. Constant propagation (only compiler temps tN, reset at control-flow boundaries)
    consts = {}
    def _is_temp(name): return bool(re.match(r'^t\d+$', name or ''))
    for ins in code:
        if ins.op in ("label", "goto", "ifFalse", "if", "call"):
            consts = {}
        # invalidate any temp whose value is redefined
        if ins.result in consts:
            consts.pop(ins.result, None)
        for attr in ("arg1", "arg2"):
            v = getattr(ins, attr)
            if v in consts and ins.op not in ("label",):
                before = ins.text()
                setattr(ins, attr, consts[v])
                applied.append({"rule": "Constant Propagation",
                                "before": before,
                                "after": ins.text(),
                                "why": f"{v} is known to be {consts[v]} here."})
        if ins.op == "=" and _is_num(ins.arg1) and _is_temp(ins.result):
            consts[ins.result] = ins.arg1
    # fold again after propagation
    for ins in code:
        if ins.op in ("+", "-", "*", "/", "%") and _is_num(ins.arg1) and _is_num(ins.arg2):
            v = _eval(ins.op, ins.arg1, ins.arg2)
            if v is not None:
                applied.append({"rule": "Constant Folding",
                                "before": ins.text(), "after": f"{ins.result} = {_fmt(v)}",
                                "why": "Propagation made both operands constant."})
                ins.op, ins.arg1, ins.arg2 = "=", _fmt(v), ""

    # 3. Copy propagation:  t = x  then use of t -> use x (reset at control-flow boundaries)
    copies = {}
    def _is_temp2(name): return bool(re.match(r'^t\d+$', name or ''))
    for ins in code:
        if ins.op in ("label", "goto", "ifFalse", "if", "call"):
            copies = {}
        if ins.result in copies:
            copies.pop(ins.result, None)
        for attr in ("arg1", "arg2"):
            v = getattr(ins, attr)
            if v in copies:
                before = ins.text()
                setattr(ins, attr, copies[v])
                applied.append({"rule": "Copy Propagation", "before": before,
                                "after": ins.text(),
                                "why": f"{v} is just a copy of {copies[v]}."})
        if ins.op == "=" and not _is_num(ins.arg1) and _is_temp2(ins.result) \
                and ins.arg1 and not ins.arg1.startswith("t"):
            copies[ins.result] = ins.arg1

    # 4. Common subexpression elimination
    seen = {}
    for ins in code:
        if ins.op in ("+", "-", "*", "/", "%") and ins.arg1 and ins.arg2:
            key = (ins.op, ins.arg1, ins.arg2)
            if key in seen:
                applied.append({"rule": "Common Subexpression Elimination",
                                "before": ins.text(),
                                "after": f"{ins.result} = {seen[key]}",
                                "why": f"{ins.arg1} {ins.op} {ins.arg2} was already computed."})
                ins.op, ins.arg1, ins.arg2 = "=", seen[key], ""
            else:
                seen[key] = ins.result

    # 5. Dead code elimination: temp defined but never used afterwards
    used = set()
    for ins in code:
        used.update([ins.arg1, ins.arg2])
    kept = []
    for ins in code:
        if ins.result.startswith("t") and ins.result not in used \
                and ins.op not in ("call",):
            applied.append({"rule": "Dead Code Elimination", "before": ins.text(),
                            "after": "(removed)", "why": f"{ins.result} is never used."})
            continue
        kept.append(ins)
    code = kept

    # 6. Unreachable code elimination: code after an unconditional goto
    #    until the next label.
    kept, unreachable = [], False
    for ins in code:
        if ins.op == "label":
            unreachable = False
            kept.append(ins); continue
        if unreachable:
            applied.append({"rule": "Unreachable Code Elimination",
                            "before": ins.text(), "after": "(removed)",
                            "why": "It follows an unconditional goto and has no label."})
            continue
        kept.append(ins)
        if ins.op == "goto":
            unreachable = True
    code = kept

    stats = {"original_instructions": original_len,
             "optimized_instructions": len(code),
             "removed": original_len - len(code),
             "rules_applied": len(applied)}
    return OptimizationResult(code, applied, stats)


def basic_blocks(code):
    """Split TAC into basic blocks; leaders are first instr, targets
    of jumps, and instructions following jumps."""
    leaders = {0}
    labels = {}
    for i, ins in enumerate(code):
        if ins.op == "label":
            labels[ins.result] = i
    for i, ins in enumerate(code):
        if ins.op in ("goto", "ifFalse", "if") and ins.result in labels:
            leaders.add(labels[ins.result])
        if ins.op in ("goto", "ifFalse", "if") and i + 1 < len(code):
            leaders.add(i + 1)
    blocks, cur = [], []
    for i, ins in enumerate(code):
        if i in leaders and cur:
            blocks.append(cur); cur = []
        cur.append({"index": i, "text": ins.text(), "op": ins.op,
                    "arg1": ins.arg1, "arg2": ins.arg2, "result": ins.result})
    if cur:
        blocks.append(cur)
    return [{"id": f"B{k}", "instructions": b} for k, b in enumerate(blocks)]


def control_flow_graph(code, blocks):
    """Edges between basic blocks, from jumps and fall-through."""
    labels = {}
    for bi, b in enumerate(blocks):
        for ins in b["instructions"]:
            if ins["op"] == "label":
                labels[ins["result"]] = bi
    edges = []
    for bi, b in enumerate(blocks):
        last = b["instructions"][-1]
        if last["op"] == "goto":
            tgt = labels.get(last["result"])
            if tgt is not None:
                edges.append({"from": f"B{bi}", "to": f"B{tgt}", "label": "goto"})
        elif last["op"] in ("ifFalse", "if"):
            tgt = labels.get(last["result"])
            if tgt is not None:
                edges.append({"from": f"B{bi}", "to": f"B{tgt}", "label": last["op"]})
            if bi + 1 < len(blocks):
                edges.append({"from": f"B{bi}", "to": f"B{bi+1}", "label": "fall-through"})
        elif bi + 1 < len(blocks):
            edges.append({"from": f"B{bi}", "to": f"B{bi+1}", "label": "fall-through"})
    return {"nodes": [b["id"] for b in blocks], "edges": edges}
