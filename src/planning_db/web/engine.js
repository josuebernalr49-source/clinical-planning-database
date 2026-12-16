// DuckDB in the browser: loads the engine and the Parquet files the first time a query runs.

const VERSION = "1.32.0";
const CDN = `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${VERSION}`;
export const MAX_ROWS = 500;

let session = null;

/** Open the database once; later calls reuse it. `report(stage, share)` gets the progress. */
export function open(catalog, report) {
  session ??= load(catalog, report).catch((error) => {
    session = null; // let the reader try again
    throw error;
  });
  return session;
}

async function load(catalog, report) {
  report("engine", 0);
  const duckdb = await import(`${CDN}/+esm`);
  const bundle = await duckdb.selectBundle(duckdb.getJsDelivrBundles());
  // A worker cannot be created from another origin: a local one imports the script of the CDN.
  const shim = URL.createObjectURL(
    new Blob([`importScripts("${bundle.mainWorker}");`], { type: "text/javascript" }),
  );
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), new Worker(shim));
  await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
  URL.revokeObjectURL(shim);
  await db.open({ query: { castBigIntToDouble: true, castDecimalToDouble: true } });
  const connection = await db.connect();

  const tables = catalog.load_order;
  let loaded = 0;
  report("data", 0);
  await Promise.all(
    tables.map(async (table) => {
      const response = await fetch(`data/${table}.parquet`);
      if (!response.ok) throw new Error(`${table}.parquet: HTTP ${response.status}`);
      const bytes = new Uint8Array(await response.arrayBuffer());
      await db.registerFileBuffer(`${table}.parquet`, bytes);
      loaded += 1;
      report("data", loaded / tables.length);
    }),
  );
  for (const table of tables) {
    await connection.query(`CREATE TABLE ${table} AS SELECT * FROM '${table}.parquet'`);
  }
  await connection.query("CREATE SCHEMA mart");
  for (const script of catalog.marts) await connection.query(script);
  report("ready", 1);
  return connection;
}

/** Run a query and return `{columns, rows, total}` with plain values. */
export async function run(connection, sql) {
  const table = await connection.query(sql);
  const columns = table.schema.fields.map((field) => field.name);
  const readers = table.schema.fields.map((field, index) => reader(field.type, table.getChildAt(index)));
  const total = table.numRows;
  const rows = [];
  for (let i = 0; i < Math.min(total, MAX_ROWS); i += 1) rows.push(readers.map((read) => read(i)));
  return { columns, rows, total };
}

/** How to turn one Arrow column into numbers, text and ISO dates. */
function reader(type, vector) {
  const name = String(type);
  if (name.startsWith("Date") || name.startsWith("Timestamp")) {
    return (i) => {
      const value = vector.get(i);
      return value === null ? null : new Date(Number(value)).toISOString().slice(0, 10);
    };
  }
  return (i) => plain(vector.get(i), type);
}

function plain(value, type) {
  if (value === null || value === undefined) return null;
  if (typeof value === "bigint") return Number(value);
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (ArrayBuffer.isView(value) && type.scale !== undefined) {
    return Number(BigInt.asIntN(128, words(value))) / 10 ** type.scale; // 128-bit decimal
  }
  return typeof value === "object" ? String(value) : value;
}

function words(value) {
  const parts = new Uint32Array(value.buffer, value.byteOffset, value.byteLength / 4);
  return parts.reduceRight((total, word) => (total << 32n) | BigInt(word), 0n);
}

/** Are two answers the same? Numbers may differ in the last decimals of a float. */
export function sameAnswer(stored, fresh) {
  if (stored.columns.join() !== fresh.columns.join() || stored.rows.length !== fresh.total) return false;
  return stored.rows.every((row, i) =>
    row.every((value, j) => {
      const other = fresh.rows[i][j];
      if (typeof value === "number" && typeof other === "number") {
        return Math.abs(value - other) <= 1e-9 * Math.max(1, Math.abs(value));
      }
      return value === other;
    }),
  );
}
