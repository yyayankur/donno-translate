#!/usr/bin/env python3
"""
Donno Translate v4 - macOS Dark Elegant, Minimal & Translucent
Linux clipboard & selection translator (DeepL-style).

Fixes & Improvements in v4:
  - Reliable X11 clipboard + text-selection (PRIMARY) detection via xclip
    with fallback to Tkinter clipboard, plus debounced selection trigger.
  - Reliable icon click vs drag handling (no missed clicks, focus_force on expand).
  - Minimalist black circular "TR" floating icon.
  - macOS-inspired dark, sleek, slightly translucent translation panel.
  - Clean Pronunciation section: only title + phonetic pronunciation.
"""

import ctypes
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request

APP_NAME = "Donno Translate"

# macOS Dark Palette
BG_WINDOW = "#141416"
BG_SURFACE = "#1c1c1f"
BG_ELEVATED = "#252529"
BORDER_SUBTLE = "#2f2f35"
TEXT_PRIMARY = "#f5f5f7"
TEXT_SECONDARY = "#98989f"
ACCENT_BLUE = "#0a84ff"
ACCENT_GREEN = "#30d158"
ACCENT_RED = "#ff453a"
ACCENT_YELLOW = "#ffd60a"

# Minimalist Grey TR Circle Icon
ICON_SIZE = 56
ICON_BG = "#48484f"
ICON_BORDER = "#72727a"
ICON_TEXT = "#f5f5f7"

EXPANDED_W, EXPANDED_H = 440, 520
ALPHA_ICON = 0.90
ALPHA_PANEL = 0.91
AUTO_HIDE_MS = 30000


# ---------------- Translation ----------------
def translate_mymemory(text, target="id", source="en"):
    q = urllib.parse.quote(text)
    url = f"https://api.mymemory.translated.net/get?q={q}&langpair={source}|{target}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["responseData"]["translatedText"], source


def translate_google(text, target="id", source="auto"):
    try:
        q = urllib.parse.quote(text)
        url = (
            f"https://clients5.google.com/translate_a/t"
            f"?client=dict-chrome-ex&sl={source}&tl={target}&q={q}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and data and isinstance(data[0], list):
            if (
                len(data) == 1
                and len(data[0]) >= 2
                and isinstance(data[0][1], str)
                and len(data[0][1]) <= 5
            ):
                return data[0][0], data[0][1]
            translated = "".join(
                chunk[0]
                for chunk in data
                if isinstance(chunk, list) and chunk and isinstance(chunk[0], str)
            )
            detected = data[0][1] if len(data[0]) > 1 else source
            return translated, detected
    except Exception:
        pass

    if source in ("en", "id"):
        try:
            return translate_mymemory(text, target=target, source=source)
        except Exception:
            pass

    url = "https://translate.googleapis.com/translate_a/single"
    params = {"client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text}
    full_url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(full_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    translated = "".join(chunk[0] for chunk in data[0] if chunk[0])
    detected = data[2] if len(data) > 2 else source
    return translated, detected


def smart_translate(text):
    translated_id, detected = translate_google(text, target="id", source="auto")
    if detected == "id":
        translated_en, _ = translate_google(text, target="en", source="id")
        return translated_en, detected, "en"
    return translated_id, detected, "id"


# ---------------- Pronunciation (IPA only) ----------------
_ipa_cache = {}


def get_ipa(word):
    """Fetch IPA phonetic for one English word via dictionaryapi.dev."""
    w = word.lower().strip(".,!?;:'\"()")
    if not w or not w.isalpha():
        return ""
    if w in _ipa_cache:
        return _ipa_cache[w]
    try:
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(w)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        phonetic = ""
        if isinstance(data, list) and data:
            phonetics = data[0].get("phonetics", [])
            for p in phonetics:
                if p.get("text") and "-us.mp3" in (p.get("audio") or ""):
                    phonetic = p["text"]
                    break
            if not phonetic:
                for p in phonetics:
                    if p.get("text") and p.get("audio"):
                        phonetic = p["text"]
                        break
            if not phonetic:
                phonetic = data[0].get("phonetic", "") or ""
                if not phonetic:
                    for p in phonetics:
                        if p.get("text"):
                            phonetic = p["text"]
                            break
        _ipa_cache[w] = phonetic
        return phonetic
    except Exception:
        _ipa_cache[w] = ""
        return ""


_IPA_READABLE_MAP = [
    ("tʃ", "ch"), ("dʒ", "j"),
    ("aɪ", "ai"), ("aʊ", "au"), ("eɪ", "ei"), ("oʊ", "ou"), ("ɔɪ", "oi"),
    ("ɪə", "ia"), ("ɛə", "ea"), ("ʊə", "ua"), ("əʊ", "ou"),
    ("iː", "i"), ("uː", "u"), ("ɜː", "er"), ("ɑː", "a"), ("ɔː", "o"),
    ("ɚ", "er"), ("ɝ", "er"),
    ("ʃ", "sy"), ("ʒ", "zh"), ("θ", "th"), ("ð", "dh"), ("ŋ", "ng"),
    ("æ", "e"), ("ʌ", "a"), ("ə", "e"), ("ɪ", "i"), ("ɛ", "e"),
    ("ʊ", "u"), ("ɑ", "a"), ("ɔ", "o"), ("ɒ", "o"), ("ɜ", "er"),
    ("ᵻ", "i"), ("ɾ", "t"), ("ʔ", ""),
    ("j", "y"), ("ɹ", "r"), ("ɡ", "g"),
]


def _ipa_to_readable(ipa):
    """Convert IPA string into easy-to-read Latin/Indonesian phonetic spelling."""
    ipa = ipa.replace("ˈ", "").replace("ˌ", "").replace("ː", "").strip("/")
    res = []
    i = 0
    while i < len(ipa):
        matched = False
        for k, v in _IPA_READABLE_MAP:
            if ipa.startswith(k, i):
                res.append(v)
                i += len(k)
                matched = True
                break
        if not matched:
            res.append(ipa[i])
            i += 1
    return "".join(res)


def pronunciation_guide(english_text):
    """Return easy-to-read phonetic pronunciation (e.g. 'helou werld')."""
    text = (english_text or "").strip()
    if not text or not re.search(r"[A-Za-z]", text):
        return ""
    text = text[:400]

    # 1) Fast, consistent US English pronunciation via espeak-ng -> readable spelling
    if shutil.which("espeak-ng"):
        try:
            out = subprocess.check_output(
                ["espeak-ng", "-v", "en-us", "-q", "--ipa", text],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=3,
            )
            ipa = " ".join(line.strip() for line in out.splitlines() if line.strip())
            if ipa:
                return _ipa_to_readable(ipa)
        except Exception:
            pass

    # 2) Fallback via dictionaryapi.dev -> readable spelling
    words = re.findall(r"[A-Za-z']+", text)[:12]
    parts = []
    for w in words:
        ipa = get_ipa(w)
        if ipa:
            parts.append(_ipa_to_readable(ipa))
    return " ".join(parts)


def _split_tts_chunks(text, max_len=180):
    """Split text into <=max_len chunks on sentence/word boundaries for Google TTS."""
    words = text.split()
    chunks = []
    cur = []
    cur_len = 0
    for w in words:
        add_len = len(w) + (1 if cur else 0)
        if cur and cur_len + add_len > max_len:
            chunks.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += add_len
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def speak_text(text, lang="en"):
    """Speak text using Google Translate Woman Speaker first, offline TTS as fallback."""
    if not text or not text.strip():
        return False, "Nothing to speak"
    text = text.strip()[:500]

    # 1) Google Translate TTS (natural woman speaker) + mpv/ffplay/vlc/play
    player = None
    for candidate in (
        ["mpv", "--no-video", "--really-quiet"],
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
        ["vlc", "--play-and-exit", "-q"],
        ["play", "-q"],
    ):
        if shutil.which(candidate[0]):
            player = candidate
            break

    if player:
        try:
            mp3_data = bytearray()
            for chunk in _split_tts_chunks(text, max_len=180):
                q = urllib.parse.quote(chunk)
                url = f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl={lang}&q={q}"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    part = resp.read()
                if len(part) >= 100:
                    mp3_data.extend(part)
            if len(mp3_data) >= 100:
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                    f.write(mp3_data)
                    path = f.name
                try:
                    subprocess.run(
                        player + [path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=45,
                    )
                finally:
                    try:
                        os.unlink(path)
                    except Exception:
                        pass
                return True, f"Spoken with Google TTS + {player[0]}"
        except Exception:
            pass

    # 2) Offline fallback (espeak-ng / espeak / spd-say)
    for cmd, args in [
        ("espeak-ng", ["-v", "en" if lang == "en" else "id", "-s", "150"]),
        ("espeak", ["-v", "en" if lang == "en" else "id", "-s", "150"]),
    ]:
        if shutil.which(cmd):
            try:
                subprocess.run(
                    [cmd] + args + [text],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
                return True, f"Spoken with {cmd}"
            except Exception:
                pass
    if shutil.which("spd-say"):
        try:
            subprocess.run(
                ["spd-say", "-l", "en" if lang == "en" else "id", text],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            return True, "Spoken with spd-say"
        except Exception:
            pass
    return False, "Audio failed (install mpv or espeak-ng)"


# ---------------- X11 Clipboard & Selection Helper ----------------
def read_x11_selection(selection="clipboard"):
    """Read X11 clipboard or primary selection reliably."""
    if shutil.which("xclip"):
        try:
            out = subprocess.check_output(
                ["xclip", "-o", "-selection", selection],
                stderr=subprocess.DEVNULL,
                timeout=0.4,
            )
            return out.decode("utf-8", errors="replace")
        except Exception:
            return ""
    if shutil.which("xsel"):
        flag = "-b" if selection == "clipboard" else "-p"
        try:
            out = subprocess.check_output(
                ["xsel", flag, "-o"],
                stderr=subprocess.DEVNULL,
                timeout=0.4,
            )
            return out.decode("utf-8", errors="replace")
        except Exception:
            return ""
    return ""


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_NAME)
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BG_WINDOW)

        self.watching = True
        self.expanded = False
        self.keep_open = False
        self.collapse_timer = None
        self.english_text = ""
        self.english_lang = "en"
        self._translate_gen = 0
        self._expand_time = 0.0

        # Clipboard + selection tracking
        self.last_clipboard = self._safe_get_clipboard()
        self.last_primary = read_x11_selection("primary")
        self._pending_primary = ""
        self._pending_primary_ticks = 0
        self._ignore_text = ""

        # Click vs drag state
        self._press_x = 0
        self._press_y = 0
        self._drag_x = 0
        self._drag_y = 0
        self._dragged = False

        self.screen_w = root.winfo_screenwidth()
        self.screen_h = root.winfo_screenheight()

        root.bind("<Escape>", lambda e: self.collapse())
        root.bind("<Control-q>", lambda e: root.destroy())
        root.bind("<Control-Q>", lambda e: root.destroy())

        # ---------- Collapsed Minimalist Black "TR" Circle ----------
        self.pill = tk.Canvas(
            root,
            width=ICON_SIZE,
            height=ICON_SIZE,
            bg=BG_WINDOW,
            highlightthickness=0,
            cursor="hand2",
        )
        self._icon_ring = self.pill.create_oval(
            1, 1, ICON_SIZE - 1, ICON_SIZE - 1,
            fill=ICON_BG,
            outline=ICON_BORDER,
            width=1.5,
            tags="tr_icon",
        )
        self.pill.create_oval(
            4, 4, ICON_SIZE - 4, ICON_SIZE - 4,
            fill="",
            outline="#5c5c64",
            width=1,
            tags="tr_icon",
        )
        self.pill.create_text(
            ICON_SIZE // 2,
            ICON_SIZE // 2,
            text="TR",
            fill=ICON_TEXT,
            font=("Sans", 13, "bold"),
            tags="tr_icon",
        )
        self._icon_dot = self.pill.create_oval(
            ICON_SIZE - 14, ICON_SIZE - 14,
            ICON_SIZE - 6, ICON_SIZE - 6,
            fill=ACCENT_GREEN,
            outline=ICON_BG,
            width=1.5,
            tags="tr_icon",
        )
        self.pill.pack(fill="both", expand=True)

        self.pill.bind("<ButtonPress-1>", self._drag_start)
        self.pill.bind("<B1-Motion>", self._drag_move)
        self.pill.bind("<ButtonRelease-1>", self._pill_click)
        self.pill.bind("<Double-Button-1>", lambda e: self.expand())
        self.pill.bind("<Button-3>", self._pill_menu)
        self.pill.bind("<Enter>", self._on_icon_enter)
        self.pill.bind("<Leave>", self._on_icon_leave)

        # Right-click menu
        self.menu = tk.Menu(
            root,
            tearoff=0,
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=ACCENT_BLUE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
        )
        self.menu.add_command(label="Open Translator", command=self.expand)
        self.menu.add_command(label="Pause / Resume Watch", command=self.toggle_watch)
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=root.destroy)

        # ---------- Expanded macOS Dark Translucent Panel ----------
        self.card = tk.Frame(
            root,
            bg=BG_WINDOW,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
        )

        # macOS Title Bar
        header = tk.Frame(self.card, bg=BG_WINDOW, height=38)
        header.pack(fill="x", padx=14, pady=(10, 4))

        # macOS Traffic Lights (Close / Collapse / Keep Open)
        lights = tk.Frame(header, bg=BG_WINDOW)
        lights.pack(side="left")
        self._make_dot(lights, ACCENT_RED, root.destroy, "Quit")
        self._make_dot(lights, ACCENT_YELLOW, self.collapse, "Minimize")
        self._make_dot(lights, ACCENT_GREEN, self.toggle_keep_open, "Keep open")

        title_lbl = tk.Label(
            header,
            text="Donno Translate",
            bg=BG_WINDOW,
            fg=TEXT_PRIMARY,
            font=("Sans", 11, "bold"),
        )
        title_lbl.pack(side="left", padx=10)

        self.status = tk.Label(
            header,
            text="● Watching",
            bg=BG_WINDOW,
            fg=ACCENT_GREEN,
            font=("Sans", 9),
        )
        self.status.pack(side="right")

        for w in (header, title_lbl):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

        # Mode Selector Row
        row = tk.Frame(self.card, bg=BG_WINDOW)
        row.pack(fill="x", padx=14, pady=(2, 6))
        self.mode_var = tk.StringVar(value="Auto (EN ⇄ ID)")
        mode = tk.OptionMenu(
            row,
            self.mode_var,
            "Auto (EN ⇄ ID)",
            "English → Indonesian",
            "Indonesian → English",
        )
        mode.config(
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=BORDER_SUBTLE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            font=("Sans", 9),
            cursor="hand2",
        )
        mode["menu"].config(
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=ACCENT_BLUE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
        )
        mode.pack(side="left")

        self.keep_badge = tk.Label(
            row,
            text="",
            bg=BG_WINDOW,
            fg=TEXT_SECONDARY,
            font=("Sans", 8),
        )
        self.keep_badge.pack(side="right")

        # Original Text Box
        tk.Label(
            self.card,
            text="Source Text",
            bg=BG_WINDOW,
            fg=TEXT_SECONDARY,
            font=("Sans", 9),
        ).pack(anchor="w", padx=14, pady=(4, 2))
        self.original = tk.Text(
            self.card,
            height=4,
            wrap="word",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            selectbackground=ACCENT_BLUE,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=ACCENT_BLUE,
            font=("Sans", 11),
            padx=10,
            pady=8,
        )
        self.original.pack(fill="both", expand=True, padx=14)

        # Translation Box
        tk.Label(
            self.card,
            text="Translation",
            bg=BG_WINDOW,
            fg=TEXT_SECONDARY,
            font=("Sans", 9),
        ).pack(anchor="w", padx=14, pady=(10, 2))
        self.translated = tk.Text(
            self.card,
            height=4,
            wrap="word",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            selectbackground=ACCENT_BLUE,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            highlightcolor=ACCENT_BLUE,
            font=("Sans", 11),
            padx=10,
            pady=8,
        )
        self.translated.pack(fill="both", expand=True, padx=14)

        # Pronunciation Section: Title + Phonetic Only
        pron_head = tk.Frame(self.card, bg=BG_WINDOW)
        pron_head.pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(
            pron_head,
            text="Pronunciation",
            bg=BG_WINDOW,
            fg=TEXT_SECONDARY,
            font=("Sans", 9),
        ).pack(side="left")
        tk.Button(
            pron_head,
            text="🔊",
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=BORDER_SUBTLE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=8,
            pady=1,
            font=("Sans", 10),
            cursor="hand2",
            command=self.on_listen,
        ).pack(side="right")

        self.pron = tk.Text(
            self.card,
            height=2,
            wrap="word",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            selectbackground=ACCENT_BLUE,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_SUBTLE,
            font=("Sans", 10),
            padx=10,
            pady=6,
        )
        self.pron.pack(fill="x", padx=14)
        self.set_text(self.pron, "—")

        # Bottom Action Bar
        bottom = tk.Frame(self.card, bg=BG_WINDOW)
        bottom.pack(fill="x", padx=14, pady=12)

        tk.Button(
            bottom,
            text="Copy",
            bg=ACCENT_BLUE,
            fg=TEXT_PRIMARY,
            activebackground="#0070e0",
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=14,
            pady=6,
            font=("Sans", 9, "bold"),
            cursor="hand2",
            command=self.copy_translation,
        ).pack(side="left")

        self.pause_btn = tk.Button(
            bottom,
            text="Pause",
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=BORDER_SUBTLE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=12,
            pady=6,
            font=("Sans", 9),
            cursor="hand2",
            command=self.toggle_watch,
        )
        self.pause_btn.pack(side="left", padx=6)

        self.keep_btn = tk.Button(
            bottom,
            text="Pin: Off",
            bg=BG_ELEVATED,
            fg=TEXT_PRIMARY,
            activebackground=BORDER_SUBTLE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=10,
            pady=6,
            font=("Sans", 9),
            cursor="hand2",
            command=self.toggle_keep_open,
        )
        self.keep_btn.pack(side="left")

        tk.Button(
            bottom,
            text="Hide",
            bg=BG_ELEVATED,
            fg=TEXT_SECONDARY,
            activebackground=BORDER_SUBTLE,
            activeforeground=TEXT_PRIMARY,
            bd=0,
            padx=10,
            pady=6,
            font=("Sans", 9),
            cursor="hand2",
            command=self.collapse,
        ).pack(side="right")

        self.collapse()
        root.bind("<FocusOut>", self._on_focus_out)
        self.root.after(300, self.check_clipboard)
        self.root.after(2000, self.keep_on_top)

    def _make_dot(self, parent, color, cmd, _tip):
        dot = tk.Canvas(
            parent,
            width=13,
            height=13,
            bg=BG_WINDOW,
            highlightthickness=0,
            cursor="hand2",
        )
        dot.create_oval(1, 1, 12, 12, fill=color, outline="")
        dot.bind("<Button-1>", lambda e: cmd())
        dot.pack(side="left", padx=(0, 6))

    # ---------- Window state ----------
    def _place_bottom_right(self, w, h):
        x = self.screen_w - w - 24
        y = self.screen_h - h - 56
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def set_alpha(self, value):
        try:
            self.root.attributes("-alpha", value)
        except Exception:
            pass

    def keep_on_top(self):
        if self.expanded:
            try:
                self.root.lift()
                self.root.attributes("-topmost", True)
            except Exception:
                pass
        self.root.after(2000, self.keep_on_top)

    def _apply_round_shape(self, w, h, radius):
        """Clip X11 window to a true circle or rounded rectangle (no square corners)."""
        try:
            if not hasattr(self, "_x11_dpy"):
                class _XRect(ctypes.Structure):
                    _fields_ = [
                        ("x", ctypes.c_short),
                        ("y", ctypes.c_short),
                        ("width", ctypes.c_ushort),
                        ("height", ctypes.c_ushort),
                    ]
                x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
                xext = ctypes.cdll.LoadLibrary("libXext.so.6")
                x11.XOpenDisplay.restype = ctypes.c_void_p
                self._x11_lib = x11
                self._xext_lib = xext
                self._xrect_cls = _XRect
                self._x11_dpy = x11.XOpenDisplay(None)
            if not self._x11_dpy:
                return
            self.root.update_idletasks()
            wid = self.root.winfo_id()
            rects = []
            r = float(radius)
            for y in range(h):
                if y < radius:
                    dy = r - (y + 0.5)
                    dx = math.sqrt(max(0.0, r * r - dy * dy))
                    inset = int(round(r - dx))
                elif y >= h - radius:
                    dy = (y + 0.5) - (h - r)
                    dx = math.sqrt(max(0.0, r * r - dy * dy))
                    inset = int(round(r - dx))
                else:
                    inset = 0
                rw = max(1, w - 2 * inset)
                rects.append(self._xrect_cls(inset, y, rw, 1))
            arr = (self._xrect_cls * len(rects))(*rects)
            self._xext_lib.XShapeCombineRectangles(
                ctypes.c_void_p(self._x11_dpy),
                ctypes.c_ulong(wid),
                0, 0, 0,
                arr, len(rects),
                0, 3,
            )
            self._x11_lib.XFlush(ctypes.c_void_p(self._x11_dpy))
        except Exception:
            pass

    def collapse(self):
        self.cancel_collapse()
        self.expanded = False
        self.card.pack_forget()
        self.pill.pack_forget()
        self.root.withdraw()

    def expand(self, event=None):
        self.cancel_collapse()
        self.expanded = True
        self._expand_time = time.monotonic()
        self.pill.pack_forget()
        self.card.pack(fill="both", expand=True)
        self.root.deiconify()
        self._place_bottom_right(EXPANDED_W, EXPANDED_H)
        self.root.update_idletasks()
        self.root.lift()
        self.set_alpha(ALPHA_PANEL)
        try:
            self.root.focus_force()
        except Exception:
            pass

    def _on_focus_out(self, event=None):
        if self.expanded and not self.keep_open:
            if time.monotonic() - self._expand_time < 1.2:
                return
            self.root.after(120, self._collapse_if_outside_focus)

    def _collapse_if_outside_focus(self):
        if not self.expanded or self.keep_open:
            return
        if time.monotonic() - self._expand_time < 1.2:
            return
        try:
            if self.root.focus_get() is not None:
                return
            x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
            wx, wy = self.root.winfo_x(), self.root.winfo_y()
            ww, wh = self.root.winfo_width(), self.root.winfo_height()
            if wx <= x <= wx + ww and wy <= y <= wy + wh:
                return
        except Exception:
            pass
        self.collapse()

    def toggle_keep_open(self):
        self.keep_open = not self.keep_open
        self.keep_btn.config(text=f"Pin: {'On' if self.keep_open else 'Off'}")
        self.keep_badge.config(text="Pinned" if self.keep_open else "")
        if self.keep_open:
            self.cancel_collapse()
        else:
            self.schedule_collapse()

    def schedule_collapse(self):
        self.cancel_collapse()
        if self.expanded and not self.keep_open:
            self.collapse_timer = self.root.after(AUTO_HIDE_MS, self._collapse_if_mouse_outside)

    def _collapse_if_mouse_outside(self):
        try:
            x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
            wx, wy = self.root.winfo_x(), self.root.winfo_y()
            ww, wh = self.root.winfo_width(), self.root.winfo_height()
            if wx <= x <= wx + ww and wy <= y <= wy + wh:
                self.schedule_collapse()
                return
        except Exception:
            pass
        self.collapse()

    def cancel_collapse(self):
        if self.collapse_timer:
            try:
                self.root.after_cancel(self.collapse_timer)
            except Exception:
                pass
            self.collapse_timer = None

    # ---------- Click vs drag ----------
    def _drag_start(self, event):
        self._press_x, self._press_y = event.x_root, event.y_root
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()
        self._dragged = False

    def _drag_move(self, event):
        if abs(event.x_root - self._press_x) > 8 or abs(event.y_root - self._press_y) > 8:
            self._dragged = True
        if self._dragged:
            self.root.geometry(f"+{event.x_root - self._drag_x}+{event.y_root - self._drag_y}")

    def _pill_click(self, event):
        if not self._dragged:
            self.expand()

    def _pill_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _on_icon_enter(self, event=None):
        if not self.expanded:
            self.pill.itemconfig(self._icon_ring, outline=ACCENT_BLUE)
            self.set_alpha(0.98)

    def _on_icon_leave(self, event=None):
        if not self.expanded:
            self.pill.itemconfig(self._icon_ring, outline=ICON_BORDER)
            self.set_alpha(ALPHA_ICON)

    # ---------- Actions ----------
    def toggle_watch(self):
        self.watching = not self.watching
        self.pause_btn.config(text="Resume" if not self.watching else "Pause")
        self.status.config(
            text="○ Paused" if not self.watching else "● Watching",
            fg=TEXT_SECONDARY if not self.watching else ACCENT_GREEN,
        )
        self.pill.itemconfig(
            self._icon_dot,
            fill=TEXT_SECONDARY if not self.watching else ACCENT_GREEN,
        )

    def copy_translation(self):
        text = self.translated.get("1.0", "end").strip()
        if text:
            self._ignore_text = text
            self.last_clipboard = text
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()

    def on_listen(self):
        text = self.english_text or self.original.get("1.0", "end").strip()
        if not text:
            return
        self.status.config(text="🔊 Speaking…", fg=ACCENT_BLUE)
        threading.Thread(target=self._speak_thread, args=(text,), daemon=True).start()

    def _speak_thread(self, text):
        ok, msg = speak_text(text, lang=self.english_lang or "en")
        self.root.after(
            0,
            lambda: self.status.config(
                text="● Watching" if self.watching else "○ Paused",
                fg=ACCENT_GREEN if self.watching else TEXT_SECONDARY,
            ),
        )
        if not ok:
            self.root.after(0, lambda: self.set_text(self.pron, msg))

    def set_text(self, widget, text):
        widget.delete("1.0", "end")
        widget.insert("1.0", text)

    def _safe_get_clipboard(self):
        txt = read_x11_selection("clipboard")
        if txt:
            return txt
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    def _trigger_translation(self, text):
        cleaned = text.strip()
        if len(cleaned) < 2 or len(cleaned) > 2000:
            return
        if cleaned == self._ignore_text:
            return

        self._translate_gen += 1
        gen = self._translate_gen

        self.set_text(self.original, cleaned)
        self.set_text(self.translated, "Translating…")
        self.set_text(self.pron, "…")
        if not self.expanded:
            self.expand()
        else:
            self.root.lift()
        threading.Thread(target=self.do_translate, args=(cleaned, gen), daemon=True).start()

    def check_clipboard(self):
        if self.watching:
            current_clip = self._safe_get_clipboard()
            if current_clip and current_clip != self.last_clipboard:
                self.last_clipboard = current_clip
                self._trigger_translation(current_clip)

        self.root.after(250, self.check_clipboard)

    def do_translate(self, text, gen):
        try:
            mode = self.mode_var.get()
            if mode == "English → Indonesian":
                result, _ = translate_google(text, target="id", source="en")
                en_text, en_lang = text, "en"
            elif mode == "Indonesian → English":
                result, _ = translate_google(text, target="en", source="id")
                en_text, en_lang = result, "en"
            else:
                result, detected, _ = smart_translate(text)
                if detected == "id":
                    en_text, en_lang = result, "en"
                else:
                    en_text, en_lang = text, "en"

            if gen != self._translate_gen:
                return
            self.english_text, self.english_lang = en_text, en_lang
            self.root.after(0, lambda: self.set_text(self.translated, result))

            guide = pronunciation_guide(en_text)
            if gen != self._translate_gen:
                return
            self.root.after(0, lambda: self.set_text(self.pron, guide or "—"))
            self.root.after(0, self.schedule_collapse)
        except Exception as e:
            if gen == self._translate_gen:
                self.root.after(0, lambda: self.set_text(self.translated, f"Translation failed: {e}"))
                self.root.after(0, self.schedule_collapse)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
