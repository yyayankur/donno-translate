# Donno Translate — for Linux

Like DeepL desktop: copy any text, and the translation appears automatically.

## v3 — fixed click + pronunciation
- **Fixed:** pill click was broken in v2 (drag binding overwrote click). Now a short click opens, a drag moves, right-click = menu with Quit.
- **Fixed:** app "minimized itself". Auto-hide is now 30s (not 12s), only when the mouse is really outside, plus a **Keep open** toggle. Esc collapses, Ctrl+Q quits — no need to kill Python from the terminal.
- **NEW Pronunciation:** 🔊 **Listen** button speaks the English text (espeak-ng, or Google TTS + mpv). Below it, a Pronunciation box shows IPA + spelling, e.g. `hello  /həˈləʊ/  •  H-E-L-L-O`

## v2 — macOS-style, minimal & elegant
- **Idle:** a small semi-transparent pill in the bottom-right corner, showing `EN ⇄ ID`
- **When you copy text:** it expands into a clean, minimal card with the original + translation
- Hover over it to keep it open, drag it to move it, click the pill to open it again
- Frameless window, always on top, blue rounded-rectangle pill (#00aff0)

## What it does
- Watches your clipboard
- When you copy new text, it translates it right away
- Default mode is smart: **English → Indonesian**, and **Indonesian → English** if you copied Indonesian
- You can also lock it to one direction in the dropdown
- With Copy Translation and Pause buttons

No API key needed. It uses Google Translate's free endpoint. Internet required.

## Install (Ubuntu / Debian / Mint, etc.)

```bash
sudo apt install python3-tk espeak-ng mpv
python3 translator.py
```

`espeak-ng` is for the 🔊 Listen audio (offline). `mpv` is the fallback player for Google TTS. Without them, Listen will show an install message instead of speaking.

On Fedora:
```bash
sudo dnf install python3-tkinter
python3 translator.py
```

On Arch:
```bash
sudo pacman -S tk
python3 translator.py
```

## How to use
1. Run `python3 translator.py`
2. Copy any text anywhere — in Chrome, in Muse, in a PDF, anywhere — with Ctrl+C
3. The translation appears in the Donno Translate window automatically

Tip: click **Pause** when you are copying passwords or other private text you don't want translated.

## Make it start automatically (optional, Ubuntu/GNOME)
1. Open **Startup Applications**
2. Add: Name `Donno Translate`, Command `python3 /home/YOURNAME/donno-translate/translator.py`

## Limitations
- Needs internet (it calls Google Translate)
- Very long text over 2000 characters is ignored, to avoid spam
- On Wayland, clipboard watching via tkinter can be less reliable than on X11. If it doesn't trigger, switch to an X11 session, or copy text while the app window is open.
- For DeepL-quality translation, you would need a DeepL API key (free tier available at deepl.com). Tell Donno if you want that version instead.
