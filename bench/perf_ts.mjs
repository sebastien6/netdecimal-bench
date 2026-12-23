// ns per operation of the TypeScript package, measured as benchmarks/plot.py measures the Python one (same operands, one warm-up pass, 60 timed passes).
//   NETDECIMAL_REPO=../netdecimal node bench/perf_ts.mjs operands.txt     (operands.txt: one "x|y" per line)
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const repo = resolve(process.env.NETDECIMAL_REPO ?? "../netdecimal");
const { NetDecimal } = await import(pathToFileURL(`${repo}/node/dist/index.js`).href);
const pairs = readFileSync(process.argv[2], "utf8").trim().split("\n").map((l) => l.split("|"));
const xs = pairs.map(([x]) => new NetDecimal(x));
const ys = pairs.map(([, y]) => new NetDecimal(y));
const n = xs.length;
const PASSES = 60;

const ops = {
  add: () => { const r = new Array(n); for (let i = 0; i < n; i++) r[i] = xs[i].add(ys[i]); return r; },
  mul: () => { const r = new Array(n); for (let i = 0; i < n; i++) r[i] = xs[i].mul(ys[i]); return r; },
  div: () => { const r = new Array(n); for (let i = 0; i < n; i++) r[i] = xs[i].div(ys[i]); return r; },
  round2: () => { const r = new Array(n); for (let i = 0; i < n; i++) r[i] = xs[i].mul(ys[i]).round(2); return r; },
};
const out = {};
for (const [name, f] of Object.entries(ops)) {
  f();
  const t = process.hrtime.bigint();
  for (let k = 0; k < PASSES; k++) f();
  out[name] = Number(process.hrtime.bigint() - t) / (n * PASSES);
}
console.log(JSON.stringify(out));
