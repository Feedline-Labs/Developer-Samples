using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text.Json;

namespace FeedlineLinkWeb;

/// <summary>One browser's visit.</summary>
public sealed class Visitor
{
    /// <summary>The device code of a link in progress. It stays here on the server, never in the browser.</summary>
    public string? PendingDeviceCode { get; set; }

    /// <summary>The app being linked, then the app the key belongs to.</summary>
    public LinkMode Mode { get; set; }
    public string? ApiKey { get; set; }
    public string? UserName { get; set; }
    public DateTime LinkedUtc { get; set; }

    /// <summary>A brand-new key can get 401 for up to 15 seconds while Feedline's cache catches up.</summary>
    public bool JustLinked => DateTime.UtcNow - LinkedUtc < TimeSpan.FromSeconds(20);
}

/// <summary>
/// Where user keys live, so a visitor who comes back is recognized and doesn't link again.
/// The browser only ever holds a random session id, in an HttpOnly, Secure, SameSite=Lax cookie
/// that lasts 30 days; the key stays here. This sample saves linked visitors to
/// App_Data/visitors.json; a real site keeps the key in its database, against its own user accounts.
/// </summary>
public sealed class UserKeyStore
{
    private const string Cookie = "feedline_sample_session";
    private static readonly TimeSpan CookieLife = TimeSpan.FromDays(30);

    private readonly string _file;
    private readonly ConcurrentDictionary<string, Visitor> _visitors;
    private readonly object _saving = new();

    /// <summary>Where the cookie is sent: only to the sample's own page and calls ("/" when it is the whole site).</summary>
    public string CookiePath { get; set; } = "/";

    public UserKeyStore(IWebHostEnvironment env)
    {
        _file = Path.Combine(env.ContentRootPath, "App_Data", "visitors.json");
        _visitors = File.Exists(_file)
            ? JsonSerializer.Deserialize<ConcurrentDictionary<string, Visitor>>(File.ReadAllText(_file))!
            : new();
    }

    /// <summary>This browser's visitor, recognized by its cookie; a new one (and cookie) if it has none we know.</summary>
    public Visitor For(HttpContext http)
    {
        if (http.Request.Cookies[Cookie] is not { } id || !_visitors.ContainsKey(id))
            id = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));

        // Renewed on every visit, so a regular visitor stays recognized.
        http.Response.Cookies.Append(Cookie, id, new CookieOptions
        {
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.Lax,
            Path = CookiePath,
            MaxAge = CookieLife
        });
        return _visitors.GetOrAdd(id, _ => new Visitor());
    }

    /// <summary>The visitor is linked: keep their key, and save it so they're recognized next time.</summary>
    public void Linked(Visitor visitor, string apiKey)
    {
        visitor.PendingDeviceCode = null;
        visitor.ApiKey = apiKey;
        visitor.UserName = null;
        visitor.LinkedUtc = DateTime.UtcNow;
        Save();
    }

    /// <summary>The visitor unlinked here, or disconnected the app on Feedline Labs.</summary>
    public void Forget(Visitor visitor)
    {
        visitor.ApiKey = null;
        visitor.UserName = null;
        Save();
    }

    /// <summary>Who the visitor is, once we've asked Feedline Labs.</summary>
    public void Named(Visitor visitor, string userName)
    {
        visitor.UserName = userName;
        Save();
    }

    // Only linked visitors are worth keeping.
    private void Save()
    {
        lock (_saving)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_file)!);
            File.WriteAllText(_file, JsonSerializer.Serialize(_visitors.Where(v => v.Value.ApiKey is not null).ToDictionary()));
        }
    }
}
