# PoE2 Build Overlay

*English · [Deutsch](README.de.md)*

Portable overlay for **Path of Exile 2**: paste a build link, and the tool
fetches the passive tree, ascendancy, gems and gear and shows them in a
semi-transparent window on top of the game – so you can follow a build with a
single monitor.

Supported sites:

| Site | Example |
|---|---|
| poe-vault.com guides | `https://www.poe-vault.com/poe2/witch/infernalist/spectre-build-guide` |
| poe-vault.com build planner | `https://www.poe-vault.com/poe2/tools/build-planner?uid=...` |
| mobalytics.gg PoE 2 builds | `https://mobalytics.gg/poe-2/builds/instant-snipe-machine-gun-ds-lily` |

## Usage

1. Download `PoE2BuildOverlay.exe` from
   [Releases](https://github.com/AlexOnGidhup/Poe2-Build-Overlay/releases),
   put it anywhere (a USB stick works too) and run it. No installation –
   everything the tool saves goes into the `PoE2BuildOverlay-data` folder next
   to the .exe.
2. Click **＋**, paste a link, *Load*.
3. In PoE2 under *Options → Graphics* choose **Windowed Fullscreen**. In
   exclusive fullscreen no program can be shown on top of the game.

Windows may show a SmartScreen warning on first start because the .exe is not
signed ("More info" → "Run anyway").

### Tabs

- **Tree** – a map of the passive tree with the build's path, and below it the
  steps in order: each step ends at a notable/keystone, the number in brackets
  is the small nodes on the way (including attribute choices like `2×Str`).
  The next step is yellow in the list and circled red on the map. Tick the box
  when done (saved). Clicking a step shows its stats and centres the map.
  Map: drag = pan, mouse wheel = zoom. The ascendancy order is at the top.
- **Gems** – skills with their supports, per gem set of the guide.
- **Gear** – equipment per slot with mods, runes/sockets and anoints.
- **Notes** – the guide's texts (mechanics, rotation, gearing …), quest
  rewards, author notes.

**Click a name to copy it:** nodes in the tree list or on the map, gems and
supports, item names, base types, mods and runes. Then paste it with `Ctrl+V`
into the in-game passive tree search or the stash search. In compact mode,
clicking the next step copies its node.

Builds with several variants (e.g. *Budget* / *High Budget*) or several trees
get a selector at the top. **⟳** reloads the build when the guide was updated
(your progress is kept).

### Hotkeys (also work while the game has focus)

| Key | Action |
|---|---|
| `Ctrl+Shift+F1` | Show/hide overlay |
| `Ctrl+Shift+F2` | Let clicks through (lock overlay so clicks reach the game) |
| `Ctrl+Shift+F3` | Compact mode: only the next step as a slim bar |
| `Ctrl+Shift+F4` | Check off the next tree step |

Change them in `PoE2BuildOverlay-data/config.json` (`hotkeys`), along with font
size and opacity (**◐** cycles the opacity).

### Language

English is the default. The **EN/DE** button in the title bar switches to
German (or set `"language": "de"` in `config.json`). Builds you already loaded
switch language too.

### Command line

```
PoE2BuildOverlay.exe --import <URL>
```
loads a build without opening the window (result in
`PoE2BuildOverlay-data/import.log`).

## How it works

- **poe-vault**: guides embed poe-vault's build planner. The tool reads the
  planner ID from the guide and fetches the build through the same interface
  the planner uses in the browser. Gem and node names come from the public
  game data files the planner loads too (once per game version, cached).
- **mobalytics**: the page is opened in a hidden embedded Edge window
  (WebView2, preinstalled on Windows 10/11) – like a normal visit – and the
  build is read from the loaded page state. If that takes longer than 15
  seconds (e.g. a browser check), the window becomes visible so you can click
  through yourself.
- mobalytics stores the chosen nodes without an order. The tool derives a
  sensible order: from the start area along the chosen nodes to the author's
  priority notables, then the nearest remaining ones.

## Limitations

- If the sites change their structure, importing can break. poe-vault's
  interface is looked up again automatically when it changed.
- Some mobalytics authors don't maintain the tree on mobalytics but link to it
  instead (see *Notes → Author notes: passive tree*).
- Weapon-set passives are shown as part of the main tree.

## Building from source

Needs Python 3.10+ (only for building):

```
powershell -ExecutionPolicy Bypass -File build.ps1
```

Result: `dist\PoE2BuildOverlay.exe`. To develop without building:
`pip install pywebview` and `python overlay.py`.

Files: `overlay.py` (window, hotkeys), `i18n.py` (texts EN/DE), `sources.py`
(poe-vault / mobalytics import), `gamedata.py` (gem and tree data),
`webfetch.py` (embedded Edge), `common.py` (paths, config).
