using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;

// Lab only. PerfOracle operands.txt [passes]
// operands.txt: one "a|b" per line (netdecimal/benchmarks/operands.txt, the file the Python and TypeScript runs read). Prints one line of JSON:
// ns per operation of System.Decimal for add, mul, div and round2 (Math.Round(a * b, 2)), the median of 5 trials of `passes` (60) passes over all
// operands, after a 1.5 s warm-up (default JIT settings), net of the loop itself (`loop`: res[i] = xs[i], also printed).
// Results go into an array so the JIT cannot drop the work; the same protocol as netdecimal/benchmarks/workload.py and node/bench/perf.mjs.
var inv = CultureInfo.InvariantCulture;
var lines = File.ReadAllLines(args[0]);
int passes = args.Length > 1 ? int.Parse(args[1], inv) : 60;
int n = lines.Length;
var xs = new decimal[n];
var ys = new decimal[n];
for (int i = 0; i < n; i++)
{
    var f = lines[i].Split('|');
    xs[i] = decimal.Parse(f[0], NumberStyles.Float, inv);
    ys[i] = decimal.Parse(f[1], NumberStyles.Float, inv);
}
var res = new decimal[n];

double Time(Action pass)
{
    // Warm up by time, not by count: the runtime tiers hot code up after a delay (about 100 ms), so measure only after ~1.5 s of passes.
    var warm = Stopwatch.StartNew();
    while (warm.ElapsedMilliseconds < 1500) pass();
    var trials = new double[5];
    var sw = new Stopwatch();
    for (int t = 0; t < trials.Length; t++)
    {
        sw.Restart();
        for (int p = 0; p < passes; p++) pass();
        sw.Stop();
        trials[t] = sw.Elapsed.TotalMilliseconds * 1e6 / ((double)n * passes);
    }
    Array.Sort(trials);
    return trials[trials.Length / 2];
}

double loop = Time(() => { for (int i = 0; i < n; i++) res[i] = xs[i]; });
double add = Time(() => { for (int i = 0; i < n; i++) res[i] = xs[i] + ys[i]; });
double mul = Time(() => { for (int i = 0; i < n; i++) res[i] = xs[i] * ys[i]; });
double div = Time(() => { for (int i = 0; i < n; i++) res[i] = xs[i] / ys[i]; });
double round2 = Time(() => { for (int i = 0; i < n; i++) res[i] = Math.Round(xs[i] * ys[i], 2); });
GC.KeepAlive(res);
double Net(double t) => Math.Max(t - loop, 0);
Console.WriteLine(FormattableString.Invariant($"{{\"runtime\":\"{Environment.Version}\",\"add\":{Net(add):F3},\"mul\":{Net(mul):F3},\"div\":{Net(div):F3},\"round2\":{Net(round2):F3},\"loop\":{loop:F3}}}"));
