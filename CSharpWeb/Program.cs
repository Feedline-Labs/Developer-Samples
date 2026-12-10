using FeedlineLinkWeb;

// A small website that links a visitor's Feedline Labs account, then shows the repeaters around
// a city with their live status, called with that visitor's own key. Everything is in
// LinkSampleEndpoints.cs; settings are in linksample.json.
var builder = WebApplication.CreateBuilder(args);
builder.AddLinkSample();

var app = builder.Build();
app.MapLinkSample("");
app.Run();
