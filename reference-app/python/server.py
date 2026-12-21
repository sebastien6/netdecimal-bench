"""The invoice scenario with netdecimal and only the standard library (wsgiref)."""

from __future__ import annotations

import sys
from wsgiref.simple_server import WSGIRequestHandler, make_server

from netdecimal import NetDecimal, wire


def invoice(body: bytes) -> bytes:
    request = wire.loads(body)
    lines = []
    subtotal = tax = total = tax_once = NetDecimal(0)
    for line in request["lines"]:
        qty, price, discount_pct, tax_pct = (NetDecimal(line[k]) for k in ("qty", "unitPrice", "discountPct", "taxPct"))
        net = qty * price
        discount = net * discount_pct / 100
        taxable = net - discount
        line_tax = (taxable * tax_pct / 100).round(2)
        line_total = taxable + line_tax
        lines.append({"net": net, "discount": discount, "taxable": taxable, "tax": line_tax, "total": line_total})
        subtotal += taxable
        tax += line_tax
        total += line_total
        tax_once += taxable * tax_pct / 100
    return wire.dumps({"lines": lines, "subtotal": subtotal, "tax": tax, "taxRoundedOnce": tax_once.round(2), "total": total})


def app(environ, start_response):
    if environ["REQUEST_METHOD"] != "POST" or environ["PATH_INFO"] != "/invoice":
        start_response("404 Not Found", [])
        return [b""]
    body = environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0))
    try:
        out, status = invoice(body), "200 OK"
    except OverflowError:
        out, status = b'{"error":"overflow"}', "400 Bad Request"
    start_response(status, [("Content-Type", "application/json")])
    return [out]


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):  # no access log
        pass


if __name__ == "__main__":
    make_server("127.0.0.1", int(sys.argv[1]), app, handler_class=Quiet).serve_forever()
