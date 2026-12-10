using System.Net;
using System.Net.Http.Json;

namespace FeedlineLinkWeb;

/// <summary>Which of the sample's two applications to link with.</summary>
public enum LinkMode
{
    Undefined = 0,
    Automatic = 1, // the app lets users in at once
    Manual = 2     // the developer approves each user in the Developer License dialog
}

public sealed record City(string Name, decimal Latitude, decimal Longitude);

/// <summary>The sample's settings (appsettings.json, section "Feedline").</summary>
public sealed class FeedlineSettings
{
    public string ApiBase { get; set; } = "https://developer.feedlinelabs.com/";
    public string AutomaticPublicId { get; set; } = "";
    public string ManualPublicId { get; set; } = "";

    /// <summary>The areas a visitor can pick; the first one shows first.</summary>
    public List<City> Cities { get; set; } = [];

    public string PublicId(LinkMode mode) => mode == LinkMode.Manual ? ManualPublicId : AutomaticPublicId;
}

public sealed record LinkStarted(string DeviceCode, string UserCode, string VerificationUri, string VerificationUriComplete, int ExpiresIn, int Interval);

/// <summary>One poll: the user's key once approved, otherwise the error code (authorization_pending and so on).</summary>
public sealed record LinkPoll(string? ApiKey, string? Error);

/// <summary>A repeater near the city, from the list loaded once.</summary>
public sealed record NearbyRepeater(int Id, string? Callsign, decimal? OutputFrequency, decimal? Offset, string? OffsetSign,
    decimal? CtcssTx, int? DtcsTx, decimal DistanceMiles, string NearestCity, DateTime? LastActiveUtc);

/// <summary>A repeater active right now, from the live status polled every 20 seconds.</summary>
public sealed record ActiveRepeater(int Id, bool HasActiveRF, bool HasActiveNet, bool HasOnlineUsers, DateTime? LastActiveUtc);

/// <summary>
/// The whole Feedline Labs link flow in one place: start, poll, who is it, and the calls made
/// with the user's key. The two link calls take no key; the others send the user's key.
/// </summary>
public sealed class FeedlineLink(HttpClient http, FeedlineSettings settings)
{
    /// <summary>POST /v1/link. Null when Feedline doesn't know the app or it doesn't let users link.</summary>
    public async Task<LinkStarted?> Start(LinkMode mode)
    {
        var res = await http.PostAsJsonAsync("v1/link", new { publicId = settings.PublicId(mode) });
        return res.IsSuccessStatusCode ? await res.Content.ReadFromJsonAsync<LinkStarted>() : null;
    }

    /// <summary>POST /v1/link/token. A 429 means we polled too fast, the same as slow_down.</summary>
    public async Task<LinkPoll> Poll(string deviceCode)
    {
        var res = await http.PostAsJsonAsync("v1/link/token", new { deviceCode });
        if (res.IsSuccessStatusCode)
            return new((await res.Content.ReadFromJsonAsync<TokenBody>())!.ApiKey, null);
        if (res.StatusCode == HttpStatusCode.TooManyRequests)
            return new(null, "slow_down");
        return new(null, (await res.Content.ReadFromJsonAsync<ErrorBody>())!.Error);
    }

    /// <summary>GET /v1/me: the username (the callsign, for hams). Null when the key no longer works.</summary>
    public async Task<string?> Me(string apiKey) =>
        (await Get<MeBody>("v1/me", apiKey))?.UserName;

    /// <summary>The repeaters within 25 miles of the city, nearest first. Changes slowly: load once.</summary>
    public Task<List<NearbyRepeater>?> Repeaters(string apiKey, City city) =>
        Get<List<NearbyRepeater>>(FormattableString.Invariant(
            $"v1/radio/full/repeaters-verbose/{city.Latitude}/{city.Longitude}?rangeMiles=25&count=50"), apiKey);

    /// <summary>The repeaters active near the city right now. Live: poll every 20 seconds at most.</summary>
    public Task<List<ActiveRepeater>?> OnTheAir(string apiKey, City city) =>
        Get<List<ActiveRepeater>>(FormattableString.Invariant(
            $"v1/radio/full/active-repeaters/{city.Latitude}/{city.Longitude}?rangeMiles=25&lookbackMinutes=5"), apiKey);

    /// <summary>
    /// A call with a user's key. 401 = the user disconnected the app on Feedline Labs (or the
    /// developer revoked them), so the app should forget the key and offer to link again.
    /// A key that was just issued can also get 401 for up to 15 seconds.
    /// </summary>
    private async Task<T?> Get<T>(string path, string apiKey) where T : class
    {
        using var req = new HttpRequestMessage(HttpMethod.Get, path);
        req.Headers.Add("X-Api-Key", apiKey);
        var res = await http.SendAsync(req);
        if (res.StatusCode == HttpStatusCode.Unauthorized)
            return null;
        res.EnsureSuccessStatusCode();
        return await res.Content.ReadFromJsonAsync<T>();
    }

    private sealed record TokenBody(string ApiKey);
    private sealed record ErrorBody(string Error, string? ErrorDescription);
    private sealed record MeBody(string UserName);
}
