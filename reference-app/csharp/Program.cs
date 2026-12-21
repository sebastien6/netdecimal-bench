// The truth: the invoice scenario on System.Decimal and Newtonsoft.Json default settings. The other services must answer byte for byte the same.
using Newtonsoft.Json;

var app = WebApplication.CreateBuilder(args).Build();

app.MapPost("/invoice", async (HttpContext http) =>
{
    using var reader = new StreamReader(http.Request.Body);
    var body = await reader.ReadToEndAsync();
    http.Response.ContentType = "application/json";
    try
    {
        var request = JsonConvert.DeserializeObject<Request>(body);
        var lines = new List<object>();
        decimal subtotal = 0, tax = 0, total = 0, taxOnce = 0;
        foreach (var l in request.Lines)
        {
            var net = l.Qty * l.UnitPrice;
            var discount = net * l.DiscountPct / 100;
            var taxable = net - discount;
            var lineTax = Math.Round(taxable * l.TaxPct / 100, 2);
            var lineTotal = taxable + lineTax;
            lines.Add(new { net, discount, taxable, tax = lineTax, total = lineTotal });
            subtotal += taxable;
            tax += lineTax;
            total += lineTotal;
            taxOnce += taxable * l.TaxPct / 100;
        }
        await http.Response.WriteAsync(JsonConvert.SerializeObject(new { lines, subtotal, tax, taxRoundedOnce = Math.Round(taxOnce, 2), total }));
    }
    catch (OverflowException)
    {
        http.Response.StatusCode = 400;
        await http.Response.WriteAsync("{\"error\":\"overflow\"}");
    }
});

app.Run();

class Request { public List<Line> Lines { get; set; } }
class Line { public decimal Qty { get; set; } public decimal UnitPrice { get; set; } public decimal DiscountPct { get; set; } public decimal TaxPct { get; set; } }
