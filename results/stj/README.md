# System.Text.Json oracle

What `JsonSerializer` (the writer) and `Utf8JsonReader` / `JsonDocument` (the reader) do on real .NET Core 3.1.32, 5.0.17, 6.0.36, 7.0.20, 8.0.34, 9.0.23, 10.0.16 and 11.0.1,
the same inputs on every runtime. `writer.json` and `reader.json` hold the counts per category and a few examples of every difference. The raw answers (gigabytes) are
not committed; `make stj-writer` and `make stj-reader` rebuild them (about 5 minutes each on a 24-thread laptop). No NuGet package: System.Text.Json is part of the
shared framework since 3.0, the oracle is built once for netcoreapp3.1 and run on each runtime with `--fx-version`.

| | cases | generator |
|---|---|---|
| writer | 59,268,630 (about 6.7 million exhaustive or boundary cases + random trees, under 2 to 5 option sets each) | `tools/stj_oracle/gen_extreme.py`, scale 10, seed 2 |
| reader | 11,554,962 (exhaustive grammars + 5 million random damaged documents) | `tools/stj_oracle/gen_read.py`, scale 5, seed 2 |

A case is counted as different when two runtimes both answered and the answers differ; an option that a runtime lacks (`JsonNumberHandling` on 3.1, `DateOnly` before 6)
answers UNSUPPORTED and is never a difference. No case ended as a bug of the generator (BUILD) on any runtime.

## Writer: where the runtimes differ (reference .NET 8)

| runtime | differs | what |
|---|---|---|
| 3.1 | 2,008,976 | doubles and floats written with more digits than the shortest round trip (`4.5508275003000003E+18` for `4.5508275003E+18`, float `52672992` for `52672990`); `DictionaryKeyPolicy = CamelCase` is not applied to the keys of a `Dictionary<string, object>` at all (`Id` stays `Id`); relaxed encoder and `UnicodeRanges.All` use an older table of safe characters and write a lone surrogate as a raw U+FFFD; no `JsonNumberHandling` (UNSUPPORTED) |
| 5.0 | 1,873,210 | same encoder behaviour as 3.1 (table of safe characters, lone surrogate raw), CamelCase lower-cases ASCII only (`À` stays `À`), `JsonNumberHandling` available |
| 6.0 | 51,756 | table of safe characters of an older Unicode version; `DateOnly` has no converter (NotSupportedException) |
| 7.0 | 820 | 4 characters of the safe table, in values and keys |
| 8.0 | reference | |
| 9.0 | 6 | 2^-25 and 2^-958 (with their neighbours in the last place and their negatives) written with the 16 digit shortest form (`2.980232238769531E-08`), where 8, 10 and 11 write 17 digits (`2.9802322387695312E-08`) |
| 10.0, 11.0 | 8,391 | the table of safe characters follows a newer Unicode version (44 characters in values, 49 in keys, per exhaustive pass) |

Identical on every runtime (3.1 to 11): every decimal at every scale 0 to 28 (and negative zero), every `long`, every date, offset and tick resolution, depth around the limit of 64,
array and object shapes, null handling, the default and indented encoders, `WriteAsString` where it exists.

## Reader: where the runtimes differ (reference .NET 8)

Strictness is identical from 3.1 to 11 on 41 of 43 categories: every number shape, every escape and every `\u` value, every byte of a string, valid and invalid UTF-8,
every byte between tokens, literals, punctuation, comments and trailing commas under each option, depth 0 to 2000.

| runtime | differs | what |
|---|---|---|
| 3.1, 5.0, 6.0 | 141 | `TryGetDouble` is one unit in the last place off for some 16 to 17 digit integers written with `.0` (`9040551790893089.0`); fixed in 7.0 |
| 7.0 to 11 | 0 | (but `-9777243666452067328.0` is one unit in the last place off on every runtime) |

## netdecimal's System.Text.Json reader against this run

`cargo run --release -p netdecimal-core --features json --example stj_read_replay -- work/stj-reader-runs <version> [floats]` (in the netdecimal repository) replays the cases of the reader run
through `netdecimal_core::json::parse_stj` and compares the events and the decimal of every number with what each runtime answered. The option sets `default` and `doc` are compared (9,024,324 of
the 11,554,962 cases; the others read comments or trailing commas, which the core reader refuses). A string, a name or a number that .NET reads but cannot convert (a lone surrogate, bytes that are not
UTF-8, a number beyond a decimal) is refused by the core and counted separately (1,283,585 cases).

| runtime | compared | different |
|---|---|---|
| 3.1, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0 | 9,024,324 | 0 (decimals) |

With `floats` (numbers as `double`): 0 different on 8, 9, 10, 11 except `-9777243666452067328.0` (every runtime from 3.1 to 11 is one unit in the last place away from the nearest double); on 3.1, 5, 6
128 in all (that one included; counted over the option sets `default` and `doc`), the 16 to 17 digit integers written with `.0` that were mostly fixed in 7.0. The rounding of a decimal that `Utf8JsonReader.GetDecimal` does (half up when 29 digits fit and more follow, half to even
when the 29th digit does not fit or the scale is above 28) differs from `decimal.Parse` (half to even for every tie): 592 cases of the random numbers show it. A recorded subset (`record_read.py`: 57,994 cases)
is `testdata/dotnet/read-stj-dotnet.tsv.gz` in the netdecimal repository, replayed by its tests and by the Python and TypeScript tests.

## netdecimal's System.Text.Json writer against this run

`cargo run --release -p netdecimal-core --features json --example stj_replay -- work/stj-writer-runs10 <version> [core3]` (in the netdecimal repository) replays every case of the writer
run through `netdecimal_core::json::Writer::stj` and compares it with what each runtime answered. 59,268,630 cases; the option sets `default` and `string` (32,095,329 cases) are
expressible; the others (relaxed encoder, indentation, `ignorenull`, `camelkeys`, `ranges-all`) are not imitated yet. Integers beyond `long` are left out: .NET has no converter for them and
writes the properties of a `BigInteger` instead.

| runtime | cases replayed | different |
|---|---|---|
| 3.1 (`core3`; floats and the string option left out) | 17,234,270 | 0 |
| 5.0 | 32,095,217 | 0 |
| 6.0 | 32,095,329 | 112: `DateOnly`, which has no converter before .NET 7 |
| 7.0 | 32,095,329 | 0 |
| 8.0 | 32,095,329 | 0 |
| 9.0 | 32,095,329 | 4: doubles that .NET 9 writes with 16 digits where the other runtimes write 17 |
| 10.0 | 32,095,329 | 0 |
| 11.0 | 32,095,329 | 0 |

A recorded subset (`record.py`: 187,865 cases, .NET 8 plus the answers of 3.1 where they differ) is `testdata/dotnet/wire-stj-dotnet.tsv.gz` in the netdecimal repository, replayed by its tests.
