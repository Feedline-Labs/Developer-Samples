using System.Reflection;

namespace FeedlineLinkWeb;

/// <summary>
/// The sample, ready to add to any ASP.NET app: its settings, its services, its page and its six
/// calls. This sample's own Program.cs maps it at "/"; the Feedline Labs developer site maps the
/// very same code at "/link-sample", so the live demo and the download never differ.
/// The browser talks only to these calls; they talk to Feedline Labs. Keys and device codes never
/// reach the browser.
/// </summary>
public static class LinkSampleEndpoints
{
    /// <summary>Settings come from linksample.json next to the app (no secrets in it: public ids and cities).</summary>
    public static WebApplicationBuilder AddLinkSample(this WebApplicationBuilder builder)
    {
        builder.Configuration.AddJsonFile(Path.Combine(AppContext.BaseDirectory, "linksample.json"));
        var settings = builder.Configuration.GetSection("LinkSample").Get<FeedlineSettings>()!;
        builder.Services.AddSingleton(settings);
        builder.Services.AddHttpClient<FeedlineLink>(c => c.BaseAddress = new Uri(settings.ApiBase));
        builder.Services.AddSingleton<UserKeyStore>();
        return builder;
    }

    public static void MapLinkSample(this IEndpointRouteBuilder app, string prefix)
    {
        // The session cookie goes only to the sample's own page and calls, not the rest of the site.
        app.ServiceProvider.GetRequiredService<UserKeyStore>().CookiePath = prefix + "/";

        // The page uses relative links, so it works under any prefix, but only when opened with the
        // trailing slash. Routing treats "/link-sample" and "/link-sample/" alike, so one route does both:
        // without the slash it redirects (relatively, so it also works behind the host's rewrite).
        app.MapGet(prefix + "/", (HttpContext http) => http.Request.Path.Value!.EndsWith('/')
            ? Results.Stream(Page(), "text/html")
            : Results.Redirect(prefix.TrimStart('/') + "/")).ExcludeFromDescription();

        var api = app.MapGroup(prefix + "/api").ExcludeFromDescription();

        // Is this visitor linked, as whom and with which app? Plus the cities they can pick.
        api.MapGet("/state", async (HttpContext http, FeedlineSettings settings, UserKeyStore store, FeedlineLink link) =>
        {
            var visitor = store.For(http);
            var cities = settings.Cities.Select(c => c.Name);
            if (visitor.ApiKey is null)
                return Results.Ok(new { linked = false, cities });

            if (visitor.UserName is null && await link.Me(visitor.ApiKey) is { } userName)
                store.Named(visitor, userName);

            if (visitor.UserName is null && !visitor.JustLinked)
            {
                store.Forget(visitor); // disconnected on Feedline Labs, or revoked
                return Results.Ok(new { linked = false, disconnected = true, cities });
            }
            return Results.Ok(new { linked = true, userName = visitor.UserName, mode = visitor.Mode.ToString(), cities });
        });

        // Start linking with the automatic or the manual application.
        api.MapPost("/link/{mode}", async (LinkMode mode, HttpContext http, UserKeyStore store, FeedlineLink link) =>
        {
            if (await link.Start(mode) is not { } started)
                return Results.Problem(statusCode: 400, detail:
                    $"Feedline Labs didn't accept the {mode} app. Check its publicId in linksample.json, and that \"Let users link\" is on for it in your Developer License.");

            var visitor = store.For(http);
            visitor.PendingDeviceCode = started.DeviceCode;
            visitor.Mode = mode;
            return Results.Ok(new
            {
                started.UserCode,
                started.VerificationUri,
                started.ExpiresIn,
                started.Interval,
                started.VerificationUriComplete // the link page with the code filled in
            });
        });

        // The browser asks every interval seconds; this server asks Feedline Labs.
        api.MapPost("/link/poll", async (HttpContext http, UserKeyStore store, FeedlineLink link) =>
        {
            var visitor = store.For(http);
            if (visitor.PendingDeviceCode is not { } deviceCode)
                return Results.Ok(new { state = "none" });

            var poll = await link.Poll(deviceCode);
            if (poll.ApiKey is { } apiKey)
            {
                store.Linked(visitor, apiKey); // a real site saves it in its database, against the user's account
                return Results.Ok(new { state = "linked" });
            }

            // authorization_pending, waiting_for_approval and slow_down keep going; the rest are final.
            if (poll.Error is not ("authorization_pending" or "waiting_for_approval" or "slow_down"))
                visitor.PendingDeviceCode = null;
            return Results.Ok(new { state = poll.Error });
        });

        // A new city: its repeaters and which are on the air, both at once.
        api.MapGet("/city/{city:int}", (int city, HttpContext http, FeedlineSettings settings, UserKeyStore store, FeedlineLink link) =>
            city < settings.Cities.Count
                ? WithUserKey(store, store.For(http), key => link.NewCity(key, settings.Cities[city]), new CityNow([], []))
                : Task.FromResult(Results.NotFound()));

        // Then every 20 seconds, only the ids of the ones on the air.
        api.MapGet("/on-the-air/{city:int}", (int city, HttpContext http, FeedlineSettings settings, UserKeyStore store, FeedlineLink link) =>
            city < settings.Cities.Count
                ? WithUserKey(store, store.For(http), key => link.ActiveIds(key, settings.Cities[city]), new List<int>())
                : Task.FromResult(Results.NotFound()));

        // Forget the key here. To end it on Feedline Labs too, the user disconnects under Connected apps.
        api.MapPost("/unlink", (HttpContext http, UserKeyStore store) =>
        {
            store.Forget(store.For(http));
            return Results.Ok();
        });
    }

    /// <summary>
    /// A call made with the visitor's own key. A 401 means they disconnected this app on Feedline
    /// Labs, except in the first seconds after linking, while their new key is still on its way:
    /// then the answer is empty.
    /// </summary>
    private static async Task<IResult> WithUserKey<T>(UserKeyStore store, Visitor visitor, Func<string, Task<T?>> call, T empty) where T : class
    {
        if (visitor.ApiKey is null)
            return Results.Ok(new { linked = false });

        if (await call(visitor.ApiKey) is { } data)
            return Results.Ok(new { linked = true, data });

        if (visitor.JustLinked)
            return Results.Ok(new { linked = true, data = empty });

        store.Forget(visitor);
        return Results.Ok(new { linked = false, disconnected = true });
    }

    /// <summary>wwwroot/index.html, built into the app so the developer site needs no copy of it.</summary>
    private static Stream Page() =>
        Assembly.GetExecutingAssembly().GetManifestResourceStream("LinkSample.index.html")!;
}
