// The invoice scenario with netdecimal and only node:http.
import { createServer } from "node:http";
import { NetDecimal, OverflowError } from "netdecimal";
import { dumps, loads } from "netdecimal/wire";

const D = (v) => new NetDecimal(v);

function invoice(body) {
  const request = loads(body);
  const lines = [];
  let subtotal = D(0), tax = D(0), total = D(0), taxOnce = D(0);
  for (const line of request.lines) {
    const qty = D(line.qty), price = D(line.unitPrice), discountPct = D(line.discountPct), taxPct = D(line.taxPct);
    const net = qty.mul(price);
    const discount = net.mul(discountPct).div(100);
    const taxable = net.sub(discount);
    const lineTax = taxable.mul(taxPct).div(100).round(2);
    const lineTotal = taxable.add(lineTax);
    lines.push({ net, discount, taxable, tax: lineTax, total: lineTotal });
    subtotal = subtotal.add(taxable);
    tax = tax.add(lineTax);
    total = total.add(lineTotal);
    taxOnce = taxOnce.add(taxable.mul(taxPct).div(100));
  }
  return dumps({ lines, subtotal, tax, taxRoundedOnce: taxOnce.round(2), total });
}

createServer((req, res) => {
  if (req.method !== "POST" || req.url !== "/invoice") return res.writeHead(404).end();
  const chunks = [];
  req.on("data", (c) => chunks.push(c));
  req.on("end", () => {
    try {
      const answer = invoice(Buffer.concat(chunks)); // computed first: an overflow must not leave a 200 header behind
      res.writeHead(200, { "Content-Type": "application/json" }).end(answer);
    } catch (e) {
      if (!(e instanceof OverflowError)) throw e;
      res.writeHead(400, { "Content-Type": "application/json" }).end('{"error":"overflow"}');
    }
  });
}).listen(Number(process.argv[2]), "127.0.0.1");
