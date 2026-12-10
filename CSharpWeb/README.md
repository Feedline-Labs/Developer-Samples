# Feedline Labs link sample: a website (C#)

A small ASP.NET website where a visitor links their Feedline Labs account, then watches the
repeaters around a city go live, called with **their own key**. It runs the whole flow against the live
Feedline Labs Developer API.

The sample is **Joe's Shack**, a pretend app standing in for yours. Rename it, restyle it, and keep the parts that link.

## Run it

Open `FeedlineLinkWeb.csproj` in Visual Studio and press F5, or run `dotnet run` (needs the
.NET 8 SDK). Your browser opens the sample at https://localhost:5081.

It comes set up with two apps on Feedline Labs, **Joe's Shack (Automatic)** and **Joe's Shack
(Manual)**, so it works straight away. With the manual one, you wait until Feedline Labs approves you.

Optional: change the `Cities` list in `linksample.json`. Visitors pick from it, and the first one
shows first.

## Use your own apps

To see the developer side too (approving users, their usage), point the sample at your own apps:

1. In your Feedline Labs **Developer License**, create two applications:
   - one with users approved **Automatically**
   - one with users approved **Manually** (you approve each user under its Users tab)

   Turn on **Let users link** for both, tick **Repeaters** and **Live activity**, and save.
2. Put the two apps' public ids (`app_…`) in `linksample.json`, under `AutomaticPublicId` and `ManualPublicId`.
   A public id is not a secret. Linking needs no key.

## What happens

1. Pick **Automatic** or **Manual**. The server asks Feedline Labs for a code (`POST /v1/link`).
2. The page shows the code and an **Approve on Feedline Labs** button, which opens
   next.feedlinelabs.com/link in a new tab with the code filled in. Signed in, you approve.
3. Meanwhile the page asks this server every few seconds, and the server polls Feedline Labs
   (`POST /v1/link/token`). With the manual app you'll see "Joe has to approve you"
   until you approve yourself in the Developer License dialog.
4. Once approved, the server gets your key, once. It asks who you are (`GET /v1/me`). For
   the city you pick it makes two calls at the same time: the repeater list
   (`/v1/radio/full/repeaters-verbose`) and the ids of the ones on the air
   (`/v1/radio/active-repeater-ids`). Then every 20 seconds it asks for the ids only, never the
   list again. All with your key.

Every answer the poll can give is handled: `authorization_pending`, `waiting_for_approval`,
`slow_down`, `access_denied`, `expired_token` and `invalid_grant`. If you disconnect the app on
Feedline Labs (Connected apps), the key stops working within 15 seconds and the page offers to
link again.

## Storing user keys: required

- Keys and device codes stay on **your server**. This sample saves linked visitors to
  `App_Data/visitors.json` (`UserKeyStore.cs`), so a returning visitor is recognized and doesn't
  link again; a real site keeps the key in its database, against its own user accounts.
  `App_Data` is in `.gitignore`: never commit saved keys.
- The browser only ever holds a random session id, in a cookie set `HttpOnly`, `Secure` and
  `SameSite=Lax`.
- Never send a user's key to the browser.

## The files

| File | What it does |
| --- | --- |
| `Program.cs` | Starts the app |
| `LinkSampleEndpoints.cs` | The page and its six calls to this server, ready to add to any ASP.NET app |
| `FeedlineLink.cs` | Start, poll, who is it, and one call with the user's key: the whole flow in one place |
| `UserKeyStore.cs` | Where user keys live (swap for your database) |
| `wwwroot/index.html` | The page |
| `linksample.json` | Your two apps' public ids and the cities to pick from |

Data from [Feedline Labs](https://developer.feedlinelabs.com).
