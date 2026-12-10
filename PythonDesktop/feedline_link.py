"""The whole Feedline Labs link flow in one place: start, poll, who is it, and the calls made
with the user's own key. Plus where that key is kept: the system's secure store, through keyring."""

import json
from concurrent.futures import ThreadPoolExecutor

import keyring
import keyring.errors
import requests

TIMEOUT = 15  # seconds per request

# The key lives in Windows Credential Manager, the macOS Keychain or the Linux Secret Service,
# never in a plain file.
KEYRING_SERVICE = "Feedline Link Sample"
KEYRING_NAME = "api-key"


class FeedlineLink:
    def __init__(self, settings):
        self.settings = settings
        self.api = settings["apiBase"].rstrip("/") + "/v1"
        # One session for every call: it keeps the connection open, so only the first call pays
        # for the HTTPS handshake.
        self.http = requests.Session()
        self.pool = ThreadPoolExecutor(max_workers=2)  # for the two calls of a new city, at once

    def start(self, mode):
        """POST /v1/link with the automatic or manual app (no key). None when Feedline doesn't
        know the app, or it doesn't let users link."""
        res = self.http.post(f"{self.api}/link", json={"publicId": self.settings[f"{mode}PublicId"]}, timeout=TIMEOUT)
        return res.json() if res.ok else None

    def poll(self, device_code):
        """POST /v1/link/token (no key). Returns (api_key, None) once approved, otherwise
        (None, error) such as authorization_pending. A 429 means we polled too fast: slow_down."""
        res = self.http.post(f"{self.api}/link/token", json={"deviceCode": device_code}, timeout=TIMEOUT)
        if res.ok:
            return res.json()["apiKey"], None
        if res.status_code == 429:
            return None, "slow_down"
        return None, res.json()["error"]

    def me(self, api_key):
        """GET /v1/me: the username (the callsign, for hams). None when the key no longer works."""
        body = self._get("/me", api_key)
        return body["userName"] if body else None

    def repeaters(self, api_key, city):
        """The repeaters within 25 miles of the city, nearest first. Changes slowly: load once."""
        return self._get(f"/radio/full/repeaters-verbose/{city['latitude']}/{city['longitude']}?rangeMiles=25&count=50", api_key)

    def active_ids(self, api_key, city):
        """Just the ids of the repeaters on the air near the city right now: a few numbers, not
        the list again. Live: poll every 20 seconds at most."""
        return self._get(f"/radio/active-repeater-ids/{city['latitude']}/{city['longitude']}?rangeMiles=25&count=50&lookbackMinutes=5", api_key)

    def new_city(self, api_key, city):
        """A new city: the list and the active ids at the same time, so it's one wait, not two.
        Returns (repeaters, active_ids), or None when the key no longer works."""
        repeaters = self.pool.submit(self.repeaters, api_key, city)
        active_ids = self.pool.submit(self.active_ids, api_key, city)
        both = repeaters.result(), active_ids.result()
        return both if None not in both else None

    def _get(self, path, api_key):
        """A call with the user's key. 401 = the user disconnected this app on Feedline Labs (or
        the developer revoked them): forget the key and offer to link again. A key that was just
        issued can also get 401 for up to 15 seconds."""
        res = self.http.get(self.api + path, headers={"X-Api-Key": api_key}, timeout=TIMEOUT)
        if res.status_code == 401:
            return None
        res.raise_for_status()
        return res.json()


# What's kept: the user's key and which of the two apps it belongs to.

def load_key():
    """(api_key, mode), or (None, None) when this computer isn't linked."""
    saved = keyring.get_password(KEYRING_SERVICE, KEYRING_NAME)
    if not saved:
        return None, None
    saved = json.loads(saved)
    return saved["apiKey"], saved["mode"]


def save_key(api_key, mode):
    keyring.set_password(KEYRING_SERVICE, KEYRING_NAME, json.dumps({"apiKey": api_key, "mode": mode}))


def forget_key():
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_NAME)
    except keyring.errors.PasswordDeleteError:
        pass  # nothing stored
