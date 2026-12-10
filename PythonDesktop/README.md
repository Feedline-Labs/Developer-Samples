# Feedline Labs link sample: a desktop app (Python)

A small window app, the kind a logger or a radio programmer would be. It links your Feedline
Labs account once, remembers it, and shows the repeaters around a city with their live status,
called with **your own key**.
It runs the whole flow against the live Feedline Labs Developer API.

The sample is **Joe's Shack**, a pretend app standing in for yours. Rename it, restyle it, and keep the parts that link.

## Run it

Install Python 3.8 or newer, then in this folder:

```
pip install -r requirements.txt
python app.py
```

It comes set up with two apps on Feedline Labs, **Joe's Shack (Automatic)** and **Joe's Shack
(Manual)**, so it works straight away. With the manual one, you wait until Feedline Labs approves you.

Optional: change the `cities` list in `settings.json`. You pick from it in the app, and the first
one shows first.

## Use your own apps

To see the developer side too (approving users, their usage), point the sample at your own apps:

1. In your Feedline Labs **Developer License**, create two applications:
   - one with users approved **Automatically**
   - one with users approved **Manually** (you approve each user under its Users tab)

   Turn on **Let users link** for both, tick **Repeaters** and **Live activity**, and save.
2. Put the two apps' public ids (`app_…`) in `settings.json`, under `automaticPublicId` and `manualPublicId`.
   A public id is not a secret. Linking needs no key.

## What happens

1. Pick **Automatic** or **Manual**. The app asks Feedline Labs for a code (`POST /v1/link`).
2. It shows the code, the address and a QR code. On your phone or computer you enter the code
   at next.feedlinelabs.com/link, signed in, and approve.
3. Meanwhile the app polls Feedline Labs (`POST /v1/link/token`). With the manual app you'll see
   "Joe has to approve you" until you approve yourself in the Developer License dialog.
4. Once approved, the app gets your key, once, and stores it. It asks who you are (`GET /v1/me`).
   For the city you pick it makes two calls at the same time: the repeater list
   (`/v1/radio/full/repeaters-verbose`) and the ids of the ones on the air
   (`/v1/radio/active-repeater-ids`). Then every 20 seconds it asks for the ids only, never the
   list again; the rest show when each was last heard.
5. Next time you start it, it's already linked: no code. If you disconnected it on Feedline Labs
   (Connected apps), it shows the code again.

Every answer the poll can give is handled: `authorization_pending`, `waiting_for_approval`,
`slow_down`, `access_denied`, `expired_token` and `invalid_grant`.

## Storing user keys: required

The key goes into the system's secure store through
[keyring](https://pypi.org/project/keyring/): Windows Credential Manager, the macOS Keychain or
the Linux Secret Service. Never a plain settings file.

## The files

| File | What it does |
| --- | --- |
| `app.py` | The window |
| `feedline_link.py` | Start, poll, who is it, one call with the user's key, and the key store: the whole flow in one place |
| `settings.json` | Your two apps' public ids and the cities to pick from |
| `requirements.txt` | requests, keyring, qrcode |

Data from [Feedline Labs](https://developer.feedlinelabs.com).
