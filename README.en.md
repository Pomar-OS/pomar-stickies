[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Stickies

The macOS Stickies app: colourful notes on the desktop, each in its own little window, back every time you log in.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Bilhetes**).

![Stickies](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/bilhetes.webp)

## What it does

- The six Mac colours (⌘1…⌘6), Float on Top (⌥⌘F) and Translucent (⌥⌘T)
- Double-click the title strip to collapse a note to one line; resize from the corner; zoom fits all the text
- Rich text: fonts (⌘T), sizes, colours, lists, checklists (⇧⌘L) and pasted or dropped images
- Portuguese spell checking as you type, with suggestions on right-click
- Import and export text (.txt, .md, .html) and Export All to the Notes app
- Arrange by colour, content or date; Expand and Collapse All; everything saves itself
- Closing asks Save…/Delete/Cancel; deleted notes stay 30 days in Deleted Notes

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘N | new note |
| ⌘W | close |
| ⌘E | export text |
| ⌘1…⌘6 | colours |
| ⌥⌘F | float on top |
| ⌥⌘T | translucent |
| ⌘M | collapse / expand |
| ⌘T | fonts |
| ⌘B / ⌘I / ⌘U | bold / italic / underline |
| ⇧⌘7 / ⇧⌘9 / ⇧⌘L | bullets / numbered / checklist |
| ⌘F / ⌘G | find / next |
| ⌘P | print |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

