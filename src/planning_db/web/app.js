// The page: findings, questions, tables and checks. Everything it shows comes from catalog.json.

import { decimals, draw, format } from "./charts.js";
import { MAX_ROWS, open, run, sameAnswer } from "./engine.js";
import { TEXT } from "./text.js";

const FREE_QUERY = `-- Subjects still in each study at the end of the last complete month
SELECT b.study_code, b.site_code, b.closing AS active_subjects
FROM mart.subject_balance AS b
JOIN settings AS cfg ON b.month = cfg.cutoff_month
WHERE b.closing > 0
ORDER BY active_subjects DESC;
`;
const KEYWORDS =
  /\b(select|from|where|group|by|order|having|join|left|right|full|cross|inner|lateral|on|using|and|or|not|in|is|null|as|with|case|when|then|else|end|over|partition|between|filter|distinct|union|all|exists|limit|desc|asc|interval|date|values|grouping|sets|unpivot|into|name|value|count|sum|avg|min|max|round|coalesce|nullif)\b/gi;

const $ = (selector) => document.querySelector(selector);
const main = $("#main");
const state = { lang: "en", catalog: null, verified: null };
const text = () => TEXT[state.lang];
const integer = (value) =>
  new Intl.NumberFormat(state.lang === "es" ? "es-CO" : "en-US").format(value);

/** Create an element: `el("p", {class: "why"}, "text", child)`. Text is never parsed as HTML. */
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (value === true) node.setAttribute(name, "");
    else if (value !== false && value !== null && value !== undefined) node.setAttribute(name, value);
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined));
  return node;
}

const button = (label, onclick, kind = "button") =>
  el("button", { type: "button", class: kind, onclick }, label);

/** A table inside a box that scrolls. `rows` are lists of cells; `kinds` are the column classes. */
function table(headers, rows, kinds = []) {
  const cells = (tag, values) =>
    values.map((value, i) => el(tag, { class: kinds[i], scope: tag === "th" ? "col" : null }, value));
  return el(
    "div",
    { class: "scroll", tabindex: "0", role: "region", "aria-label": text().rows(integer(rows.length)) },
    el(
      "table",
      {},
      el("thead", {}, el("tr", {}, cells("th", headers))),
      el("tbody", {}, rows.map((row) => el("tr", {}, cells("td", row)))),
    ),
  );
}

// ---------------------------------------------------------------- engine

function report(stage, share) {
  const t = text();
  $("#engine").textContent = stage === "ready" ? t.ready : t[stage](Math.round(share * 100));
}

async function execute(sql) {
  const connection = await open(state.catalog, report);
  const started = performance.now();
  const answer = await run(connection, sql);
  return { ...answer, time: Math.round(performance.now() - started) };
}

// ---------------------------------------------------------------- one query: chart, editor, table

function answerTable({ columns, rows }) {
  const kinds = columns.map((_, i) => (rows.some((row) => typeof row[i] === "number") ? "num" : null));
  const digits = columns.map((name, i) => decimals(rows.map((row) => row[i]), name));
  const cells = rows.map((row) =>
    row.map((value, i) => format(value, columns[i], state.lang, digits[i])),
  );
  return table(columns, cells, kinds);
}

/** SQL as HTML with keywords, text, numbers and comments marked. The input is escaped first. */
function highlight(sql) {
  const escape = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const code = (s) =>
    escape(s).replace(/\b\d+(\.\d+)?\b/g, "<u>$&</u>").replace(KEYWORDS, "<b>$&</b>");
  const tokens = /(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:[^']|'')*')/g;
  let html = "";
  let last = 0;
  for (const match of sql.matchAll(tokens)) {
    html += code(sql.slice(last, match.index));
    html += match[1] ? `<i>${escape(match[1])}</i>` : `<s>${escape(match[2])}</s>`;
    last = match.index + match[0].length;
  }
  return `${html}${code(sql.slice(last))}\n`;
}

/** SQL editor: a transparent textarea over a highlighted copy of its text. */
function editor(onRun) {
  const shadow = el("pre", { "aria-hidden": "true" });
  const input = el("textarea", {
    spellcheck: "false",
    autocapitalize: "off",
    autocomplete: "off",
    "aria-label": text().editor,
  });
  const write = (sql) => {
    input.value = sql;
    shadow.innerHTML = highlight(sql);
  };
  input.addEventListener("input", () => write(input.value));
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      onRun();
    }
  });
  return { node: el("div", { class: "editor" }, shadow, input), read: () => input.value, write };
}

function downloadCsv({ columns, rows }, name) {
  const quote = (value) =>
    /[",\n]/.test(String(value)) ? `"${String(value).replaceAll('"', '""')}"` : (value ?? "");
  const csv = [columns, ...rows].map((row) => row.map(quote).join(",")).join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  el("a", { href: url, download: `${name}.csv` }).click();
  URL.revokeObjectURL(url);
}

/** Chart, editor and table of one query. `mount` runs once the node is in the page. */
function workbench({ sql, chart, answer: stored, name }) {
  const t = text();
  const plot = el("div");
  const figure = el("div", { class: "chart", hidden: true }, plot);
  const status = el("p", { class: "status", role: "status" });
  const output = el("div");
  let current = null;

  const say = (message, bad = false) => {
    status.textContent = message;
    status.classList.toggle("bad", bad);
  };
  const show = (answer, message) => {
    current = answer;
    figure.hidden = false; // the chart library has to measure it
    figure.hidden = !draw(plot, chart, answer, state.lang);
    output.replaceChildren(answerTable(answer));
    say(message);
  };
  const submit = async () => {
    runButton.disabled = true;
    say("…");
    try {
      const answer = await execute(area.read());
      const total = integer(answer.total);
      const rows = answer.total > MAX_ROWS ? t.first(integer(MAX_ROWS), total) : t.rows(total);
      show(answer, t.took(rows, integer(answer.time)));
    } catch (error) {
      say(String(error.message ?? error).slice(0, 600), true);
    } finally {
      runButton.disabled = false;
    }
  };
  const area = editor(submit);
  const runButton = button(t.run, submit, "button main");
  const reset = () => {
    area.write(sql);
    if (stored) show(stored, t.stored);
  };
  const download = () => current && downloadCsv(current, name);
  const tools = el("div", { class: "tools" }, runButton, button(t.reset, reset), button(t.download, download));
  return {
    node: el("div", {}, figure, area.node, tools, status, output),
    mount: () => {
      reset();
      if (!stored) submit();
    },
  };
}

// ---------------------------------------------------------------- views

/** Side menu on wide screens, a select box on phones. */
function sideMenu(groups, current, href) {
  const option = ({ id, label }) => el("option", { value: href(id), selected: id === current }, label);
  const link = ({ id, label, note }) =>
    el(
      "li",
      {},
      el(
        "a",
        { href: href(id), "aria-current": id === current ? "page" : null },
        el("span", {}, label),
        note ? el("small", {}, note) : null,
      ),
    );
  const go = (event) => {
    location.hash = event.target.value;
  };
  return el(
    "nav",
    { class: "side", "aria-label": text().menu },
    el(
      "select",
      { "aria-label": text().menu, onchange: go },
      groups.map(({ name, items }) => el("optgroup", { label: name }, items.map(option))),
    ),
    el(
      "div",
      { class: "side-list" },
      groups.map(({ name, items }) => [el("h2", {}, name), el("ul", {}, items.map(link))]),
    ),
  );
}

function findingsView() {
  const card = ({ question, headline, text: sentence }) =>
    el(
      "li",
      {},
      el(
        "a",
        { class: "card", href: `#questions/${question}` },
        el("strong", {}, headline[state.lang]),
        el("span", {}, sentence[state.lang]),
        el("em", {}, `${text().evidence} ${question}`),
      ),
    );
  main.replaceChildren(el("ul", { class: "cards" }, state.catalog.findings.map(card)));
}

function questionsView(id) {
  const t = text();
  const { questions, areas } = state.catalog;
  const free = id === "sql";
  const question = questions.find(({ number }) => String(number) === id) ?? questions[0];
  const groups = Object.entries(areas).map(([area, spanish]) => ({
    name: state.lang === "es" ? spanish : area,
    items: questions
      .filter((q) => q.area === area)
      .map((q) => ({ id: String(q.number), label: `${q.number}. ${q.title[state.lang]}` })),
  }));
  groups.push({ name: "SQL", items: [{ id: "sql", label: t.free }] });

  const bench = workbench(
    free
      ? { sql: sessionStorage.getItem("sql") ?? FREE_QUERY, chart: {}, answer: null, name: "query" }
      : { ...question, name: `question_${question.number}` },
  );
  const current = free ? "sql" : String(question.number);
  main.replaceChildren(
    el(
      "div",
      { class: "split" },
      sideMenu(groups, current, (key) => `#questions/${key}`),
      el(
        "article",
        {},
        el("h2", { class: "question" }, free ? t.free : question.title[state.lang]),
        el("p", { class: "why" }, free ? t.freeWhy : question.why[state.lang]),
        bench.node,
        free ? null : el("p", { class: "shows" }, `${t.shows}: ${question.shows}`),
      ),
    ),
  );
  bench.mount();
}

function openInEditor(sql) {
  sessionStorage.setItem("sql", sql);
  location.hash = "#questions/sql";
}

function tablesView(id) {
  const t = text();
  const { relations } = state.catalog;
  const relation = relations.find(({ name }) => name === id) ?? relations[0];
  const groups = Object.entries(t.domains).map(([domain, name]) => ({
    name,
    items: relations
      .filter((r) => r.domain === domain)
      .map((r) => ({ id: r.name, label: r.name, note: integer(r.rows) })),
  }));
  const keys = ({ is_key: isKey, references }) => [
    isKey ? t.primary : "",
    isKey && references ? ", " : "",
    references ? el("a", { href: `#tables/${references}` }, `→ ${references}`) : "",
  ];
  const rows = relation.columns.map((column) => [
    el("code", {}, column.name),
    column.data_type.toLowerCase(),
    keys(column),
    column.description,
  ]);
  const preview = () => openInEditor(`SELECT *\nFROM ${relation.name}\nLIMIT 50;\n`);
  main.replaceChildren(
    el(
      "div",
      { class: "split" },
      sideMenu(groups, relation.name, (name) => `#tables/${name}`),
      el(
        "article",
        {},
        el("h2", { class: "question" }, el("code", {}, relation.name)),
        el("p", { class: "why" }, `${relation.description}. ${t.rows(integer(relation.rows))}.`),
        table([t.column, t.type, t.key, t.meaning], rows, [null, "soft", null, "wrap"]),
        el("div", { class: "tools" }, button(t.preview, preview, "button main")),
      ),
    ),
  );
}

/** Run every question and check in the browser and compare them with the stored results. */
async function verifyAll(say) {
  const t = text();
  const { questions, checks } = state.catalog;
  const total = questions.length + checks.length;
  let done = 0;
  const count = async (items, matches) => {
    let good = 0;
    for (const item of items) {
      done += 1;
      say(t.verifying(done, total));
      if (matches(item, await execute(item.sql))) good += 1;
      else console.warn("Different result", item);
    }
    return good;
  };
  const same = await count(questions, (question, fresh) => sameAnswer(question.answer, fresh));
  const passed = await count(checks, (check, fresh) => fresh.total === check.failures);
  return [same, questions.length, passed, checks.length];
}

function checksView() {
  const t = text();
  const marks = { ok: "✓", warning: "!", error: "✕" };
  const status = el("p", { class: "status", role: "status" });
  const say = (message) => {
    status.textContent = message;
  };
  if (state.verified) say(t.verified(...state.verified));
  const rows = state.catalog.checks.map(({ number, title, severity, failures, sql }) => {
    const result = failures === 0 ? "ok" : severity;
    const badge = el("span", { class: `badge ${result}` }, `${marks[result]} ${t.state[result]}`);
    const open = button(t.open, () => openInEditor(sql), "link");
    return [String(number), title[state.lang], [badge, failures ? ` (${t.rows(integer(failures))})` : ""], open];
  });
  const verify = button(
    t.verify,
    async () => {
      verify.disabled = true;
      try {
        state.verified = await verifyAll(say);
        say(t.verified(...state.verified));
      } catch (error) {
        say(t.failed(String(error.message ?? error).slice(0, 200)));
      } finally {
        verify.disabled = false;
      }
    },
    "button main",
  );
  main.replaceChildren(
    el(
      "article",
      {},
      el("p", { class: "why" }, t.checksLead),
      el("div", { class: "tools" }, verify, status),
      table(["#", t.check, t.result, "SQL"], rows, ["num soft", "wrap", null, null]),
    ),
  );
}

const VIEWS = { findings: findingsView, questions: questionsView, tables: tablesView, checks: checksView };

// ---------------------------------------------------------------- page

function route() {
  const [view, ...rest] = location.hash.slice(1).split("/");
  const name = view in VIEWS ? view : "findings";
  for (const link of document.querySelectorAll("#tabs a")) {
    if (link.dataset.view === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  VIEWS[name](decodeURIComponent(rest.join("/")));
}

function translate() {
  const t = text();
  document.documentElement.lang = state.lang;
  document.title = t.title;
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t[node.dataset.i18n];
  for (const node of document.querySelectorAll("[data-lang]")) {
    node.setAttribute("aria-pressed", String(node.dataset.lang === state.lang));
  }
  $("#stats").textContent = t.stats(state.catalog, integer);
  $("#tabs").setAttribute("aria-label", t.sections);
  $("#tabs").replaceChildren(
    ...Object.entries(t.tabs).map(([name, label]) => el("a", { href: `#${name}`, "data-view": name }, label)),
  );
  route();
}

function initialLanguage() {
  const asked = new URLSearchParams(location.search).get("lang") ?? localStorage.getItem("lang");
  if (asked in TEXT) return asked;
  return navigator.language.startsWith("es") ? "es" : "en";
}

async function start() {
  const response = await fetch("catalog.json");
  if (!response.ok) throw new Error(`catalog.json: HTTP ${response.status}`);
  state.catalog = await response.json();
  state.lang = initialLanguage();
  for (const node of document.querySelectorAll("[data-lang]")) {
    node.addEventListener("click", () => {
      state.lang = node.dataset.lang;
      localStorage.setItem("lang", state.lang);
      translate();
    });
  }
  addEventListener("hashchange", () => {
    route();
    scrollTo(0, 0);
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", route);
  translate();
}

start().catch((error) => {
  main.replaceChildren(el("p", { class: "status bad" }, String(error.message ?? error)));
});
