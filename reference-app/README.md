# Reference app

The same small invoicing scenario in three services, answered **byte for byte the same**:

| Service | Code | Role |
|---|---|---|
| `csharp/` | .NET 8 minimal API, `System.Decimal`, Newtonsoft.Json default settings | the truth |
| `python/` | standard library `wsgiref` + `netdecimal` + `netdecimal.wire` | must match |
| `node/` | `node:http` + `netdecimal` + `netdecimal/wire` | must match |

`cases/invoice.json` holds the scenarios (request body each). `run.py` starts the services, posts every case to all of them,
and compares status code and response bytes with the C# answer. It stops only the services it started.

```bash
# the library built first: make build (library root) and pnpm build (library node/)
<library>/python/.venv/bin/python reference-app/run.py
```

Status: skeleton with one scenario family (invoice: quantity x price, percent discount, tax rounded per line against once,
29-digit and overflow edges, scale 28, credit note). Next scenarios: allocation of a remainder, currency rates, batch totals,
System.Text.Json settings, formatting. A framework variant of each service (to prove the library is framework agnostic) comes after.
