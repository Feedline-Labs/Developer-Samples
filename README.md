# Feedline Labs Developer Samples

Complete sample apps for the [Feedline Labs Developer API](https://developer.feedlinelabs.com):
link a user's Feedline Labs account, then show the repeaters around a city with their live
status from the AirPulse network, called with **that user's own key**.

Both samples are **Joe's Shack**, a pretend app standing in for yours.

| Sample | What it is | Run it |
| --- | --- | --- |
| [CSharpWeb](CSharpWeb) | A website (C#, ASP.NET, .NET 8). Keys stay on the server; the browser only holds a session cookie | Open `FeedlineLinkWeb.csproj` in Visual Studio and press F5, or `dotnet run` |
| [PythonDesktop](PythonDesktop) | A desktop app (Python, Tk). The key goes into the system's secure store | `pip install -r requirements.txt`, then `python app.py` |

**Try the website sample live:** [developer.feedlinelabs.com/link-sample](https://developer.feedlinelabs.com/link-sample/)

## How linking works

Your app never asks for a password or a key. It shows the user a short code; they approve your
app on Feedline Labs; your app gets their own key. Three calls:

1. `POST /v1/link` (no key) gives a code to show the user
2. `POST /v1/link/token` (no key), polled until the user approves, gives their key, once
3. `GET /v1/me`, with their key, says who they are

Both samples show both kinds of approval: an app that lets users in automatically, and one
where the developer (Joe) approves each user. The full guide is at
[developer.feedlinelabs.com/link.html](https://developer.feedlinelabs.com/link.html).

## Use your own apps

The samples come set up with two apps on Feedline Labs, Joe's Shack (Automatic) and Joe's Shack
(Manual), so they run straight away.
To try it with yours, create two applications in your Developer License on
[Feedline Labs](https://next.feedlinelabs.com), one approving users automatically and one by hand,
turn on **Let users link** for both, and put their public ids in the sample's settings
(`CSharpWeb/linksample.json` or `PythonDesktop/settings.json`). A public id is not a secret.

## Keep keys out of your code

User keys are never written into source code, a repository, a web page or a plain settings file.
The website sample keeps them on its server (in `App_Data`, which is in `.gitignore`); the desktop
sample keeps them in Windows Credential Manager, the macOS Keychain or the Linux Secret Service.

Data from [Feedline Labs](https://feedlinelabs.com). MIT License.
