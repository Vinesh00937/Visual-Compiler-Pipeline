/* Visual Compiler Pipeline - frontend.
   Calls the FastAPI backend (/api/compile etc.). No hardcoded
   compilation results: every panel renders the API response. */
const $ = (s) => document.querySelector(s);
const state = { result: null, tab: "tokens", stepIndex: -1, edu: true };

const SAMPLES = {
  "01 - Arithmetic": `// 01 - Arithmetic, TAC and constant folding
int a = 2 + 3 * 4;
int b = a * 2;
float c = b / 4.0;
print(a, b, c);`,
  "02 - If-else + while": `int x = 10;
int sum = 0;
int i = 1;
while (i <= x) {
    sum = sum + i;
    i = i + 1;
}
if (sum > 50) {
    print("Large sum:", sum);
} else {
    print("Small sum:", sum);
}`,
  "03 - For + function": `func int square(int n) {
    return n * n;
}
int total = 0;
for (int i = 1; i <= 5; i = i + 1) {
    total = total + square(i);
}
print("Total:", total);`,
  "04 - Optimization demo": `int a = 2 + 3;
int b = a * 4;
int c = a * 4;
int d = b + 0;
int unused = 99;
print(b, c, d);`,
  "05 - Errors on purpose": `int x = 5;
y = x + 1;
string s = 42;
int x = 9;
print(x, s);`,
};

const EXPLAIN = {
  lexical: "Lexical analysis: the source text is scanned character by character and grouped into tokens - keywords, names, numbers, operators. Invalid characters are reported here.",
  syntax: "Syntax analysis: tokens are checked against the grammar and arranged into an Abstract Syntax Tree (AST). A syntax error stops later phases.",
  semantic: "Semantic analysis: the AST is checked for meaning - every variable must be declared, types must match, and conditions must be boolean.",
  symbol_table: "Symbol table: every declared name, its type, scope, line and initial value, kept while compilation runs.",
  intermediate: "Intermediate code: the AST is lowered to Three-Address Code (TAC), plus quadruples, triples and indirect triples - the same code in four representations.",
  optimization: "Optimization: real passes rewrite the TAC - constant folding, propagation, copy propagation, common-subexpression elimination, dead and unreachable code removal. Each rule is listed with its reason.",
  target: "Target code: optimized TAC is translated to a simple educational assembly language with a round-robin register allocator (R0R3).",
};

const PHASE_LABELS = { lexical: "1 * Lexical Analysis", syntax: "2 * Syntax Analysis", semantic: "3 * Semantic Analysis", symbol_table: "4 * Symbol Table", intermediate: "5 * Intermediate Code", optimization: "6 * Optimization", target: "7 * Target Code" };

function esc(s) { return String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

async function api(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`API ${r.status}: ${await r.text()}`);
  return r.json();
}

function loadSamples() {
  const box = $("#samples");
  box.innerHTML = "";
  Object.entries(SAMPLES).forEach(([name, code]) => {
    const b = document.createElement("button");
    b.className = "sample"; b.textContent = name;
    b.onclick = () => { $("#source").value = code; liveTokens(); };
    box.appendChild(b);
  });
}

async function compileAll() {
  const src = $("#source").value;
  if (!src.trim()) { alert("Write some VisiLang code first, or pick a sample."); return; }
  $("#compileBtn").disabled = true; $("#status").textContent = "Compiling";
  try {
    state.result = await api("/api/compile", { source: src, save_history: true });
    state.stepIndex = -1;
    renderAll();
    loadHistory();
    $("#status").textContent = state.result.success ? "Compilation succeeded." : `Compilation failed at ${state.result.failed_phase}. See Errors.`;
  } catch (e) { $("#status").textContent = "Backend not reachable: " + e.message + " - start it with: uvicorn app.main:app --reload (see README)."; }
  $("#compileBtn").disabled = false;
}

let liveTimer = null;
function liveTokens() {
  clearTimeout(liveTimer);
  liveTimer = setTimeout(async () => {
    try {
      const d = await api("/api/tokenize", { source: $("#source").value });
      $("#liveTokens").innerHTML = d.tokens.filter(t => t.type !== "EOF").slice(0, 60)
        .map(t => `<span class="tok-${t.category}">${esc(t.lexeme)}</span>`).join(" ") || '<span class="muted">No tokens yet.</span>';
    } catch { /* backend down - live view waits */ }
  }, 400);
}

function renderAll() {
  const r = state.result; if (!r) return;
  renderPhases(r); renderMetrics(r); renderTab(); renderErrors(r);
  // Dashboard overview cards + pipeline progress strip
  const m = r.metrics || {};
  const statusEl = $("#dash-status");
  const phaseEl = $("#dash-phase");
  const card = $("#statusCard");
  statusEl.textContent = r.success ? "Success" : "Failed";
  phaseEl.textContent = r.success ? "All phases completed" : `Stopped at ${r.failed_phase || "unknown"} phase`;
  card.classList.toggle("good", !!r.success);
  card.classList.toggle("bad", !r.success);
  $("#dash-tokens").textContent = m.tokens ?? "-";
  $("#dash-tac").textContent = m.tac_instructions ?? "-";
  $("#dash-opt").textContent = m.optimized_instructions ?? "-";
  $("#dash-errors").textContent = m.errors ?? "-";
  $("#dash-time").textContent = (m.compile_time_ms ?? "-") + " ms";
  document.querySelectorAll(".pipe-chip").forEach(chip => {
    const s = (r.steps || []).find(x => x.phase === chip.dataset.phase);
    chip.classList.toggle("done", !!s && s.status === "ok");
    chip.classList.toggle("failed", !!s && s.status !== "ok");
  });
}

function resetDashboard() {
  $("#dash-status").textContent = "Ready";
  $("#dash-phase").textContent = "No compilation yet";
  $("#statusCard").classList.remove("good", "bad");
  ["dash-tokens", "dash-tac", "dash-opt", "dash-errors", "dash-time"].forEach(id => {
    document.getElementById(id).textContent = "-";
  });
  document.querySelectorAll(".pipe-chip").forEach(c => c.classList.remove("done", "failed", "current"));
}

function renderPhases(r) {
  const ul = $("#phases"); ul.innerHTML = "";
  (r.steps || []).forEach((s, i) => {
    const li = document.createElement("li");
    li.className = s.status === "ok" ? "ok" : "error";
    if (i === state.stepIndex) li.classList.add("current");
    li.innerHTML = `<b>${esc(PHASE_LABELS[s.phase] || s.phase)}</b><small>${esc(s.detail || "")} - ${s.status}</small>`;
    li.onclick = () => { state.stepIndex = i; state.tab = s.phase === "symbol_table" ? "symbols" : (s.phase === "lexical" ? "tokens" : s.phase === "syntax" ? "ast" : s.phase === "intermediate" ? "tac" : s.phase); renderAll(); };
    ul.appendChild(li);
  });
  if (!r.steps.length) ul.innerHTML = '<li class="muted">Not compiled yet.</li>';
}

function renderMetrics(r) {
  const m = r.metrics || {};
  $("#metrics").innerHTML = [
    [m.tokens, "tokens"], [m.errors, "errors"], [m.warnings, "warnings"],
    [m.tac_instructions, "TAC instructions"], [m.optimized_instructions, "optimized TAC"],
    [m.symbols, "symbols"], [m.compile_time_ms + " ms", "compile time"],
  ].map(([v, l]) => `<div class="metric"><b>${esc(v)}</b><span>${l}</span></div>`).join("");
}

function renderErrors(r) {
  const box = $("#errors");
  const all = [...(r.errors || []), ...(r.warnings || [])];
  box.innerHTML = all.length ? all.map(e => `<p><span class="badge ${e.severity === "warning" ? "warn" : "err"}">${e.severity} ${esc(e.code)}</span> <b>${esc(e.category)}</b> - line ${e.line}, col ${e.column}: ${esc(e.message)}${e.suggestion ? `<br><span class="muted">Suggestion: ${esc(e.suggestion)}</span>` : ""}</p>`).join("")
    : '<p><span class="badge ok">OK</span> No errors or warnings.</p>';
}

function astHtml(node) {
  if (!node) return '<p class="muted">No AST - compilation stopped before parsing finished.</p>';
  const label = node.value != null && node.value !== "" ? `${node.kind}: ${node.value}` : node.kind;
  const extra = node.extra && Object.keys(node.extra).length ? ` <span class="muted">${esc(JSON.stringify(node.extra))}</span>` : "";
  const kids = (node.children || []).filter(c => c && c.kind);
  if (!kids.length) return `<li>${esc(label)}${extra} <span class="muted">(line ${node.line})</span></li>`;
  return `<li><details open><summary>${esc(label)}${extra}</summary><ul>${kids.map(astHtml).join("")}</ul></details></li>`;
}

function renderTab() {
  const r = state.result;
  document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab === state.tab));
  const panel = $("#panel");
  if (!r) { panel.innerHTML = '<p class="muted">Compile a program to see its phases here. Pick a sample on the left, then press Compile.</p>'; return; }
  const edu = state.edu && EXPLAIN[state.tab] ? `<div class="explain"><b>What is this?</b> ${EXPLAIN[state.tab]}</div>` : "";
  const t = state.tab;
  if (t === "tokens") {
    panel.innerHTML = edu + `<h2>Token table - ${r.tokens.length - 1} tokens</h2><table><tr><th>#</th><th>Lexeme</th><th>Type</th><th>Category</th><th>Line</th><th>Col</th></tr>${r.tokens.map(x => `<tr><td>${x.number}</td><td class="tok-${x.category}"><b>${esc(x.lexeme)}</b></td><td>${x.type}</td><td>${x.category}</td><td>${x.line}</td><td>${x.column}</td></tr>`).join("")}</table>`;
  } else if (t === "ast") {
    panel.innerHTML = edu + `<h2>Abstract Syntax Tree</h2><p class="muted">Click a node to expand / collapse it. Parser trace is below the tree.</p><div class="tree"><ul>${astHtml(r.ast)}</ul></div><h3>Parser trace</h3><pre>${esc((r.parser_trace || []).join("\n"))}</pre>`;
  } else if (t === "symbols") {
    panel.innerHTML = edu + `<h2>Symbol table</h2><table><tr><th>ID</th><th>Name</th><th>Type</th><th>Scope</th><th>Line</th><th>Initial</th><th>Kind</th></tr>${r.symbol_table.map(s => `<tr><td>${s.id}</td><td><b>${esc(s.name)}</b></td><td>${s.type}</td><td>${esc(s.scope)}</td><td>${s.line}</td><td>${esc(s.initial)}</td><td>${s.kind}</td></tr>`).join("") || '<tr><td colspan="7" class="muted">No symbols.</td></tr>'}</table><h3>Changes during compilation</h3><pre>${esc((r.symbol_changes || []).join("\n") || "-")}</pre>`;
  } else if (t === "tac") {
    const rows = (arr) => arr.map((x, i) => `<tr><td>${i}</td><td><code>${esc(x.text)}</code></td><td>${x.op}</td><td>${esc(x.arg1)}</td><td>${esc(x.arg2)}</td><td>${esc(x.result)}</td></tr>`).join("");
    panel.innerHTML = edu + `<h2>Three-Address Code</h2><table><tr><th>#</th><th>Instruction</th><th>Op</th><th>Arg1</th><th>Arg2</th><th>Result</th></tr>${rows(r.tac)}</table>
    <h2>Quadruples</h2><table><tr><th>#</th><th>Op</th><th>Arg1</th><th>Arg2</th><th>Result</th></tr>${r.quadruples.map(q => `<tr><td>${q.index}</td><td>${q.op}</td><td>${esc(q.arg1)}</td><td>${esc(q.arg2)}</td><td>${esc(q.result)}</td></tr>`).join("")}</table>
    <h2>Triples</h2><table><tr><th>#</th><th>Op</th><th>Arg1</th><th>Arg2</th></tr>${r.triples.map(q => `<tr><td>${q.index}</td><td>${q.op}</td><td>${esc(q.arg1)}</td><td>${esc(q.arg2)}</td></tr>`).join("")}</table>
    <h2>Indirect triples</h2><pre>${esc(JSON.stringify(r.indirect_triples, null, 2))}</pre>`;
  } else if (t === "optimization") {
    panel.innerHTML = edu + `<h2>Optimization - ${r.optimization_stats.rules_applied} rule(s), ${r.optimization_stats.original_instructions}  ${r.optimization_stats.optimized_instructions} instructions</h2>
    <table><tr><th>Rule</th><th>Before</th><th>After</th><th>Why</th></tr>${r.optimizations.map(o => `<tr><td><b>${esc(o.rule)}</b></td><td><code>${esc(o.before)}</code></td><td><code>${esc(o.after)}</code></td><td>${esc(o.why)}</td></tr>`).join("") || '<tr><td colspan="4" class="muted">No optimization applied - the code was already minimal.</td></tr>'}</table>
    <h3>Before / after</h3><div style="display:grid;grid-template-columns:1fr 1fr;gap:12px"><div><h4>Before</h4><pre>${esc(r.tac.map(x => x.text).join("\n"))}</pre></div><div><h4>After</h4><pre>${esc(r.optimized_tac.map(x => x.text).join("\n"))}</pre></div></div>
    <h3>Basic blocks</h3>${r.basic_blocks.map(b => `<div class="cfg-box"><b>${b.id}</b><br>${b.instructions.map(i => esc(i.text)).join("<br>")}</div>`).join("") || '<p class="muted">No blocks.</p>'}`;
  } else if (t === "cfg") {
    const edges = (r.cfg.edges || []).map(e => `${e.from}  ${e.to} (${e.label})`).join("\n");
    panel.innerHTML = edu + `<h2>Control Flow Graph</h2><p class="muted">Nodes are basic blocks; edges are jumps and fall-through.</p>${r.basic_blocks.map((b, i) => `<div class="cfg-box"><b>${b.id}</b><br>${b.instructions.map(x => esc(x.text)).join("<br>")}</div>${i < r.basic_blocks.length - 1 ? '<div class="cfg-arrow"></div>' : ""}`).join("")}<h3>Edges</h3><pre>${esc(edges || "-")}</pre>`;
  } else if (t === "target") {
    panel.innerHTML = edu + `<h2>Target code - educational assembly (R0R3)</h2><pre>${esc((r.target_code || []).join("\n"))}</pre>`;
  } else if (t === "grammar") {
    const g = r.grammar;
    panel.innerHTML = `<h2>Grammar</h2><pre>${esc(g.rules.join("\n"))}</pre><h3>FIRST sets</h3><pre>${esc(Object.entries(g.first).map(([k, v]) => `FIRST(${k}) = { ${v.join(", ")} }`).join("\n"))}</pre><h3>FOLLOW sets</h3><pre>${esc(Object.entries(g.follow).map(([k, v]) => `FOLLOW(${k}) = { ${v.join(", ")} }`).join("\n"))}</pre><h3>LL(1) parsing table</h3><table><tr><th>Non-terminal</th><th>Terminal</th><th>Production</th></tr>${g.ll1_table.map(x => `<tr><td>${x.non_terminal}</td><td>${esc(x.terminal)}</td><td>${esc(x.production)}</td></tr>`).join("")}</table><p class="muted">No conflicts - the expression grammar is LL(1).</p>`;
  }
}

async function loadHistory() {
  try {
    const rows = await api("/api/history?limit=10");
    $("#history").innerHTML = rows.length ? rows.map(h => `<div class="hist-item" data-id="${h.id}"><b>#${h.id}</b> ${h.success ? "" : ""} ${h.tokens} tokens * ${h.errors} errors * ${h.tac_instructions} TAC<br><span class="muted">${esc(h.created_at.slice(0, 19).replace("T", " "))} - ${esc(h.source.slice(0, 60).replace(/\n/g, " "))}</span></div>`).join("") : '<p class="muted">No compilations yet.</p>';
    document.querySelectorAll(".hist-item").forEach(el => el.onclick = async () => {
      state.result = await api(`/api/history/${el.dataset.id}`);
      $("#source").value = state.result.source; renderAll();
    });
  } catch { $("#history").innerHTML = '<p class="muted">History needs the backend running.</p>'; }
}

function download(name, text, type = "application/json") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click();
}

function step(dir) {
  const r = state.result; if (!r || !r.steps.length) return;
  state.stepIndex = Math.max(-1, Math.min(r.steps.length - 1, state.stepIndex + dir));
  const s = r.steps[state.stepIndex];
  if (s) { state.tab = s.phase === "symbol_table" ? "symbols" : (s.phase === "lexical" ? "tokens" : s.phase === "syntax" ? "ast" : s.phase === "intermediate" ? "tac" : s.phase); }
  renderAll();
}

document.addEventListener("DOMContentLoaded", () => {
  loadSamples(); loadHistory(); liveTokens();
  $("#source").value = SAMPLES["01 - Arithmetic"];
  $("#source").addEventListener("input", liveTokens);
  $("#compileBtn").onclick = compileAll;
  $("#stepBtn").onclick = () => step(1);
  $("#prevBtn").onclick = () => step(-1);
  $("#resetBtn").onclick = () => { state.result = null; state.stepIndex = -1; $("#panel").innerHTML = ""; $("#phases").innerHTML = ""; $("#metrics").innerHTML = ""; $("#errors").innerHTML = ""; $("#status").textContent = "Reset."; resetDashboard(); };
  $("#clearBtn").onclick = () => { $("#source").value = ""; liveTokens(); };
  $("#themeBtn").onclick = () => { const d = document.documentElement; d.dataset.theme = d.dataset.theme === "light" ? "" : "light"; $("#themeBtn").textContent = d.dataset.theme === "light" ? " Dark" : " Light"; };
  $("#eduBtn").onclick = (e) => { state.edu = !state.edu; e.target.textContent = state.edu ? " Educational mode: on" : " Educational mode: off"; renderTab(); };
  $("#exportBtn").onclick = () => { if (!state.result) return alert("Compile first."); download("compilation.json", JSON.stringify(state.result, null, 2)); };
  $("#reportBtn").onclick = () => { if (!state.result) return alert("Compile first."); const r = state.result; download("compilation-report.txt", `VISUAL COMPILER PIPELINE - REPORT\nSuccess: ${r.success}\nTokens: ${r.metrics.tokens}  Errors: ${r.metrics.errors}  TAC: ${r.metrics.tac_instructions} -> ${r.metrics.optimized_instructions}\n\nSOURCE\n${r.source}\n\nTAC\n${r.tac.map(x => x.text).join("\n")}\n\nOPTIMIZED TAC\n${r.optimized_tac.map(x => x.text).join("\n")}\n\nTARGET CODE\n${(r.target_code || []).join("\n")}\n`, "text/plain"); };
  document.querySelectorAll(".tab").forEach(b => b.onclick = () => { state.tab = b.dataset.tab; renderTab(); });
});
