# Newtonsoft.Json reader on .NET Core 3.1 to 11

What `JsonTextReader` (Newtonsoft.Json 13.0.3, the same assembly on every runtime) and `JsonConvert.DeserializeObject<JToken>` do with the same inputs on real .NET Core 3.1.32, 5.0.17, 6.0.36, 7.0.20,
8.0.34, 9.0.23, 10.0.16 and 11.0.1. `newtonsoft-reader.json` holds the counts per category and a few examples of every difference between runtimes. The raw answers (gigabytes) are not committed;
`make newtonsoft-reader` rebuilds them (about 3 minutes on a 24-thread laptop).

| | cases | generator |
|---|---|---|
| reader | 13,112,433 (the cases of the System.Text.Json reader oracle, plus the leniencies that only Newtonsoft has: comments, single quotes, unquoted names, `NaN`, `undefined`, constructors, missing values, trailing commas, raw control characters, odd whitespace, trailing content, duplicate names, depth 55 to 2000) | `tools/newtonsoft_oracle/gen_nread.py`, scale 5, seed 2 |

Option sets: `default` (`DateParseHandling.None`, numbers as `double`), `decimal` (`FloatParseHandling.Decimal`), `deep` (`MaxDepth = null`), `stream` (a `StreamReader` over the bytes), `jtoken` (a `JToken` tree).
The answer is the list of events the reader produced (or the events before the failure and the exception type). No case ended as a bug of the generator (BUILD) on any runtime.

## Where the runtimes differ (reference .NET 8)

| runtime | differs | what |
|---|---|---|
| 3.1, 5.0 | 113 | `double` of a 17 digit number written with `.0` or an exponent is one unit in the last place away (`59701507677017188.0`), as for `System.Text.Json` |
| 6.0, 7.0 | 21 | the byte order mark and an incomplete UTF-8 sequence at the end, read through a `StreamReader` (the error position and the replacement character differ) |
| 8.0 to 11 | 0 | |

Identical on every runtime: every escape and every `\u` value, every byte of a string, every number shape, literals, punctuation, comments, constructors, depth, duplicate names, trailing content, whitespace, `NaN`,
`undefined`, single quotes, unquoted names and missing values.

## The core reader (`netdecimal_core::json::parse`, behind `loads`) against this run

`cargo run --release -p netdecimal-core --features json --example newtonsoft_read_replay -- work/newtonsoft-reader-runs` (in the netdecimal repository). The core reader is strict RFC 8259 JSON (no comment, no
trailing comma, no `NaN`, one quote style) and Newtonsoft.Json is not, so this is a measure of the gap, not a test that has to pass. Reference .NET 8, 13,112,433 cases:

| result | cases |
|---|---|
| read the same | 5,760,401 |
| refused by both | 6,088,299 |
| accepted by both, another value | 232,313 |
| accepted only by Newtonsoft.Json | 1,030,602 |
| accepted only by the core reader | 818 |

What the differences are, with an example each:

- **Leniency that Newtonsoft.Json has**: comments (`[1,2,3] // c`), single quotes (`{'a':1}`), unquoted names (`{a:1}`), `NaN`, `Infinity`, `-Infinity` and `undefined`, trailing commas and missing values (`[1,]`, `[,1]`), constructors
  (`new Date(1)`), an empty document (`JObject` null), raw control characters and newlines inside strings, any whitespace the reader treats as such. The core reader refuses all of them.
- **A lone surrogate escape** (`"\uD800"`): Newtonsoft.Json reads it as U+FFFD; the core reader refuses it.
- **A number beyond a double** (`-1e400`): Newtonsoft.Json reads `-Infinity` for a `double`; the core reader refuses it (`FloatRange`).
- **A decimal that underflows** (`359993.5051757537086025030E-90`): `FloatParseHandling.Decimal` gives `0`; the core reader gives `0.0000000000000000000000000000` (scale 28). The same input, another scale.
- **The nesting limit**: Newtonsoft.Json stops at 64 levels by default (`MaxDepth`); the core reader at 512.
- **Accepted only by the core reader (818)**: mostly nesting between 64 and 512 levels (about 700 cases, the limit above), then numbers that the decimal reader of Newtonsoft.Json refuses (`0.00...01` with 40 zeros, 140 cases in the
  number categories), 8 cases of unusual whitespace and 3 of the byte order mark. The categories are in the replay output; these cases have not been looked at one by one.

Nothing of this is imitated yet: it is the list of work for a Newtonsoft reader (WP5 of the plan of phase 2).
