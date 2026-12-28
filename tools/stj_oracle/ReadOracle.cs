// Reader oracle for System.Text.Json. Reads one line per case: [option set, base64 of the input bytes, category] and writes one answer per line:
//   OK:<base64 of the events>                        the whole input was read
//   ERR:<exception type>@<line>,<byte>:<base64 of the events read before the failure>
// Events (separated by ';' in the text that is base64 encoded):  { } [ ]   P<hex utf16 of the name>   S<hex utf16 of the string>   T F Z (true false null)
//   N<raw text>|d=<decimal>|f=<double bits hex>|s=<single bits hex>|i=<int64>|u=<uint64>|l=<int32>   (x where the Try-getter says no or throws)
//   C<hex utf16 of the comment>
// Names and strings go through GetString(), so what is compared is what an application sees (escapes resolved, lone surrogates kept as they are).
// Option sets: default (JsonReaderOptions defaults: no comments, no trailing commas, depth 64); comments (CommentHandling.Skip + AllowTrailingCommas);
// allowcomments (CommentHandling.Allow); deep (MaxDepth 100000); doc (JsonDocument.Parse with the defaults, then walked).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.Json;

internal static class Program
{
    private static void Main()
    {
        var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false), 1 << 16) { NewLine = "\n" };
        var input = new JsonDocumentOptions { MaxDepth = 10 };
        string line;
        while ((line = Console.In.ReadLine()) != null)
        {
            var events = new StringBuilder();
            string answer;
            try
            {
                string set; byte[] bytes;
                using (var doc = JsonDocument.Parse(line, input))
                {
                    set = doc.RootElement[0].GetString();
                    bytes = Convert.FromBase64String(doc.RootElement[1].GetString());
                }
                answer = Run(set, bytes, events);
            }
            catch (Exception e)
            {
                answer = "BUILD:input:" + e.GetType().Name;
            }
            stdout.WriteLine(answer);
        }
        stdout.Flush();
    }

    private static string Run(string set, byte[] bytes, StringBuilder events)
    {
        try
        {
            if (set == "doc") ReadDocument(bytes, events);
            else ReadTokens(set, bytes, events);
            return "OK:" + Convert.ToBase64String(Encoding.UTF8.GetBytes(events.ToString()));
        }
        catch (JsonException e)
        {
            return "ERR:" + e.GetType().Name + "@" + e.LineNumber + "," + e.BytePositionInLine + ":" + Convert.ToBase64String(Encoding.UTF8.GetBytes(events.ToString()));
        }
        catch (Exception e)
        {
            return "ERR:" + e.GetType().Name + ":" + Convert.ToBase64String(Encoding.UTF8.GetBytes(events.ToString()));
        }
    }

    private static string Hex16(string s)
    {
        var sb = new StringBuilder(s.Length * 4);
        foreach (var c in s) sb.Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
        return sb.ToString();
    }

    private static string Text(ref Utf8JsonReader r, int what)
    {
        try { return Hex16(what == 0 ? r.GetString() : r.GetComment()); }
        catch (Exception) { return "x"; }
    }

    private static string Safe(Func<string> f)
    {
        try { return f(); }
        catch (Exception) { return "x"; }
    }

    private static string Number(string raw, Func<(bool, decimal)> d, Func<(bool, double)> f, Func<(bool, float)> s, Func<(bool, long)> i, Func<(bool, ulong)> u, Func<(bool, int)> l)
    {
        string D() { var r = d(); return r.Item1 ? r.Item2.ToString(CultureInfo.InvariantCulture) : "x"; }
        string F() { var r = f(); return r.Item1 ? BitConverter.DoubleToInt64Bits(r.Item2).ToString("x16", CultureInfo.InvariantCulture) : "x"; }
        string S() { var r = s(); return r.Item1 ? BitConverter.ToInt32(BitConverter.GetBytes(r.Item2), 0).ToString("x8", CultureInfo.InvariantCulture) : "x"; }
        string I() { var r = i(); return r.Item1 ? r.Item2.ToString(CultureInfo.InvariantCulture) : "x"; }
        string U() { var r = u(); return r.Item1 ? r.Item2.ToString(CultureInfo.InvariantCulture) : "x"; }
        string L() { var r = l(); return r.Item1 ? r.Item2.ToString(CultureInfo.InvariantCulture) : "x"; }
        return "N" + raw + "|d=" + Safe(D) + "|f=" + Safe(F) + "|s=" + Safe(S) + "|i=" + Safe(I) + "|u=" + Safe(U) + "|l=" + Safe(L);
    }

    private static void ReadTokens(string set, byte[] bytes, StringBuilder ev)
    {
        var options = new JsonReaderOptions();
        switch (set)
        {
            case "default": break;
            case "comments": options.CommentHandling = JsonCommentHandling.Skip; options.AllowTrailingCommas = true; break;
            case "allowcomments": options.CommentHandling = JsonCommentHandling.Allow; break;
            case "deep": options.MaxDepth = 100000; break;
            default: throw new ArgumentException("unknown option set " + set);
        }
        var reader = new Utf8JsonReader(bytes, options);
        while (reader.Read())
        {
            switch (reader.TokenType)
            {
                case JsonTokenType.StartObject: ev.Append("{;"); break;
                case JsonTokenType.EndObject: ev.Append("};"); break;
                case JsonTokenType.StartArray: ev.Append("[;"); break;
                case JsonTokenType.EndArray: ev.Append("];"); break;
                case JsonTokenType.PropertyName: ev.Append("P").Append(Text(ref reader, 0)).Append(';'); break;
                case JsonTokenType.String: ev.Append("S").Append(Text(ref reader, 0)).Append(';'); break;
                case JsonTokenType.Comment: ev.Append("C").Append(Text(ref reader, 1)).Append(';'); break;
                case JsonTokenType.True: ev.Append("T;"); break;
                case JsonTokenType.False: ev.Append("F;"); break;
                case JsonTokenType.Null: ev.Append("Z;"); break;
                case JsonTokenType.Number:
                    var raw = Encoding.UTF8.GetString(reader.ValueSpan.ToArray());
                    ev.Append(NumberOf(raw, bytes, reader.TokenStartIndex, reader.ValueSpan.Length)).Append(';');
                    break;
            }
        }
    }

    // A ref struct cannot be captured by a lambda: the number is read again from its own bytes by a reader that starts at it.
    private static string NumberOf(string raw, byte[] bytes, long start, int length)
    {
        var slice = new byte[length];
        Array.Copy(bytes, (int)start, slice, 0, length);
        return Number(raw,
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetDecimal(out var v), v); },
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetDouble(out var v), v); },
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetSingle(out var v), v); },
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetInt64(out var v), v); },
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetUInt64(out var v), v); },
            () => { var r = new Utf8JsonReader(slice, true, default); r.Read(); return (r.TryGetInt32(out var v), v); });
    }

    private static void ReadDocument(byte[] bytes, StringBuilder ev)
    {
        using (var doc = JsonDocument.Parse(bytes)) Walk(doc.RootElement, ev);
    }

    private static void Walk(JsonElement e, StringBuilder ev)
    {
        switch (e.ValueKind)
        {
            case JsonValueKind.Object:
                ev.Append("{;");
                foreach (var p in e.EnumerateObject()) { ev.Append("P").Append(Safe(() => Hex16(p.Name))).Append(';'); Walk(p.Value, ev); }
                ev.Append("};");
                break;
            case JsonValueKind.Array:
                ev.Append("[;");
                foreach (var x in e.EnumerateArray()) Walk(x, ev);
                ev.Append("];");
                break;
            case JsonValueKind.String: ev.Append("S").Append(Safe(() => Hex16(e.GetString()))).Append(';'); break;
            case JsonValueKind.True: ev.Append("T;"); break;
            case JsonValueKind.False: ev.Append("F;"); break;
            case JsonValueKind.Null: ev.Append("Z;"); break;
            case JsonValueKind.Number:
                ev.Append(Number(e.GetRawText(),
                    () => { var ok = e.TryGetDecimal(out var v); return (ok, v); },
                    () => { var ok = e.TryGetDouble(out var v); return (ok, v); },
                    () => { var ok = e.TryGetSingle(out var v); return (ok, v); },
                    () => { var ok = e.TryGetInt64(out var v); return (ok, v); },
                    () => { var ok = e.TryGetUInt64(out var v); return (ok, v); },
                    () => { var ok = e.TryGetInt32(out var v); return (ok, v); })).Append(';');
                break;
        }
    }
}
