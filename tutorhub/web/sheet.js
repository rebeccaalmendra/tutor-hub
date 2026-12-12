/* A small spreadsheet for assignments: Excel-style formulas, fill down, copy/paste, CSV in and out.
   Supported: + - * / ^ & % comparisons, cell refs ($A$1), ranges (A1:B9), and
   SUM AVERAGE COUNT COUNTA MIN MAX MEDIAN STDEV ROUND ABS SQRT IF AND OR NOT COUNTIF SUMIF AVERAGEIF CORREL. */
(function () {
  const colName = i => { let s = ""; i++; while (i) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = (i - m - 1) / 26; } return s; };
  const colIndex = s => [...s.toUpperCase()].reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0) - 1;
  const key = (c, r) => colName(c) + (r + 1);
  const parseRef = s => { const m = /^\$?([A-Za-z]{1,3})\$?(\d+)$/.exec(s); return m ? {c: colIndex(m[1]), r: +m[2] - 1} : null; };

  class Err { constructor(code) { this.code = code; } toString() { return this.code; } }
  const isErr = v => v instanceof Err;

  // ---------- parser ----------
  const TOKEN = /\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)|("(?:[^"]|"")*")|([A-Za-z_][A-Za-z0-9_.]*)\s*\(|(TRUE|FALSE)(?![A-Za-z0-9(])|(\$?[A-Za-z]{1,3}\$?\d+(?::\$?[A-Za-z]{1,3}\$?\d+)?)|(<>|<=|>=|[-+*/^&=<>(),%]))/y;
  function tokenize(src) {
    const out = []; TOKEN.lastIndex = 0;
    while (TOKEN.lastIndex < src.length) {
      if (/^\s*$/.test(src.slice(TOKEN.lastIndex))) break;
      const at = TOKEN.lastIndex, m = TOKEN.exec(src);
      if (!m || m.index !== at) throw new Err("#NAME?");
      if (m[1]) out.push({t: "num", v: parseFloat(m[1])});
      else if (m[2]) out.push({t: "str", v: m[2].slice(1, -1).replace(/""/g, '"')});
      else if (m[3]) out.push({t: "fn", v: m[3].toUpperCase()});
      else if (m[4]) out.push({t: "bool", v: m[4].toUpperCase() === "TRUE"});
      else if (m[5]) out.push({t: "ref", v: m[5]});
      else out.push({t: "op", v: m[6]});
    }
    return out;
  }
  function parse(src) {
    const tk = tokenize(src); let i = 0;
    const peek = () => tk[i], isOp = (...ops) => tk[i] && tk[i].t === "op" && ops.includes(tk[i].v);
    const expect = v => { if (!isOp(v)) throw new Err("#NAME?"); i++; };
    const bin = (next, ops) => () => { let a = next(); while (isOp(...ops)) { const op = tk[i++].v; a = {t: "bin", op, a, b: next()}; } return a; };
    const primary = () => {
      const t = tk[i++]; if (!t) throw new Err("#NAME?");
      if (t.t === "num" || t.t === "str" || t.t === "bool") return t;
      if (t.t === "ref") {
        const [a, b] = t.v.split(":"); const p = parseRef(a);
        if (!b) return {t: "ref", ...p};
        const q = parseRef(b);
        return {t: "range", c1: Math.min(p.c, q.c), r1: Math.min(p.r, q.r), c2: Math.max(p.c, q.c), r2: Math.max(p.r, q.r)};
      }
      if (t.t === "fn") { const args = []; if (!isOp(")")) { do { args.push(expr()); } while (isOp(",") && ++i); } expect(")"); return {t: "fn", name: t.v, args}; }
      if (t.t === "op" && t.v === "(") { const e = expr(); expect(")"); return e; }
      throw new Err("#NAME?");
    };
    const postfix = () => { let a = primary(); while (isOp("%")) { i++; a = {t: "pct", a}; } return a; };
    const unary = () => { if (isOp("-")) { i++; return {t: "neg", a: unary()}; } if (isOp("+")) { i++; return unary(); } return postfix(); };
    const power = bin(unary, ["^"]), term = bin(power, ["*", "/"]), additive = bin(term, ["+", "-"]), concat = bin(additive, ["&"]);
    const expr = bin(concat, ["=", "<>", "<", ">", "<=", ">="]);
    const e = expr(); if (i < tk.length) throw new Err("#NAME?"); return e;
  }

  // ---------- evaluation ----------
  const num = v => { if (isErr(v)) return v; if (v === null || v === "") return 0; if (typeof v === "boolean") return v ? 1 : 0; if (typeof v === "number") return v; const n = Number(v); return isNaN(n) ? new Err("#VALUE!") : n; };
  const flat = args => args.flatMap(a => Array.isArray(a) ? a.flat() : [a]);
  const nums = args => { const out = []; for (const a of args) { if (Array.isArray(a)) a.flat().forEach(v => { if (typeof v === "number") out.push(v); else if (isErr(v)) out.push(v); }); else { const n = num(a); out.push(n); } } return out; };
  const firstErr = arr => arr.find(isErr);
  function matches(v, crit) {
    let op = "=", target = crit;
    if (typeof crit === "string") { const m = /^(<>|<=|>=|=|<|>)?(.*)$/.exec(crit); op = m[1] || "="; target = m[2]; }
    const tn = Number(target), vn = typeof v === "number" ? v : Number(v);
    const numTarget = target !== "" && !isNaN(tn), numValue = v !== null && v !== "" && typeof v !== "boolean" && !isNaN(vn);
    if (numTarget && !numValue) return op === "<>";  // like Excel: text never matches a number criterion
    const numeric = numTarget && numValue;
    const a = numeric ? vn : String(v ?? "").toLowerCase(), b = numeric ? tn : String(target).toLowerCase();
    return {"=": a === b, "<>": a !== b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op];
  }
  const FN = {
    SUM: a => { const n = nums(a); return firstErr(n) || n.reduce((x, y) => x + y, 0); },
    AVERAGE: a => { const n = nums(a); return firstErr(n) || (n.length ? n.reduce((x, y) => x + y, 0) / n.length : new Err("#DIV/0!")); },
    COUNT: a => flat(a).filter(v => typeof v === "number").length,
    COUNTA: a => flat(a).filter(v => v !== null && v !== "").length,
    MIN: a => { const n = nums(a); return firstErr(n) || (n.length ? Math.min(...n) : 0); },
    MAX: a => { const n = nums(a); return firstErr(n) || (n.length ? Math.max(...n) : 0); },
    MEDIAN: a => { const n = nums(a); if (firstErr(n)) return firstErr(n); if (!n.length) return new Err("#NUM!"); n.sort((x, y) => x - y); const h = n.length >> 1; return n.length % 2 ? n[h] : (n[h - 1] + n[h]) / 2; },
    STDEV: a => { const n = nums(a); if (firstErr(n)) return firstErr(n); if (n.length < 2) return new Err("#DIV/0!"); const m = n.reduce((x, y) => x + y, 0) / n.length; return Math.sqrt(n.reduce((s, x) => s + (x - m) ** 2, 0) / (n.length - 1)); },
    ROUND: a => { const v = num(a[0]), d = num(a[1] ?? 0); if (isErr(v)) return v; const f = 10 ** d; return Math.round(v * f) / f; },
    ABS: a => { const v = num(a[0]); return isErr(v) ? v : Math.abs(v); },
    SQRT: a => { const v = num(a[0]); return isErr(v) ? v : v < 0 ? new Err("#NUM!") : Math.sqrt(v); },
    AND: a => flat(a).every(v => !!num(v)),
    OR: a => flat(a).some(v => !!num(v)),
    NOT: a => !num(a[0]),
    COUNTIF: a => flat([a[0]]).filter(v => matches(v, a[1])).length,
    SUMIF: a => { const r = flat([a[0]]), s = a[2] ? flat([a[2]]) : r; return r.reduce((t, v, k) => t + (matches(v, a[1]) && typeof s[k] === "number" ? s[k] : 0), 0); },
    AVERAGEIF: a => { const r = flat([a[0]]), s = a[2] ? flat([a[2]]) : r; const pick = r.map((v, k) => matches(v, a[1]) ? s[k] : null).filter(v => typeof v === "number"); return pick.length ? pick.reduce((x, y) => x + y, 0) / pick.length : new Err("#DIV/0!"); },
    CORREL: a => { const x = flat([a[0]]), y = flat([a[1]]); const p = x.map((v, k) => [v, y[k]]).filter(([u, w]) => typeof u === "number" && typeof w === "number"); if (p.length < 2) return new Err("#DIV/0!"); const mx = p.reduce((s, q) => s + q[0], 0) / p.length, my = p.reduce((s, q) => s + q[1], 0) / p.length; let sxy = 0, sxx = 0, syy = 0; p.forEach(([u, w]) => { sxy += (u - mx) * (w - my); sxx += (u - mx) ** 2; syy += (w - my) ** 2; }); return sxx && syy ? sxy / Math.sqrt(sxx * syy) : new Err("#DIV/0!"); },
  };

  class Sheet {
    constructor(el, opts = {}) {
      this.el = el; this.cells = {...(opts.cells || {})}; this.onChange = opts.onChange || (() => {});
      this.rows = opts.rows || 40; this.cols = opts.cols || 12;
      this.sel = {c: 0, r: 0}; this.anchor = {c: 0, r: 0}; this.clip = null; this.cache = {};
      this.fit(); this.build(); this.render();
    }
    fit() { for (const k of Object.keys(this.cells)) { const p = parseRef(k); if (p) { this.rows = Math.max(this.rows, p.r + 10); this.cols = Math.max(this.cols, p.c + 4); } } }
    static fromCSV(csv) {
      const cells = {};
      csv.trim().split(/\r?\n/).forEach((line, r) => splitCSV(line).forEach((v, c) => { if (v !== "") cells[key(c, r)] = v; }));
      return cells;
    }
    raw(c, r) { return this.cells[key(c, r)] ?? ""; }
    value(c, r, stack = new Set()) {
      const k = key(c, r);
      if (k in this.cache) return this.cache[k];
      const raw = this.cells[k];
      let v;
      if (raw === undefined || raw === "") v = null;
      else if (raw[0] === "=") {
        if (stack.has(k)) return new Err("#CIRC!");
        stack.add(k);
        try { v = this.evalNode(parse(raw.slice(1)), stack); if (Array.isArray(v)) v = v[0]?.[0] ?? null; }
        catch (e) { v = isErr(e) ? e : new Err("#ERROR!"); }
        stack.delete(k);
      } else if (/^(TRUE|FALSE)$/i.test(raw)) v = raw.toUpperCase() === "TRUE";
      else if (raw.trim() !== "" && !isNaN(Number(raw.replace(/,/g, "")))) v = Number(raw.replace(/,/g, ""));
      else v = raw;
      return (this.cache[k] = v);
    }
    evalNode(n, stack) {
      switch (n.t) {
        case "num": case "str": case "bool": return n.v;
        case "ref": return this.value(n.c, n.r, stack);
        case "range": { const out = []; for (let r = n.r1; r <= n.r2; r++) { const row = []; for (let c = n.c1; c <= n.c2; c++) row.push(this.value(c, r, stack)); out.push(row); } return out; }
        case "neg": { const v = num(this.evalNode(n.a, stack)); return isErr(v) ? v : -v; }
        case "pct": { const v = num(this.evalNode(n.a, stack)); return isErr(v) ? v : v / 100; }
        case "fn": {
          if (n.name === "IF") { const c = this.evalNode(n.args[0], stack); if (isErr(c)) return c; return n.args[num(c) ? 1 : 2] ? this.evalNode(n.args[num(c) ? 1 : 2], stack) : false; }
          const f = FN[n.name]; if (!f) return new Err("#NAME?");
          const args = n.args.map(a => this.evalNode(a, stack));
          const e = args.find(isErr); if (e && !["COUNT", "COUNTA"].includes(n.name)) return e;
          return f(args);
        }
        case "bin": {
          let a = this.evalNode(n.a, stack), b = this.evalNode(n.b, stack);
          if (Array.isArray(a)) a = a[0]?.[0] ?? null; if (Array.isArray(b)) b = b[0]?.[0] ?? null;
          if (isErr(a)) return a; if (isErr(b)) return b;
          if (n.op === "&") return String(a ?? "") + String(b ?? "");
          if (["=", "<>", "<", ">", "<=", ">="].includes(n.op)) return matches(a ?? "", n.op + (b ?? ""));
          const x = num(a), y = num(b); if (isErr(x)) return x; if (isErr(y)) return y;
          if (n.op === "/" && y === 0) return new Err("#DIV/0!");
          return {"+": x + y, "-": x - y, "*": x * y, "/": x / y, "^": x ** y}[n.op];
        }
      }
      return new Err("#ERROR!");
    }
    set(c, r, raw) { const k = key(c, r); if (raw === "" || raw == null) delete this.cells[k]; else this.cells[k] = String(raw); }
    commit() { this.cache = {}; this.fit(); this.render(); this.onChange(this.cells); }
    used() { let mr = 0, mc = 0; for (const k of Object.keys(this.cells)) { const p = parseRef(k); if (p) { mr = Math.max(mr, p.r + 1); mc = Math.max(mc, p.c + 1); } } return {rows: mr, cols: mc}; }
    values() { const u = this.used(), out = []; for (let r = 0; r < u.rows; r++) { const row = []; for (let c = 0; c < u.cols; c++) row.push(show(this.value(c, r))); out.push(row); } return out; }
    toCSV() { return this.values().map(row => row.map(v => /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v).join(",")).join("\n"); }

    // ---------- UI ----------
    build() {
      this.el.classList.add("sh");
      this.el.innerHTML = `<div class="sh-bar"><span class="sh-ref"></span><span class="sh-fx">fx</span><input class="sh-in" spellcheck="false" placeholder="Type a value or a formula like =AVERAGE(B2:B31)"></div>
        <div class="sh-tools"><button type="button" data-a="fill" title="Copy the top cell of the selection down (Ctrl+D)">Fill down</button><button type="button" data-a="copy">Copy</button><button type="button" data-a="paste">Paste</button><button type="button" data-a="clear">Clear</button><span class="sh-hint">Shift-click to select a range · drag to select</span><button type="button" data-a="csv">Download for Excel</button></div>
        <div class="sh-grid" tabindex="0"><table></table></div>`;
      this.input = this.el.querySelector(".sh-in"); this.grid = this.el.querySelector(".sh-grid");
      this.grid.addEventListener("mousedown", e => this.mouse(e));
      this.grid.addEventListener("dblclick", e => { const td = e.target.closest("td[data-c]"); if (td) { this.input.focus(); this.input.select(); } });
      this.grid.addEventListener("keydown", e => this.key(e));
      this.grid.addEventListener("paste", e => this.pasteText(e));
      this.input.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); this.set(this.sel.c, this.sel.r, this.input.value); this.grid.focus(); this.move(e.key === "Tab" ? 1 : 0, e.key === "Tab" ? 0 : 1, false); this.commit(); }
        if (e.key === "Escape") { this.grid.focus(); this.input.value = this.raw(this.sel.c, this.sel.r); }
      });
      this.input.addEventListener("blur", () => { if (this.input.value !== this.raw(this.sel.c, this.sel.r)) { this.set(this.sel.c, this.sel.r, this.input.value); this.commit(); } });
      this.el.querySelector(".sh-tools").addEventListener("click", e => { const a = e.target.dataset.a; if (!a) return; ({fill: () => this.fill(), copy: () => this.copy(), paste: () => this.paste(), clear: () => this.clear(), csv: () => this.download()})[a](); this.grid.focus(); });
      document.addEventListener("mouseup", () => this.dragging = false);
    }
    range() { const a = this.anchor, s = this.sel; return {c1: Math.min(a.c, s.c), r1: Math.min(a.r, s.r), c2: Math.max(a.c, s.c), r2: Math.max(a.r, s.r)}; }
    render() {
      const g = this.range(); let h = "<thead><tr><th></th>";
      for (let c = 0; c < this.cols; c++) h += `<th class="${c >= g.c1 && c <= g.c2 ? "hl" : ""}">${colName(c)}</th>`;
      h += "</tr></thead><tbody>";
      for (let r = 0; r < this.rows; r++) {
        h += `<tr><th class="${r >= g.r1 && r <= g.r2 ? "hl" : ""}">${r + 1}</th>`;
        for (let c = 0; c < this.cols; c++) {
          const v = this.value(c, r), inR = c >= g.c1 && c <= g.c2 && r >= g.r1 && r <= g.r2, cur = c === this.sel.c && r === this.sel.r;
          const cls = [typeof v === "number" ? "n" : "", isErr(v) ? "err" : "", inR ? "in" : "", cur ? "cur" : "", r === 0 && this.raw(c, 0) && this.raw(c, 0)[0] !== "=" && typeof v === "string" ? "hd" : ""].join(" ");
          h += `<td data-c="${c}" data-r="${r}" class="${cls}">${esc(show(v))}</td>`;
        }
        h += "</tr>";
      }
      this.grid.querySelector("table").innerHTML = h + "</tbody>";
      this.el.querySelector(".sh-ref").textContent = g.c1 === g.c2 && g.r1 === g.r2 ? key(this.sel.c, this.sel.r) : `${key(g.c1, g.r1)}:${key(g.c2, g.r2)}`;
      if (document.activeElement !== this.input) this.input.value = this.raw(this.sel.c, this.sel.r);
    }
    mouse(e) {
      const td = e.target.closest("td[data-c]"); if (!td) return;
      const c = +td.dataset.c, r = +td.dataset.r;
      // While typing a formula, clicking a cell inserts its reference
      if (document.activeElement === this.input && this.input.value.startsWith("=") && /[=(,+\-*/^&<>:]$/.test(this.input.value)) {
        e.preventDefault(); this.input.value += key(c, r); return;
      }
      e.preventDefault(); this.grid.focus();
      this.sel = {c, r}; if (!e.shiftKey) this.anchor = {c, r};
      this.dragging = true; this.render();
      const over = ev => { if (!this.dragging) return this.grid.removeEventListener("mouseover", over); const t = ev.target.closest("td[data-c]"); if (t) { this.sel = {c: +t.dataset.c, r: +t.dataset.r}; this.render(); } };
      this.grid.addEventListener("mouseover", over);
    }
    move(dc, dr, extend) {
      this.sel = {c: Math.max(0, Math.min(this.cols - 1, this.sel.c + dc)), r: Math.max(0, Math.min(this.rows - 1, this.sel.r + dr))};
      if (!extend) this.anchor = {...this.sel};
      this.render();
      const td = this.grid.querySelector(".cur"); td && td.scrollIntoView({block: "nearest", inline: "nearest"});
    }
    key(e) {
      const mod = e.metaKey || e.ctrlKey;
      const arrows = {ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0]};
      if (arrows[e.key]) { e.preventDefault(); return this.move(...arrows[e.key], e.shiftKey); }
      if (e.key === "Enter") { e.preventDefault(); return this.move(0, e.shiftKey ? -1 : 1, false); }
      if (e.key === "Tab") { e.preventDefault(); return this.move(e.shiftKey ? -1 : 1, 0, false); }
      if (e.key === "Backspace" || e.key === "Delete") { e.preventDefault(); return this.clear(); }
      if (e.key === "F2") { e.preventDefault(); this.input.focus(); return; }
      if (mod && e.key.toLowerCase() === "c") { e.preventDefault(); return this.copy(); }
      if (mod && e.key.toLowerCase() === "d") { e.preventDefault(); return this.fill(); }
      if (mod && e.key.toLowerCase() === "v") return; // handled by the paste event
      if (!mod && e.key.length === 1) { e.preventDefault(); this.input.value = e.key; this.input.focus(); }
    }
    clear() { const g = this.range(); for (let r = g.r1; r <= g.r2; r++) for (let c = g.c1; c <= g.c2; c++) this.set(c, r, ""); this.commit(); }
    copy() {
      const g = this.range(), data = [];
      for (let r = g.r1; r <= g.r2; r++) { const row = []; for (let c = g.c1; c <= g.c2; c++) row.push(this.raw(c, r)); data.push(row); }
      const tsv = data.map((row, i) => row.map((_, j) => show(this.value(g.c1 + j, g.r1 + i))).join("\t")).join("\n");
      this.clip = {data, c: g.c1, r: g.r1, tsv};
      navigator.clipboard?.writeText(tsv).catch(() => {});
      this.flash("Copied");
    }
    paste() { if (this.clip) this.pasteGrid(this.clip); }
    pasteGrid(clip) {
      const g = this.range(), h = clip.data.length, w = clip.data[0].length;
      const single = h === 1 && w === 1, rows = single ? g.r2 - g.r1 + 1 : h, cols = single ? g.c2 - g.c1 + 1 : w;
      for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) {
        const src = single ? clip.data[0][0] : clip.data[i][j];
        const tc = g.c1 + j, tr = g.r1 + i;
        this.set(tc, tr, clip.c == null ? src : shift(src, tr - (clip.r + (single ? 0 : i)), tc - (clip.c + (single ? 0 : j))));
      }
      this.commit();
    }
    pasteText(e) {
      const text = e.clipboardData?.getData("text/plain"); if (text == null) return;
      e.preventDefault();
      if (this.clip && text.trim() === this.clip.tsv.trim()) return this.pasteGrid(this.clip);
      const data = text.replace(/\r/g, "").replace(/\n$/, "").split("\n").map(l => l.split("\t"));
      this.pasteGrid({data, c: null, r: null});
    }
    fill() {
      const g = this.range(); if (g.r2 === g.r1) return this.flash("Select from the formula cell down, then Fill down");
      for (let c = g.c1; c <= g.c2; c++) { const top = this.raw(c, g.r1); for (let r = g.r1 + 1; r <= g.r2; r++) this.set(c, r, shift(top, r - g.r1, 0)); }
      this.commit();
    }
    download() {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([this.toCSV()], {type: "text/csv"}));
      a.download = (this.el.dataset.name || "assignment") + ".csv"; a.click();
    }
    flash(t) { const h = this.el.querySelector(".sh-hint"), old = h.textContent; h.textContent = t; clearTimeout(this.ft); this.ft = setTimeout(() => h.textContent = old, 1600); }
  }

  // Shift relative references by (dr, dc), like Excel does when copying a formula.
  function shift(raw, dr, dc) {
    if (!raw || raw[0] !== "=" || (!dr && !dc)) return raw;
    return raw.replace(/("(?:[^"]|"")*")|(?<![A-Za-z0-9_])(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?![A-Za-z0-9_(])/g, (m, str, ca, col, ra, row) => {
      if (str) return str;
      const c = ca ? colIndex(col) : colIndex(col) + dc, r = ra ? +row : +row + dr;
      return c < 0 || r < 1 ? "#REF!" : ca + colName(c) + ra + r;
    });
  }
  function splitCSV(line) { const out = []; let cur = "", q = false; for (let i = 0; i < line.length; i++) { const ch = line[i]; if (q) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; } else if (ch === '"') q = true; else if (ch === ",") { out.push(cur); cur = ""; } else cur += ch; } out.push(cur); return out; }
  function show(v) { if (v === null || v === undefined) return ""; if (isErr(v)) return v.code; if (typeof v === "boolean") return v ? "TRUE" : "FALSE"; if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(Math.round(v * 10000) / 10000); return String(v); }
  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }

  Sheet.shift = shift;
  window.Sheet = Sheet;
})();
