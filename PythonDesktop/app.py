"""Joe's Shack, a Feedline Labs link sample. Joe's Shack is made up: it stands in for your own app.
A small desktop app that links your Feedline Labs account once,
remembers it, and shows the repeaters around a city with their live status, with your own key.

Run it: pip install -r requirements.txt, then python app.py
"""

import json
import time
import tkinter as tk
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from tkinter import ttk

import qrcode

from feedline_link import FeedlineLink, forget_key, load_key, save_key

SETTINGS = json.loads((Path(__file__).parent / "settings.json").read_text())
CITIES = SETTINGS["cities"]
LIVE_EVERY = 20       # seconds: live data, every 20 seconds at most
NEW_KEY_GRACE = 20    # seconds a brand-new key may still get 401
APP_NAME = "Joe's Shack"  # a pretend app, standing in for yours

# The look: the same colours as the website sample.
BG, CARD, BORDER = "#f4f6f9", "#ffffff", "#dde2ea"
TEXT, MUTED = "#1b2533", "#5a6677"
BLUE, BLUE_DARK = "#2366c9", "#1b54a8"
GREEN, VIOLET, VIOLET_BG = "#0f7a52", "#6d4fd6", "#f1ecff"
FONT = "Segoe UI"

link = FeedlineLink(SETTINGS)


# ---- small building blocks for the screens ---------------------------------------------

def label(parent, text="", size=10, bold=False, color=TEXT, font=None, **kw):
    return tk.Label(parent, text=text, font=font or (FONT, size, "bold" if bold else "normal"), fg=color,
                    bg=parent["bg"], justify="left", anchor="w", **kw)


def button(parent, text, command, primary=True):
    colours = dict(bg=BLUE, fg="white", activebackground=BLUE_DARK, activeforeground="white") if primary else \
              dict(bg=CARD, fg=TEXT, activebackground=BG, activeforeground=TEXT, highlightbackground="#c5ccd7")
    return tk.Button(parent, text=text, command=command, font=(FONT, 10, "bold" if primary else "normal"),
                     relief="flat", bd=0, padx=16, pady=7, cursor="hand2", **colours)


def card(parent):
    return tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)


def web_link(parent, text, url):
    """A clickable link that opens the browser."""
    lnk = label(parent, text, color=BLUE, font=(FONT, 10, "underline"), cursor="hand2")
    lnk.bind("<Button-1>", lambda _: webbrowser.open(url))
    return lnk


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("920x700")
        self.configure(bg=BG)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", font=(FONT, 10), rowheight=28, background=CARD, fieldbackground=CARD,
                        bordercolor=BORDER, borderwidth=0)
        style.configure("Treeview.Heading", font=(FONT, 9, "bold"), background=BG, foreground=MUTED, relief="flat")
        style.configure("TCombobox", padding=4)

        self.timers = []
        self.linked_at = 0.0
        self.user_name = None
        self.repeater_list = []
        self.brand()
        self.screen = tk.Frame(self, bg=BG, padx=28, pady=12)
        self.screen.pack(fill="both", expand=True)

        # Linked before? Then no code: carry on with the saved key, unless it was disconnected.
        self.api_key, self.mode = load_key()
        if self.api_key:
            self.user_name = link.me(self.api_key)
            if self.user_name:
                self.show_linked()
                return
            self.forget()
            self.show_start("Your Feedline account was disconnected from this app. Link it again any time")
            return
        self.show_start()

    # ---- helpers -------------------------------------------------------------------------

    def later(self, ms, fn):
        self.timers.append(self.after(ms, fn))

    def clear(self):
        for t in self.timers:
            self.after_cancel(t)
        self.timers = []
        for child in self.screen.winfo_children():
            child.destroy()

    def brand(self):
        """Joe's Shack across the top, and a line saying it stands in for your app."""
        top = tk.Frame(self, bg=BG, padx=28)
        top.pack(fill="x", pady=(22, 0))
        tk.Label(top, text="J", width=2, font=("Georgia", 16, "bold"), fg="#ffffff", bg="#b8452a").pack(side="left")
        label(top, APP_NAME, font=("Georgia", 18, "bold")).pack(side="left", padx=(10, 0))
        label(top, "   Radios, antennas and coax", color=MUTED).pack(side="left")
        note = tk.Frame(self, bg="#eaf1fb", padx=12, pady=8)
        note.pack(fill="x", padx=28, pady=(12, 0))
        label(note, f"{APP_NAME} is a pretend app, standing in for yours.", bold=True, color=BLUE).pack(side="left")
        label(note, " It links to Feedline Labs the same way your app will").pack(side="left")

    def heading(self, title, subtitle):
        label(self.screen, title, size=16, bold=True).pack(anchor="w")
        label(self.screen, subtitle, color=MUTED).pack(anchor="w", pady=(2, 16))

    def forget(self):
        forget_key()
        self.api_key = self.mode = self.user_name = None

    def disconnected(self):
        """A 401 on a key that isn't brand new: the user disconnected this app on Feedline Labs."""
        self.forget()
        self.show_start("Your Feedline account was disconnected from this app. Link it again any time")

    # ---- 1. not linked: pick one of the sample's two apps --------------------------------

    def show_start(self, message=""):
        self.clear()
        self.heading("Link your Feedline account", "This sample has two apps on Feedline Labs. Pick one")
        for mode, title, about in [
            ("automatic", "Automatic approval", f"{APP_NAME} lets everyone in. You're linked as soon as you approve it"),
            ("manual", "Manual approval", "Joe approves each user. You wait until he does; this finishes on its own"),
        ]:
            box = card(self.screen)
            box.pack(fill="x", pady=(0, 12))
            button(box, "Link my account", lambda m=mode: self.start_link(m)).pack(side="right", padx=(16, 0))
            label(box, title, size=11, bold=True).pack(anchor="w")
            label(box, about, color=MUTED).pack(anchor="w")
        label(self.screen, message, color=MUTED, wraplength=840).pack(anchor="w", pady=(6, 0))

    # ---- 2. linking: the code, a button that opens the link page, and a QR code ----------

    def start_link(self, mode):
        started = link.start(mode)
        if not started:
            self.show_start(f"Feedline Labs didn't accept the {mode} app. Check its publicId in settings.json, "
                            "and that \"Let users link\" is on for it in your Developer License")
            return

        self.clear()
        self.heading("Link your Feedline account", "Approve this app on Feedline Labs. The code is filled in for you")
        box = card(self.screen)
        box.pack(fill="x")
        qr = tk.Frame(box, bg=CARD)
        qr.pack(side="right", padx=(24, 0))
        draw_qr(qr, started["verificationUriComplete"]).pack()
        label(qr, "Scan with your phone", size=9, color=MUTED).pack(pady=(6, 0))

        left = tk.Frame(box, bg=CARD)
        left.pack(side="left", fill="both", expand=True)
        label(left, started["userCode"], font=("Consolas", 30, "bold")).pack(anchor="w", pady=(4, 12))
        buttons = tk.Frame(left, bg=CARD)
        buttons.pack(anchor="w")
        button(buttons, "Approve on Feedline Labs",
               lambda: webbrowser.open(started["verificationUriComplete"])).pack(side="left")
        button(buttons, "Cancel", self.show_start, primary=False).pack(side="left", padx=(10, 0))
        other = tk.Frame(left, bg=CARD)
        other.pack(anchor="w", pady=(14, 0))
        label(other, "Or go to ", color=MUTED).pack(side="left")
        address = started["verificationUri"]
        web_link(other, address.replace("https://", ""), address).pack(side="left")
        label(other, " on any device and enter the code", color=MUTED).pack(side="left")

        self.status = label(self.screen, color=MUTED, wraplength=840)
        self.status.pack(anchor="w", pady=(14, 0))
        expires_at = time.time() + started["expiresIn"]
        self.poll(mode, started["deviceCode"], started["interval"], expires_at)

    def poll(self, mode, device_code, interval, expires_at):
        """Every answer the poll can give, and what to do with it."""
        def ask():
            api_key, error = link.poll(device_code)
            minutes = max(0, round((expires_at - time.time()) / 60))
            if api_key:
                save_key(api_key, mode)  # into the system's secure store: next start needs no code
                self.api_key, self.mode, self.user_name = api_key, mode, None
                self.linked_at = time.time()
                self.show_linked()
            elif error == "authorization_pending":
                self.status["text"] = f"Waiting for you to approve… the code works for {minutes} more min"
                self.poll(mode, device_code, interval, expires_at)
            elif error == "waiting_for_approval":
                self.status["text"] = "You approved. Now Joe has to approve you. Once he does, this finishes on its own"
                self.poll(mode, device_code, interval, expires_at)
            elif error == "slow_down":
                self.poll(mode, device_code, interval + 5, expires_at)
            elif error == "access_denied":
                self.show_start("Not linked: you denied it, or your access to this app was ended")
            elif error == "expired_token":
                self.show_start("The code expired. If you were waiting for Joe, link again once he approves you")
            else:
                self.show_start("Something went wrong. Start again")
        self.later(interval * 1000, ask)

    # ---- 3. linked: the repeaters around a city, loaded once, live status every 20 s -----

    def show_linked(self):
        self.clear()
        box = card(self.screen)
        box.pack(fill="both", expand=True)

        top = tk.Frame(box, bg=CARD)
        top.pack(fill="x")
        self.linked_as = label(top, "✓ Linked", size=12, bold=True, color=GREEN)
        self.linked_as.pack(side="left")
        label(top, f"   with {APP_NAME} ({self.mode.capitalize()})", color=MUTED).pack(side="left")
        button(top, "Unlink", self.unlink, primary=False).pack(side="right")

        area = tk.Frame(box, bg=CARD)
        area.pack(fill="x", pady=(16, 10))
        label(area, "Repeaters near", size=12, bold=True).pack(side="left")
        self.city = ttk.Combobox(area, values=[c["name"] for c in CITIES], state="readonly", width=24, font=(FONT, 10))
        self.city.current(0)
        self.city.bind("<<ComboboxSelected>>", lambda _: self.load_city())
        self.city.pack(side="left", padx=10)
        label(area, "within 25 miles", color=MUTED).pack(side="left")
        self.next_update = label(area, "", bold=True)
        self.next_update.pack(side="right")
        label(area, "● On the air now, heard by AirPulse  ·  ", color=VIOLET).pack(side="right")

        columns = ("callsign", "output", "offset", "tone", "miles", "city", "status")
        self.table = ttk.Treeview(box, columns=columns, show="headings", height=12)
        for col, width in zip(columns, (90, 80, 70, 80, 60, 170, 230)):
            self.table.heading(col, text=col.upper(), anchor="w")
            self.table.column(col, width=width, anchor="w")
        self.table.tag_configure("on", background=VIOLET_BG, foreground=VIOLET)
        self.table.pack(fill="both", expand=True)

        calls = tk.Frame(box, bg=BG, padx=12, pady=8)
        calls.pack(fill="x", pady=(12, 0))
        for name, call, when in [("Repeater list", "GET /v1/radio/full/repeaters-verbose/{lat}/{lon}", "loaded once per city"),
                                 ("On the air", "GET /v1/radio/active-repeater-ids/{lat}/{lon}", "with the list, then every 20 s"),
                                 ("Who you are", "GET /v1/me", "once, after linking")]:
            row = tk.Frame(calls, bg=BG)
            row.pack(fill="x")
            label(row, name, size=9, bold=True, width=14).pack(side="left")
            label(row, call, color=BLUE, font=("Consolas", 9)).pack(side="left")
            label(row, when, size=9, color=MUTED).pack(side="right")
        self.load_city()

    def load_city(self):
        """A new city: one wait for both the list and the ids of the repeaters on the air."""
        for t in self.timers:
            self.after_cancel(t)
        self.timers = []
        city = link.new_city(self.api_key, CITIES[self.city.current()])
        if city is None:
            if time.time() - self.linked_at < NEW_KEY_GRACE:
                self.later(5000, self.load_city)  # a brand-new key, not ready yet
                return
            self.disconnected()
            return
        self.repeater_list, active_ids = city
        if not self.user_name:
            self.user_name = link.me(self.api_key)
        self.linked_as["text"] = f"✓ Linked as {self.user_name}" if self.user_name else "✓ Linked"
        self.render(set(active_ids))
        self.countdown(LIVE_EVERY)

    def live(self):
        """Every 20 seconds: only the ids, never the list again."""
        active_ids = link.active_ids(self.api_key, CITIES[self.city.current()])
        if active_ids is None:
            self.disconnected()
            return
        self.render(set(active_ids))
        self.countdown(LIVE_EVERY)

    def countdown(self, seconds):
        if seconds == 0:
            self.live()
            return
        self.next_update["text"] = f"next update in {seconds} s"
        self.later(1000, lambda: self.countdown(seconds - 1))

    def render(self, on_air):
        self.table.delete(*self.table.get_children())
        if not self.repeater_list:
            self.table.insert("", "end", values=("", "", "", "", "", "No repeaters within 25 miles", ""))
            return
        # On the air first, then by distance.
        rows = sorted(self.repeater_list, key=lambda r: (r["id"] not in on_air, r["distanceMiles"]))
        for r in rows:
            on = r["id"] in on_air
            status = "On the air" if on else heard(r.get("lastActiveUtc"))
            self.table.insert("", "end", tags=("on",) if on else (), values=(
                r["callsign"] or "", f"{r['outputFrequency']:.3f}" if r["outputFrequency"] else "",
                f"{r['offsetSign'] or ''}{r['offset']}" if r["offset"] is not None else "", tone(r),
                f"{r['distanceMiles']:.1f}", r["nearestCity"], status))

    def unlink(self):
        self.forget()
        self.show_start("Unlinked here. To end it on Feedline Labs too, disconnect the app under Connected apps")


def tone(r):
    if r["ctcssTx"] is not None:
        return f"{r['ctcssTx']:.1f}"
    return f"DCS {r['dtcsTx']:03d}" if r["dtcsTx"] is not None else ""


def heard(utc):
    """'Heard 12 min ago'. The API's times are UTC."""
    if not utc:
        return "Not heard yet"
    when = datetime.fromisoformat(utc[:19]).replace(tzinfo=timezone.utc)  # to the second, with or without Z
    minutes = (datetime.now(timezone.utc) - when).total_seconds() / 60
    if minutes < 60:
        return f"Heard {max(1, round(minutes))} min ago"
    if minutes < 1440:
        return f"Heard {round(minutes / 60)} h ago"
    return "Heard yesterday" if minutes < 2880 else f"Heard {round(minutes / 1440)} days ago"


def draw_qr(parent, text, size=150):
    """A QR code of the link address, drawn square by square (no image library needed)."""
    qr = qrcode.QRCode(border=1)
    qr.add_data(text)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    cell = size // len(matrix)
    canvas = tk.Canvas(parent, width=cell * len(matrix), height=cell * len(matrix), bg="white", highlightthickness=0)
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                canvas.create_rectangle(x * cell, y * cell, (x + 1) * cell, (y + 1) * cell, fill="#10233d", width=0)
    return canvas


if __name__ == "__main__":
    App().mainloop()
