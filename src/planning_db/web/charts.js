// Draw an answer from its one-line specification, e.g. "stacked x=year y=activities color=site_code".

// Validated categorical order: a color follows its entity and the order never changes.
const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const ORDINAL = ["#84b9f3", "#338ced", "#0f4a96"];
const FIXED = {
  ALB: 0, BRS: 1, CMB: 2, DUN: 3, EVA: 4, // sites
  Pessimistic: 1, Conservative: 2, Optimistic: 3, // scenarios, as in the other projects
  Executed: 0, Backlog: 1, Pipeline: 2, // where the work comes from
};
const OTHER = { en: "Other", es: "Otros" };
const FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'; // Plotly measures with it

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const unique = (values) => [...new Set(values)];

export const label = (name) =>
  name.replace(/_usd$/, " (USD)").replace(/_pct$/, " (%)").replaceAll("_", " ");

export const isMonth = (name) => /(^|_)month$|^contract_closes$/.test(name);

/** Decimals that a whole column needs, so its numbers line up. */
export function decimals(values, name) {
  if (/_pct$/.test(name)) return 1;
  const numbers = values.filter((value) => typeof value === "number");
  const fits = (digits) => numbers.every((n) => Math.abs(n - n.toFixed(digits)) < 1e-9);
  return [0, 1].find(fits) ?? 2;
}

/** Text of a value: `$1,234`, `12.3%`, `Jan 2027`... */
export function format(value, name, lang, digits = decimals([value], name)) {
  if (value === null || value === undefined) return "–";
  const locale = lang === "es" ? "es-CO" : "en-US";
  if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    if (!isMonth(name)) return value;
    const options = { month: "short", year: "numeric", timeZone: "UTC" };
    return new Intl.DateTimeFormat(locale, options).format(new Date(value));
  }
  if (typeof value !== "number") return String(value);
  if (/^year$|(^|_)(number|id)$/.test(name)) return String(value);
  const text = new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
  if (/_usd$/.test(name)) return `$${text}`.replace("$-", "-$");
  return /_pct$/.test(name) ? `${text}%` : text;
}

function layout(lang, extra) {
  const ink = css("--ink-soft");
  const axis = {
    automargin: true,
    tickfont: { color: ink },
    linecolor: css("--line-strong"),
    ticks: "",
    fixedrange: true,
    zeroline: false,
  };
  const { xaxis = {}, yaxis = {}, ...rest } = extra;
  return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: FONT, size: 13, color: css("--ink") },
    margin: { l: 8, r: 16, t: 8, b: 8 },
    height: 340,
    hoverlabel: { bgcolor: css("--surface"), bordercolor: css("--line-strong"), font: { color: css("--ink") } },
    legend: { orientation: "h", x: 0, y: 1.02, yanchor: "bottom", traceorder: "normal", font: { color: ink } },
    separators: lang === "es" ? ",." : ".,",
    xaxis: { ...axis, showgrid: false, ...xaxis },
    yaxis: { ...axis, gridcolor: css("--line"), rangemode: "tozero", ...yaxis },
    ...rest,
  };
}

const gap = () => ({ color: css("--surface"), width: 1.5 });
const title = (name) => ({ text: label(name), font: { size: 12, color: css("--ink-soft") }, standoff: 8 });

/** Rows of the answer as objects. */
const records = ({ columns, rows }) =>
  rows.map((row) => Object.fromEntries(columns.map((column, i) => [column, row[i]])));

/** One group of rows per color; past eight entities the smallest ones fold into "Other". */
function series(data, spec, lang) {
  if (!spec.color) return [{ name: label(spec.y), rows: data, color: PALETTE[0] }];
  const slot = (name) => FIXED[name] ?? PALETTE.length;
  let names = unique(data.map((row) => row[spec.color])).sort();
  names.sort((a, b) => slot(a) - slot(b));
  let folded = [];
  if (names.length > PALETTE.length) {
    const size = (name) =>
      data.filter((row) => row[spec.color] === name).reduce((sum, row) => sum + row[spec.y], 0);
    const kept = new Set([...names].sort((a, b) => size(b) - size(a)).slice(0, PALETTE.length - 1));
    folded = names.filter((name) => !kept.has(name));
    names = names.filter((name) => kept.has(name));
  }
  const groups = names.map((name, i) => ({
    name: String(name),
    rows: data.filter((row) => row[spec.color] === name),
    color: spec.palette === "ordinal" ? ORDINAL[i] : PALETTE[FIXED[name] ?? i],
  }));
  if (folded.length) {
    const totals = new Map();
    for (const row of data.filter((r) => folded.includes(r[spec.color]))) {
      totals.set(row[spec.x], (totals.get(row[spec.x]) ?? 0) + row[spec.y]);
    }
    const rows = [...totals].map(([x, y]) => ({ [spec.x]: x, [spec.y]: y }));
    groups.push({ name: `${OTHER[lang]} (${folded.join(", ")})`, rows, color: css("--line-strong") });
  }
  return groups;
}

const hover = (group, spec, lang) =>
  group.rows.map((row) => `${group.name}: <b>${format(row[spec.y], spec.y, lang)}</b>`);

function bars(data, spec, lang) {
  const groups = series(data, spec, lang);
  const traces = groups.map((group) => ({
    type: "bar",
    name: group.name,
    x: group.rows.map((row) => String(row[spec.x])),
    y: group.rows.map((row) => row[spec.y]),
    marker: { color: group.color, line: gap(), cornerradius: spec.kind === "grouped" ? 4 : 0 },
    hovertext: hover(group, spec, lang),
    hoverinfo: "text",
  }));
  return [
    traces,
    layout(lang, {
      barmode: spec.kind === "grouped" ? "group" : "stack",
      bargap: 0.35,
      hovermode: "x unified",
      showlegend: groups.length > 1,
      xaxis: { type: "category", categoryorder: "array", categoryarray: unique(data.map((r) => String(r[spec.x]))) },
      yaxis: { title: title(spec.y) },
    }),
  ];
}

function lines(data, spec, lang) {
  const groups = series(data, spec, lang);
  const traces = groups.map((group) => ({
    type: "scatter",
    mode: group.rows.length > 40 ? "lines" : "lines+markers",
    name: group.name,
    x: group.rows.map((row) => row[spec.x]),
    y: group.rows.map((row) => row[spec.y]),
    line: { color: group.color, width: 2 },
    marker: { size: 7, line: gap() },
    hovertext: hover(group, spec, lang),
    hoverinfo: "text",
  }));
  const values = data.map((row) => row[spec.y]);
  const low = Math.min(...values);
  const near = low > 0.4 * Math.max(...values); // a line does not need a zero baseline
  return [
    traces,
    layout(lang, {
      hovermode: "x unified",
      showlegend: groups.length > 1,
      xaxis: isMonth(spec.x) ? { type: "date", hoverformat: "%b %Y" } : { title: title(spec.x), dtick: 1 },
      yaxis: { title: title(spec.y), rangemode: near ? "normal" : "tozero" },
    }),
  ];
}

function horizontalBars(data, spec, lang) {
  const values = data.map((row) => row[spec.x]);
  const digits = decimals(values, spec.x);
  const labels = values.map((value) => format(value, spec.x, lang, digits));
  const trace = {
    type: "bar",
    orientation: "h",
    x: values,
    y: data.map((row) => row[spec.y]),
    text: labels,
    textposition: "outside",
    cliponaxis: false,
    marker: { color: PALETTE[0], cornerradius: 4 },
    hovertext: data.map((row, i) => `${row[spec.y]}: <b>${labels[i]}</b>`),
    hoverinfo: "text",
  };
  return [
    [trace],
    layout(lang, {
      height: 70 + 36 * data.length,
      bargap: 0.4,
      margin: { l: 8, r: 72, t: 8, b: 8 },
      xaxis: { title: title(spec.x), showticklabels: false, rangemode: "tozero" },
      yaxis: { autorange: "reversed", showgrid: false, type: "category", ticksuffix: "  " },
    }),
  ];
}

function heatmap(data, spec, lang) {
  const xs = unique(data.map((row) => row[spec.x]));
  const ys = unique(data.map((row) => row[spec.y]));
  const cell = new Map(data.map((row) => [`${row[spec.x]}|${row[spec.y]}`, row[spec.value]]));
  const z = ys.map((y) => xs.map((x) => cell.get(`${x}|${y}`) ?? null));
  const diverging = spec.palette === "diverging";
  const limit = Math.max(...z.flat().map((value) => Math.abs(value ?? 0)));
  const digits = decimals(z.flat(), spec.value);
  const years = isMonth(spec.x) ? unique(xs.map((x) => x.slice(0, 4))) : [];
  const monthOnly = new Intl.DateTimeFormat(lang, { month: "short", timeZone: "UTC" });
  const trace = {
    type: "heatmap",
    x: xs.map((x) => (years.length === 1 ? monthOnly.format(new Date(x)) : format(x, spec.x, lang))),
    y: ys,
    z,
    xgap: 2,
    ygap: 2,
    text: z.map((row) => row.map((value) => format(value, spec.value, lang, digits))),
    texttemplate: "%{text}",
    textfont: { color: css("--ink") },
    hovertemplate: "%{y} · %{x}: <b>%{text}</b><extra></extra>",
    showscale: false,
    zmin: diverging ? -limit : 0,
    zmax: limit,
    colorscale: diverging
      ? [[0, css("--cold")], [0.5, css("--neutral")], [1, css("--warm")]]
      : [[0, css("--low")], [1, css("--high")]],
  };
  return [
    [trace],
    layout(lang, {
      height: 80 + 48 * ys.length,
      xaxis: { type: "category", side: "top" },
      yaxis: { autorange: "reversed", showgrid: false, type: "category", ticksuffix: "  " },
    }),
  ];
}

function waterfall(data, spec, lang) {
  let level = 0;
  const steps = data.map((row, i) => {
    const total = i === 0 || i === data.length - 1;
    const value = row[spec.y];
    const base = total ? 0 : level;
    level = total ? value : level + value;
    return { name: row[spec.x], value, base, total };
  });
  const color = (step) => (step.total ? PALETTE[0] : step.value < 0 ? PALETTE[1] : PALETTE[2]);
  const trace = {
    type: "bar",
    x: steps.map((step) => step.name),
    y: steps.map((step) => step.value),
    base: steps.map((step) => step.base),
    text: steps.map((step) => format(step.value, spec.y, lang)),
    textposition: "outside",
    cliponaxis: false,
    marker: { color: steps.map(color), cornerradius: 4 },
    hovertext: steps.map((step) => `${step.name}: <b>${format(step.value, spec.y, lang)}</b>`),
    hoverinfo: "text",
  };
  return [
    [trace],
    layout(lang, { bargap: 0.4, margin: { l: 8, r: 16, t: 28, b: 8 }, yaxis: { title: title(spec.y) } }),
  ];
}

const DRAW = { line: lines, stacked: bars, grouped: bars, hbar: horizontalBars, heatmap, waterfall };
const MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split(" ");

/** Draw `answer` in `node`. Returns false when the columns no longer fit the specification. */
export function draw(node, spec, answer, lang) {
  const channels = ["x", "y", "color", "value"].map((channel) => spec[channel]).filter(Boolean);
  const fits = channels.every((column) => answer.columns.includes(column));
  if (!DRAW[spec.kind] || !fits || !answer.rows.length) {
    window.Plotly.purge(node);
    return false;
  }
  window.Plotly.register({
    moduleType: "locale",
    name: "es",
    dictionary: {},
    format: { shortMonths: MONTHS, months: MONTHS, date: "%d/%m/%Y" },
  });
  const [traces, options] = DRAW[spec.kind](records(answer), spec, lang);
  node.style.height = `${options.height}px`;
  window.Plotly.react(node, traces, options, { displayModeBar: false, responsive: true, locale: lang });
  return true;
}
