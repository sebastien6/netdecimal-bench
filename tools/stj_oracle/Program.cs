// Writer oracle for System.Text.Json. Reads one line per case: [option set, tagged tree, category] (the trees of gen_extreme.py and tools/wire_oracle/gen.py) and writes,
// per line, "OK:" and the base64 of what JsonSerializer.Serialize returns for the object graph, "ERR:" and the type of the exception thrown by the serializer (messages
// differ between versions and are not part of the contract), "UNSUPPORTED" when the runtime lacks the option or the type, or "BUILD:" and the exception type when the
// object graph itself could not be built (a bug of the case generator, never an answer of System.Text.Json).
// The object graph is what an application builds: Dictionary<string, object>, List<object>, long, BigInteger, double, float, decimal, string, DateTime,
// DateTimeOffset, DateOnly, bool, null.
//
// Option sets: default; relaxed (UnsafeRelaxedJsonEscaping); string (JsonNumberHandling.WriteAsString, .NET 5+); relaxed+string; indented (WriteIndented);
// ignorenull (IgnoreNullValues); camelkeys (DictionaryKeyPolicy = CamelCase); ranges-all (JavaScriptEncoder.Create(UnicodeRanges.All)).
// Members that a runtime lacks are reached by reflection so that one build (netcoreapp3.1) runs everywhere.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Reflection;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Unicode;
using System.Text.Json;

internal static class Program
{
    private static readonly Dictionary<string, JsonSerializerOptions> Sets = new Dictionary<string, JsonSerializerOptions>();

    private static JsonSerializerOptions Make(string name)
    {
        var o = new JsonSerializerOptions();
        switch (name)
        {
            case "default": break;
            case "relaxed": o.Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping; break;
            case "relaxed+string": o.Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping; return SetEnum(o, "NumberHandling", 2);
            case "string": return SetEnum(o, "NumberHandling", 2); // JsonNumberHandling.WriteAsString (Strict = 0, AllowReadingFromString = 1, WriteAsString = 2)
            case "indented": o.WriteIndented = true; break;
            case "ignorenull": return SetEnum(o, "IgnoreNullValues", true);
            case "camelkeys": o.DictionaryKeyPolicy = JsonNamingPolicy.CamelCase; break;
            case "ranges-all": o.Encoder = JavaScriptEncoder.Create(UnicodeRanges.All); break;
            default: throw new ArgumentException("unknown option set " + name);
        }
        return o;
    }

    private static JsonSerializerOptions SetEnum(JsonSerializerOptions o, string property, object value)
    {
        var p = typeof(JsonSerializerOptions).GetProperty(property);
        if (p == null) return null;
        p.SetValue(o, value is int ? Enum.ToObject(p.PropertyType, (int)value) : value);
        return o;
    }

    // the trees of the depth cases are deeper than the default limit of 64 of the parser that reads them
    private static readonly JsonDocumentOptions InputOptions = new JsonDocumentOptions { MaxDepth = 100000 };
    private static readonly string[] Names = { "default", "relaxed", "string", "relaxed+string", "indented", "ignorenull", "camelkeys", "ranges-all" };
    private static readonly Type DateOnlyType = Type.GetType("System.DateOnly");

    private static void Main()
    {
        foreach (var name in Names) Sets[name] = Make(name);
        var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false), 1 << 16) { NewLine = "\n" };
        string line;
        while ((line = Console.In.ReadLine()) != null)
        {
            string answer;
            try
            {
                using (var doc = JsonDocument.Parse(line, InputOptions))
                {
                    var root = doc.RootElement;
                    var options = Sets[root[0].GetString()];
                    object graph = null;
                    string buildFailure = null;
                    try { graph = Build(root[1]); }
                    catch (NotSupportedException) { buildFailure = "UNSUPPORTED"; }
                    catch (Exception e) { buildFailure = "BUILD:" + e.GetType().Name; }
                    if (buildFailure != null) answer = buildFailure;
                    else if (options == null) answer = "UNSUPPORTED";
                    else
                    {
                        try
                        {
                            var text = JsonSerializer.Serialize(graph, typeof(object), options);
                            answer = "OK:" + Convert.ToBase64String(Encoding.UTF8.GetBytes(text));
                        }
                        catch (Exception e) { answer = "ERR:" + e.GetType().Name; }
                    }
                }
            }
            catch (Exception e)
            {
                answer = "BUILD:input:" + e.GetType().Name;
            }
            stdout.WriteLine(answer);
        }
        stdout.Flush();
    }

    private static string Utf16(JsonElement units)
    {
        var sb = new StringBuilder();
        foreach (var u in units.EnumerateArray()) sb.Append((char)u.GetInt32());
        return sb.ToString();
    }

    private static object Build(JsonElement t)
    {
        switch (t[0].GetString())
        {
            case "n": return null;
            case "b": return t[1].GetBoolean();
            case "i":
                var i = BigInteger.Parse(t[1].GetString(), CultureInfo.InvariantCulture);
                return i >= long.MinValue && i <= long.MaxValue ? (object)(long)i : i;
            case "f": return BitConverter.Int64BitsToDouble(unchecked((long)Convert.ToUInt64(t[1].GetString(), 16)));
            case "g": return BitConverter.ToSingle(BitConverter.GetBytes(Convert.ToUInt32(t[1].GetString(), 16)), 0);
            case "d": return decimal.Parse(t[1].GetString(), NumberStyles.Number, CultureInfo.InvariantCulture);
            case "s": return Utf16(t[1]);
            case "day": return new DateTime(t[1].GetInt32(), t[2].GetInt32(), t[3].GetInt32());
            case "do":
                if (DateOnlyType == null) throw new NotSupportedException();
                return Activator.CreateInstance(DateOnlyType, t[1].GetInt32(), t[2].GetInt32(), t[3].GetInt32());
            case "to": // DateTimeOffset, offset 0 included: year, month, day, hour, minute, second, ticks, offset in minutes
                return new DateTimeOffset(new DateTime(t[1].GetInt32(), t[2].GetInt32(), t[3].GetInt32(), t[4].GetInt32(), t[5].GetInt32(), t[6].GetInt32()).AddTicks(t[7].GetInt64()),
                    TimeSpan.FromMinutes(t[8].GetInt32()));
            case "t": // year, month, day, hour, minute, second, ticks, offset in minutes or null
                var when = new DateTime(t[1].GetInt32(), t[2].GetInt32(), t[3].GetInt32(), t[4].GetInt32(), t[5].GetInt32(), t[6].GetInt32()).AddTicks(t[7].GetInt64());
                if (t[8].ValueKind == JsonValueKind.Null) return when;
                var offset = t[8].GetInt32();
                if (offset == 0) return DateTime.SpecifyKind(when, DateTimeKind.Utc);
                return new DateTimeOffset(when, TimeSpan.FromMinutes(offset));
            case "a": return t[1].EnumerateArray().Select(Build).ToList();
            case "o":
                var map = new Dictionary<string, object>();
                foreach (var pair in t[1].EnumerateArray()) map[Utf16(pair[0])] = Build(pair[1]);
                return map;
            default: throw new ArgumentException("unknown tag");
        }
    }
}
