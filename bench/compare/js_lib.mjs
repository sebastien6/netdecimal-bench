// Usage: node js_lib.mjs <decimal.js|bignumber.js|decimal.js-light|big.js>   (lines "op|a|b|dp|mode" on stdin)
import { createRequire } from "node:module";
import readline from "node:readline";
const require = createRequire((process.env.COMPETITORS_NODE ?? new URL("../../work/competitors/node/package.json", import.meta.url)));
const name = process.argv[2];
const away = (m) => m === "away";
let D, cfg;
if (name === "decimal.js" || name === "decimal.js-light") {
  D = require(name);
  const light = name === "decimal.js-light";
  D.set({ precision: 28, rounding: D.ROUND_HALF_EVEN, toExpNeg: -1e9, toExpPos: 1e9, minE: -1e9, maxE: 1e9,
          ...(light ? {} : { modulo: D.ROUND_DOWN }) });
  cfg = {
    num: (s) => new D(s || "0"),
    rem: (x, y) => x.mod(y),
    round: (x, dp, m) => x.toDecimalPlaces(dp, away(m) ? D.ROUND_HALF_UP : D.ROUND_HALF_EVEN),
    int: (op, x) => x.toDecimalPlaces(0, { trunc: D.ROUND_DOWN, floor: D.ROUND_FLOOR, ceil: D.ROUND_CEIL }[op]),
    str: (r) => r.toFixed(),
  };
} else if (name === "bignumber.js") {
  D = require(name).BigNumber ?? require(name);
  D.config({ DECIMAL_PLACES: 28, ROUNDING_MODE: D.ROUND_HALF_EVEN, MODULO_MODE: D.ROUND_DOWN, EXPONENTIAL_AT: 1e9 });
  cfg = {
    num: (s) => { const v = new D(s || "0"); if (v.isNaN()) throw new Error("format"); return v; },
    rem: (x, y) => x.mod(y),
    round: (x, dp, m) => x.decimalPlaces(dp, away(m) ? D.ROUND_HALF_UP : D.ROUND_HALF_EVEN),
    int: (op, x) => x.integerValue({ trunc: D.ROUND_DOWN, floor: D.ROUND_FLOOR, ceil: D.ROUND_CEIL }[op]),
    str: (r) => r.toFixed(),
  };
} else if (name === "big.js") {
  D = require(name);
  D.DP = 28; D.RM = D.roundHalfEven; D.strict = false; D.NE = -1e9; D.PE = 1e9;
  cfg = {
    num: (s) => new D(s || "0"),
    rem: (x, y) => x.mod(y),
    round: (x, dp, m) => x.round(dp, away(m) ? D.roundHalfUp : D.roundHalfEven),
    int: (op, x) => x.round(0, { trunc: D.roundDown, floor: x.lt(0) ? D.roundUp : D.roundDown, ceil: x.lt(0) ? D.roundDown : D.roundUp }[op]),
    str: (r) => r.toFixed(),
  };
} else throw new Error("unknown lib " + name);

function answer(line) {
  const [op, a, b, dp, mode] = line.split("|");
  let x, y;
  try {
    x = cfg.num(a); y = cfg.num(b);
  } catch { return "ERR:format"; }
  try {
    let r;
    if (op === "parse") r = x;
    else if (op === "add") r = x.plus(y);
    else if (op === "sub") r = x.minus(y);
    else if (op === "mul") r = x.times(y);
    else if (op === "div") { if ((y.eq ? y.eq(0) : y.isZero())) return "ERR:div0"; r = x.div(y); }
    else if (op === "rem") { if ((y.eq ? y.eq(0) : y.isZero())) return "ERR:div0"; r = cfg.rem(x, y); }
    else if (op === "round") r = cfg.round(x, parseInt(dp, 10), mode);
    else r = cfg.int(op, x);
    if (!r.isFinite || r.isFinite()) return cfg.str(r);
    return "ERR:div0";
  } catch (e) {
    return /zero/i.test(String(e)) ? "ERR:div0" : "ERR:overflow";
  }
}
const rl = readline.createInterface({ input: process.stdin });
const out = [];
rl.on("line", (l) => out.push(answer(l)));
rl.on("close", () => process.stdout.write(out.join("\n") + "\n"));
