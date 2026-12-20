"""UI texts. English is the default; set "language" in config.json
(or use the EN/DE button) to switch.

Saved builds store language-neutral markers like "@slot.helmet" or
"@note.for|Blazing Vortex" for their labels; tr() turns them into text in
the current language, so switching language also relabels old builds.
"""
from common import load_config

LANGUAGES = ("en", "de")

STRINGS = {
    "en": {
        # header / buttons
        "app.title": "PoE2 Build Overlay",
        "tip.quit": "Quit",
        "tip.hide": "Hide ({key})",
        "tip.compact": "Compact mode ({key})",
        "tip.clickthrough": "Let clicks through ({key})",
        "tip.opacity": "Opacity",
        "tip.import": "Import build",
        "tip.language": "Language: English / Deutsch",
        "tip.refetch": "Reload build (guide updated?)",
        "tip.delete": "Delete build",
        "tip.full": "Full view",
        "tip.check_next": "Check off next step ({key})",
        "tab.tree": "Tree",
        "tab.gems": "Gems",
        "tab.gear": "Gear",
        "tab.notes": "Notes",
        # status
        "st.clickthrough_on": "Clicks go through to the game – {key} to unlock",
        "st.clickthrough_off": "Overlay usable again",
        "st.opacity": "Opacity {pct} %",
        "st.hotkey_failed": "Hotkey taken/invalid: {keys}",
        "st.gamedata_failed": "Could not load game data: {err}",
        "st.checked": "Checked off: {step}",
        "st.loaded": "Build loaded: {title}",
        "st.copied": "Copied: {text}",
        # empty state / help
        "empty.no_build": "No build loaded yet.\n",
        "help.title": "How it works\n",
        "help.1": "1. Click ＋ and paste the link to a build.\n",
        "help.1b": "   Supported: poe-vault.com, mobalytics.gg and maxroll.gg (guides and planners).\n",
        "help.2": "2. Run PoE2 in 'Windowed Fullscreen' mode,\n   otherwise nothing can be shown on top of it.\n",
        "help.3": "3. Check off the steps one by one in the 'Tree' tab.\n",
        "help.4": "4. Click a name (node, gem, item, mod) to copy it – then paste it\n   into the in-game passive tree or stash search with Ctrl+V.\n\n",
        "help.hotkeys": "Hotkeys\n",
        "hk.toggle_visible": "Show/hide overlay",
        "hk.toggle_clickthrough": "Let clicks through (lock overlay)",
        "hk.toggle_compact": "Compact / full",
        "hk.check_next": "Check off next tree step",
        # delete dialog
        "del.title": "Delete build",
        "del.ask": "Remove '{title}' from the list?\n(The guide itself stays online, of course.)",
        # content
        "none.gems": "No gems in this build.\n",
        "none.gear": "No gear in this build.\n",
        "gear.sockets": "Sockets: ",
        "meta.loaded": "loaded {fetched} · game data {ver}\n",
        "step.jewel": " (jewel)",
        "step.rest": "{idx}. Remaining small nodes",
        "tree.asc_head": "Ascendancy ({n} points)",
        "tree.main_head": "Passive tree ({n} points)",
        "tree.path": "Path: ",
        "map.hint": "Drag = pan · mouse wheel = zoom",
        "compact.no_build": "No build – ＋ in the full view",
        "compact.next": "Next: ",
        "compact.tree_done": "Passive tree done ✓",
        "compact.asc": "Ascendancy: ",
        # import dialog
        "imp.title": "Import build",
        "imp.label": "Link to a build (poe-vault.com, mobalytics.gg or maxroll.gg):",
        "imp.load": "Load",
        "imp.cancel": "Cancel",
        "imp.starting": "Starting ...",
        "imp.error": "Error: ",
        "cli.ok": "OK {id} {title} ({n} variants)",
        "cli.error": "ERROR {err}",
        # fetching
        "f.unsupported": "Supported are poe-vault.com, mobalytics.gg and maxroll.gg links.",
        "f.find_api": "Looking up the poe-vault planner interface ...",
        "f.api_changed": "poe-vault changed its site: planner interface not found.",
        "f.unexpected": "Unexpected answer from poe-vault.",
        "f.unreachable": "poe-vault not reachable.",
        "f.guide": "Loading guide page ...",
        "f.no_planner": "No build planner found in this guide.",
        "f.build": "Loading build {uid} ...",
        "f.build_failed": "poe-vault does not deliver build {uid} ({err}).",
        "f.gamedata": "Loading game data (gems, passive tree) ...",
        "f.webview": "Opening mobalytics in the embedded Edge window ...",
        "f.page_failed": "Could not load the page: {err}",
        "f.page_failed_short": "Could not load the page.",
        "f.timeout": "Timed out while loading the page",
        "f.no_build": "No build found on this page.",
        "f.loading_window": "PoE2 Build Overlay - loading build ...",
        "node.unknown": "Node {id}",
        # stored labels (markers)
        "slot.weapon1": "Weapon 1",
        "slot.weapon2": "Weapon 2 / off-hand",
        "slot.mainHand": "Weapon",
        "slot.offHand": "Off-hand",
        "slot.helmet": "Helmet",
        "slot.body": "Body armour",
        "slot.gloves": "Gloves",
        "slot.boots": "Boots",
        "slot.amulet": "Amulet",
        "slot.ring1": "Ring 1",
        "slot.ring2": "Ring 2",
        "slot.leftRing": "Ring 1",
        "slot.rightRing": "Ring 2",
        "slot.extraRing": "Ring 3",
        "slot.belt": "Belt",
        "slot.flask_life": "Life flask",
        "slot.flask_mana": "Mana flask",
        "slot.flask1": "Flask 1",
        "slot.flask2": "Flask 2",
        "slot.set": "{a0} (set {a1})",
        "slot.jewel": "Jewel",
        "step.wset": " [weapon set {n}]",
        "name.stage": "{a0} – stage {a1}/{a2}",
        "name.stage_final": "{a0} – final ({a1}/{a1})",
        "note.refunds": "Refund before the next stage: ",
        "note.refunded": "Refunded along the way: ",
        "note.author_asc": "Author notes: ascendancy",
        "name.gems": "Gems",
        "name.skills": "Skills",
        "name.gem_priority": "Gem priority (order)",
        "name.tree": "Tree",
        "name.passive_tree": "Passive tree",
        "name.variant": "Variant",
        "name.build": "Build",
        "note.for": "for {arg}",
        "note.note": "Note",
        "note.quest_rewards": "Quest rewards",
        "note.pob": "Path of Building code",
        "note.variant": "Variant",
        "note.author_gems": "Author notes: gems",
        "note.author_gear": "Author notes: gear",
        "note.author_other": "Further notes",
        "note.author_tree": "Author notes: passive tree",
        "note.jewels": "Jewels",
        "note.jewel_line": "{name} → socket {socket}",
        "note.anoint": "Anoint: {arg}",
    },
    "de": {
        "app.title": "PoE2 Build Overlay",
        "tip.quit": "Beenden",
        "tip.hide": "Ausblenden ({key})",
        "tip.compact": "Kompaktmodus ({key})",
        "tip.clickthrough": "Klicks durchlassen ({key})",
        "tip.opacity": "Transparenz",
        "tip.import": "Build importieren",
        "tip.language": "Sprache: English / Deutsch",
        "tip.refetch": "Build neu laden (Guide aktualisiert?)",
        "tip.delete": "Build löschen",
        "tip.full": "Vollansicht",
        "tip.check_next": "Nächsten Schritt abhaken ({key})",
        "tab.tree": "Baum",
        "tab.gems": "Gems",
        "tab.gear": "Gear",
        "tab.notes": "Notizen",
        "st.clickthrough_on": "Klicks gehen ans Spiel durch – {key} zum Entsperren",
        "st.clickthrough_off": "Overlay wieder bedienbar",
        "st.opacity": "Deckkraft {pct} %",
        "st.hotkey_failed": "Hotkey belegt/ungültig: {keys}",
        "st.gamedata_failed": "Spieldaten nicht ladbar: {err}",
        "st.checked": "Abgehakt: {step}",
        "st.loaded": "Build geladen: {title}",
        "st.copied": "Kopiert: {text}",
        "empty.no_build": "Noch kein Build geladen.\n",
        "help.title": "So geht's\n",
        "help.1": "1. Auf ＋ klicken und den Link zu einem Build einfügen.\n",
        "help.1b": "   Unterstützt: poe-vault.com, mobalytics.gg und maxroll.gg (Guides und Planer).\n",
        "help.2": "2. PoE2 im Modus 'Fenster-Vollbild' (Windowed Fullscreen) spielen,\n"
                  "   sonst kann kein Overlay darüber liegen.\n",
        "help.3": "3. Im Reiter 'Baum' Schritt für Schritt abhaken.\n",
        "help.4": "4. Auf einen Namen klicken (Knoten, Gem, Item, Mod) kopiert ihn – dann im\n   Spiel in die Suche von Passivbaum oder Truhe mit Strg+V einfügen.\n\n",
        "help.hotkeys": "Hotkeys\n",
        "hk.toggle_visible": "Overlay ein/aus",
        "hk.toggle_clickthrough": "Klicks durchlassen (Overlay sperren)",
        "hk.toggle_compact": "Kompakt / Voll",
        "hk.check_next": "Nächsten Baum-Schritt abhaken",
        "del.title": "Build löschen",
        "del.ask": "'{title}' aus der Liste löschen?\n(Der Guide selbst bleibt natürlich online.)",
        "none.gems": "Keine Gems im Build.\n",
        "none.gear": "Keine Ausrüstung im Build.\n",
        "gear.sockets": "Sockel: ",
        "meta.loaded": "geladen {fetched} · Spieldaten {ver}\n",
        "step.jewel": " (Juwel)",
        "step.rest": "{idx}. Restliche kleine Knoten",
        "tree.asc_head": "Ascendancy ({n} Punkte)",
        "tree.main_head": "Passivbaum ({n} Punkte)",
        "tree.path": "Weg: ",
        "map.hint": "Ziehen = verschieben · Mausrad = Zoom",
        "compact.no_build": "Kein Build – ＋ in der Vollansicht",
        "compact.next": "Nächster: ",
        "compact.tree_done": "Passivbaum fertig ✓",
        "compact.asc": "Ascendancy: ",
        "imp.title": "Build importieren",
        "imp.label": "Link zu einem Build (poe-vault.com, mobalytics.gg oder maxroll.gg):",
        "imp.load": "Laden",
        "imp.cancel": "Abbrechen",
        "imp.starting": "Starte ...",
        "imp.error": "Fehler: ",
        "cli.ok": "OK {id} {title} ({n} Varianten)",
        "cli.error": "FEHLER {err}",
        "f.unsupported": "Unterstützt werden poe-vault.com-, mobalytics.gg- und maxroll.gg-Links.",
        "f.find_api": "Suche Planer-Schnittstelle von poe-vault ...",
        "f.api_changed": "poe-vault hat seine Seite geändert: Planer-Schnittstelle nicht gefunden.",
        "f.unexpected": "Unerwartete Antwort von poe-vault.",
        "f.unreachable": "poe-vault nicht erreichbar.",
        "f.guide": "Lade Guide-Seite ...",
        "f.no_planner": "Im Guide wurde kein Build-Planer gefunden.",
        "f.build": "Lade Build {uid} ...",
        "f.build_failed": "poe-vault liefert den Build {uid} nicht ({err}).",
        "f.gamedata": "Lade Spieldaten (Gems, Passivbaum) ...",
        "f.webview": "Öffne mobalytics im eingebetteten Edge-Fenster ...",
        "f.page_failed": "Seite konnte nicht geladen werden: {err}",
        "f.page_failed_short": "Seite konnte nicht geladen werden.",
        "f.timeout": "Zeitüberschreitung beim Laden der Seite",
        "f.no_build": "Auf der Seite wurde kein Build gefunden.",
        "f.loading_window": "PoE2 Build Overlay - lade Build ...",
        "node.unknown": "Knoten {id}",
        "slot.weapon1": "Waffe 1",
        "slot.weapon2": "Waffe 2 / Offhand",
        "slot.mainHand": "Waffe",
        "slot.offHand": "Offhand",
        "slot.helmet": "Helm",
        "slot.body": "Rüstung",
        "slot.gloves": "Handschuhe",
        "slot.boots": "Stiefel",
        "slot.amulet": "Amulett",
        "slot.ring1": "Ring 1",
        "slot.ring2": "Ring 2",
        "slot.leftRing": "Ring 1",
        "slot.rightRing": "Ring 2",
        "slot.extraRing": "Ring 3",
        "slot.belt": "Gürtel",
        "slot.flask_life": "Lebensflask",
        "slot.flask_mana": "Manaflask",
        "slot.flask1": "Flask 1",
        "slot.flask2": "Flask 2",
        "slot.set": "{a0} (Set {a1})",
        "slot.jewel": "Juwel",
        "step.wset": " [Waffenset {n}]",
        "name.stage": "{a0} – Stufe {a1}/{a2}",
        "name.stage_final": "{a0} – Endstand ({a1}/{a1})",
        "note.refunds": "Vor der nächsten Stufe zurücknehmen: ",
        "note.refunded": "Unterwegs zurückgenommen: ",
        "note.author_asc": "Hinweise: Ascendancy",
        "name.gems": "Gems",
        "name.skills": "Skills",
        "name.gem_priority": "Gem-Priorität (Reihenfolge)",
        "name.tree": "Baum",
        "name.passive_tree": "Passivbaum",
        "name.variant": "Variante",
        "name.build": "Build",
        "note.for": "für {arg}",
        "note.note": "Notiz",
        "note.quest_rewards": "Quest-Belohnungen",
        "note.pob": "Path of Building Code",
        "note.variant": "Variante",
        "note.author_gems": "Hinweise: Gems",
        "note.author_gear": "Hinweise: Ausrüstung",
        "note.author_other": "Weitere Hinweise",
        "note.author_tree": "Hinweise: Passivbaum",
        "note.jewels": "Juwelen",
        "note.jewel_line": "{name} → Sockel {socket}",
        "note.anoint": "Anoint: {arg}",
    },
}

_lang = None


def language() -> str:
    global _lang
    if _lang is None:
        _lang = load_config().get("language") or "en"
        if _lang not in STRINGS:
            _lang = "en"
    return _lang


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in STRINGS else "en"


def t(msg_id: str, /, **kw) -> str:
    text = STRINGS[language()].get(msg_id) or STRINGS["en"].get(msg_id) or msg_id
    return text.format(**kw) if kw else text


def marker(key: str, arg: str | None = None) -> str:
    """Language-neutral label stored in build files."""
    return f"@{key}" + (f"|{arg}" if arg is not None else "")


def tr(text):
    """Display text for a stored label (markers translated, rest as is)."""
    if not isinstance(text, str) or not text.startswith("@"):
        return text
    key, _, arg = text[1:].partition("|")
    if key not in STRINGS["en"]:
        return text
    if not arg:
        return t(key)
    # "@name.stage|@name.tree 1|2|3": arguments a0, a1, ...; nested markers too
    parts = arg.split("|")
    kw = {f"a{i}": tr(p) if p.startswith("@") and "|" not in p else p for i, p in enumerate(parts)}
    return t(key, arg=arg, **kw)
