// Reader oracle for Newtonsoft.Json. Reads one line per case: [option set, base64 of the input bytes, category] and writes one answer per line:
//   OK:<base64 of the events>
//   ERR:<exception type>@<line>,<position>:<base64 of the events read before the failure>
// Events (separated by ';' in the text that is base64 encoded):  { } [ ]   P<hex utf16 of the name>   S<hex utf16 of the string>   T F Z U (true false null undefined)
//   I<integer>  (long or BigInteger)   F<double bits hex>   D<decimal>   C<hex utf16 of the comment>   K<name> k (constructor start and end)
// Option sets (JsonTextReader unless said; the input bytes become a string with Encoding.UTF8, which replaces invalid bytes with U+FFFD and keeps a byte order mark as U+FEFF):
//   default   DateParseHandling.None, everything else the defaults (FloatParseHandling.Double, MaxDepth 64, comments and single quotes accepted)
//   decimal   FloatParseHandling.Decimal
//   deep      MaxDepth = null
//   stream    a StreamReader over the bytes (detects and drops a byte order mark; UTF-16 and UTF-32 marks are honoured)
//   jtoken    JsonConvert.DeserializeObject<JToken> (what a caller that wants a tree uses): repeated names replaced, trailing content refused; the tree is walked
using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

internal static class Program
{
    private static void Main()
    {
        var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false), 1 << 16) { NewLine = "\n" };
        string line;
        while ((line = Console.In.ReadLine()) != null)
        {
            var events = new StringBuilder();
            string answer;
            try
            {
                var input = JArray.Parse(line);
                answer = Run((string)input[0], Convert.FromBase64String((string)input[1]), events);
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
            if (set == "jtoken") ReadTree(bytes, events);
            else ReadTokens(set, bytes, events);
            return "OK:" + Convert.ToBase64String(Encoding.UTF8.GetBytes(events.ToString()));
        }
        catch (JsonReaderException e)
        {
            return "ERR:" + e.GetType().Name + "@" + e.LineNumber + "," + e.LinePosition + ":" + Convert.ToBase64String(Encoding.UTF8.GetBytes(events.ToString()));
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

    private static string Value(JsonToken type, object value)
    {
        switch (type)
        {
            case JsonToken.Integer: return "I" + Convert.ToString(value, CultureInfo.InvariantCulture);
            case JsonToken.Float:
                if (value is double d) return "F" + BitConverter.DoubleToInt64Bits(d).ToString("x16", CultureInfo.InvariantCulture);
                return "D" + Convert.ToString(value, CultureInfo.InvariantCulture);
            case JsonToken.String: return "S" + Hex16((string)value);
            case JsonToken.PropertyName: return "P" + Hex16((string)value);
            case JsonToken.Comment: return "C" + Hex16((string)value);
            case JsonToken.Boolean: return (bool)value ? "T" : "F";
            case JsonToken.Null: return "Z";
            case JsonToken.Undefined: return "U";
            case JsonToken.StartObject: return "{";
            case JsonToken.EndObject: return "}";
            case JsonToken.StartArray: return "[";
            case JsonToken.EndArray: return "]";
            case JsonToken.StartConstructor: return "K" + Hex16((string)value);
            case JsonToken.EndConstructor: return "k";
            default: return "?" + type + ":" + Convert.ToString(value, CultureInfo.InvariantCulture);
        }
    }

    private static void ReadTokens(string set, byte[] bytes, StringBuilder ev)
    {
        TextReader text = set == "stream" ? (TextReader)new StreamReader(new MemoryStream(bytes), Encoding.UTF8, true) : new StringReader(Encoding.UTF8.GetString(bytes));
        using (var reader = new JsonTextReader(text))
        {
            reader.DateParseHandling = DateParseHandling.None;
            switch (set)
            {
                case "default": case "stream": break;
                case "decimal": reader.FloatParseHandling = FloatParseHandling.Decimal; break;
                case "deep": reader.MaxDepth = null; break;
                default: throw new ArgumentException("unknown option set " + set);
            }
            while (reader.Read()) ev.Append(Value(reader.TokenType, reader.Value)).Append(';');
        }
    }

    private static void ReadTree(byte[] bytes, StringBuilder ev)
    {
        var settings = new JsonSerializerSettings { DateParseHandling = DateParseHandling.None };
        var token = JsonConvert.DeserializeObject<JToken>(Encoding.UTF8.GetString(bytes), settings);
        if (token == null) { ev.Append("null-token;"); return; }
        Walk(token, ev);
    }

    private static void Walk(JToken t, StringBuilder ev)
    {
        switch (t.Type)
        {
            case JTokenType.Object:
                ev.Append("{;");
                foreach (var p in ((JObject)t).Properties()) { ev.Append("P").Append(Hex16(p.Name)).Append(';'); Walk(p.Value, ev); }
                ev.Append("};");
                break;
            case JTokenType.Array:
                ev.Append("[;");
                foreach (var c in t) Walk(c, ev);
                ev.Append("];");
                break;
            case JTokenType.Constructor:
                ev.Append("K").Append(Hex16(((JConstructor)t).Name)).Append(";");
                foreach (var c in t) Walk(c, ev);
                ev.Append("k;");
                break;
            case JTokenType.Comment: ev.Append("C").Append(Hex16((string)((JValue)t).Value)).Append(';'); break;
            case JTokenType.Integer: ev.Append("I").Append(Convert.ToString(((JValue)t).Value, CultureInfo.InvariantCulture)).Append(';'); break;
            case JTokenType.Float:
                var v = ((JValue)t).Value;
                ev.Append(v is double d ? "F" + BitConverter.DoubleToInt64Bits(d).ToString("x16", CultureInfo.InvariantCulture) : "D" + Convert.ToString(v, CultureInfo.InvariantCulture)).Append(';');
                break;
            case JTokenType.String: ev.Append("S").Append(Hex16((string)((JValue)t).Value)).Append(';'); break;
            case JTokenType.Boolean: ev.Append((bool)((JValue)t).Value ? "T;" : "F;"); break;
            case JTokenType.Null: ev.Append("Z;"); break;
            case JTokenType.Undefined: ev.Append("U;"); break;
            default: ev.Append("?").Append(t.Type).Append(';'); break;
        }
    }
}
