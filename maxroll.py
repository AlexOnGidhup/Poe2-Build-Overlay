"""maxroll.gg PoE 2 builds.

Guides (maxroll.gg/poe2/build-guides/<slug>) reference their planner via
data-poe2-profile="<id>"; planner links are maxroll.gg/poe2/planner/<id>.
Both load the public planner profile JSON. Items there are stored as
internal ids (base item path, stat ids), so names and mod texts are built
from maxroll's public game data file with the game's own stat descriptions.
"""
import json
import re
import time
from urllib.parse import urlparse

import gamedata
from common import data_dir, http, http_text, lexical_text, load_json, save_json, slug_to_title
from i18n import marker as M, t

PROFILE = "https://planners.maxroll.gg/profiles/poe2/{id}"
GAME_DATA = "https://assets-ng.maxroll.gg/poe2planner/game/data.min.json"
ATTR = {0: "strength", 1: "dexterity", 2: "intelligence"}
SKIP_SECTIONS = {"sign up to our newsletter", "video showcase", "changelog", "table of contents"}
SLOTS = [
    ("Weapon", M("slot.set", "@slot.mainHand|1")), ("Offhand", M("slot.set", "@slot.offHand|1")),
    ("Weapon2", M("slot.set", "@slot.mainHand|2")), ("Offhand2", M("slot.set", "@slot.offHand|2")),
    ("Helm", M("slot.helmet")), ("BodyArmour", M("slot.body")), ("Gloves", M("slot.gloves")),
    ("Boots", M("slot.boots")), ("Amulet", M("slot.amulet")), ("Ring", M("slot.ring1")),
    ("Ring2", M("slot.ring2")), ("Belt", M("slot.belt")), ("Flask1", M("slot.flask1")),
    ("Flask2", M("slot.flask2")), ("Charm1", "Charm 1"), ("Charm2", "Charm 2"), ("Charm3", "Charm 3"),
]
MOD_KINDS = [("enchant", "Enchant"), ("implicit", "Implicit"), ("fractured", "Fractured"),
             ("explicit", ""), ("crafted", "Crafted"), ("desecrated", "Desecrated"), ("rune", "Rune")]


# ------------------------------------------------------------- game data
class MaxrollData:
    """Base item names, class names and stat descriptions, cached for a week."""

    def __init__(self, progress):
        cache = data_dir() / "cache" / "maxroll-data.json"
        slim = load_json(cache, None)
        if not slim or time.time() - slim.get("ts", 0) > 7 * 86400:
            progress(t("f.gamedata"))
            g = json.loads(http(GAME_DATA, timeout=90))
            tr = {}
            for f in g.get("translations", []):
                if f.get("name") != "global":
                    continue
                for e in f.get("data", []):
                    tr.setdefault(e["ids"][0], {"ids": e["ids"], "en": e.get("English") or []})
            slim = {
                "ts": time.time(),
                "bases": {k: v.get("name") for k, v in g.get("items", {}).items() if v.get("name")},
                "classes": {k: v.get("name") for k, v in g.get("characters", {}).items()},
                "asc": {a: av.get("name") for v in g.get("characters", {}).values()
                        for a, av in (v.get("ascendancies") or {}).items()},
                "uss": g.get("unique_stat_skills") or {},
                "tr": tr,
            }
            save_json(cache, slim)
        self.bases, self.classes, self.asc = slim["bases"], slim["classes"], slim["asc"]
        self.uss = slim.get("uss", {})  # index -> gem id, for "Level of all <gem> Skills"
        self.tr = {}
        for e in slim["tr"].values():
            for sid in e["ids"]:
                self.tr.setdefault(sid, e)

    def stat_lines(self, stats: dict, gd) -> list[str]:
        """Turn {stat_id: value} into the text the game shows."""
        left = dict(stats or {})
        out = []
        for sid in list(stats or {}):
            if sid not in left:
                continue
            e = self.tr.get(sid)
            if not e:
                left.pop(sid)  # internal stat without text: the game doesn't show it either
                continue
            vals = [_num(stats.get(i, 0)) for i in e["ids"]]
            for i in e["ids"]:
                left.pop(i, None)
            text = _render(e, vals, gd, self)
            if text:
                out.extend(text.split("\n"))
        return out


def _num(v):
    if isinstance(v, list):  # [min, max] ranges: show the upper roll
        v = v[-1] if v else 0
    return v if isinstance(v, (int, float)) else 0


def _cond_ok(cond: dict, v) -> bool:
    ok = (cond.get("min") is None or v >= cond["min"]) and (cond.get("max") is None or v <= cond["max"])
    return not ok if cond.get("negated") else ok


def _apply(v, handlers, gd, md=None):
    dp = None
    for h in handlers:
        if h == "passive_hash":
            return gd.node(int(v))["n"] if gd else str(v)
        if h == "specific_skill":
            gem = (md.uss.get(str(int(v))) if md else None)
            return gd.gem_name(gem) if gem and gd else str(v)
        if h == "negate":
            v = -v
        elif h == "divide_by_one_hundred_and_negate":
            v = -v / 100
        elif h.startswith("divide_by_one_hundred"):
            v = v / 100
        elif h.startswith("divide_by_ten"):
            v = v / 10
        elif h.startswith("milliseconds_to_seconds"):
            v = v / 1000
        elif h.startswith("per_minute_to_per_second"):
            v = v / 60
        elif h == "double":
            v = v * 2
        elif h == "negate_and_double":
            v = -v * 2
        elif h == "times_twenty":
            v = v * 20
        elif h.startswith("divide_by_two"):
            v = v / 2
        elif h == "divide_by_five":
            v = v / 5
        elif h == "subtract_one":
            v = v - 1
        m = re.search(r"_(\d)dp", h)
        if m:
            dp = int(m.group(1))
    if dp is not None:
        v = round(v, dp)
    if isinstance(v, float):
        v = int(v) if v.is_integer() else round(v, 2)
    return v


def _render(entry, vals, gd, md=None) -> str:
    for var in entry["en"]:
        conds = var.get("condition") or []
        if not all(_cond_ok(c or {}, vals[i]) for i, c in enumerate(conds) if i < len(vals)):
            continue
        s = var.get("string", "")
        fmts = var.get("format") or []
        hands = var.get("index_handlers") or []
        for i, v in enumerate(vals):
            fmt = fmts[i] if i < len(fmts) else "#"
            if fmt == "ignore":
                continue
            val = _apply(v, hands[i] if i < len(hands) else [], gd, md)
            txt = f"+{val}" if fmt == "+#" and isinstance(val, (int, float)) and val > 0 else str(val)
            s = s.replace("{" + str(i) + "}", txt)
        s = re.sub(r"\[([^\]|]+)\|([^\]]+)\]", r"\2", s)
        return re.sub(r"\[([^\]]+)\]", r"\1", s)
    return ""  # no variant matched: the game hides this stat


# ---------------------------------------------------------------- import
def profile_ids(url: str, progress) -> tuple[list[str], str | None, list[dict]]:
    path = urlparse(url).path.rstrip("/")
    m = re.search(r"/poe2/planner/([A-Za-z0-9]+)$", path)
    if m:
        return [m.group(1)], None, []
    progress(t("f.guide"))
    page = http_text(f"https://maxroll.gg{path}")
    ids = list(dict.fromkeys(re.findall(r'data-poe2-profile="([A-Za-z0-9]+)"', page)))
    if not ids:
        ids = [x for x in dict.fromkeys(re.findall(r"/poe2/planner/([a-z0-9]{8})\b", page))
               if re.search(r"\d", x)]
    if not ids:
        from sources import FetchError
        raise FetchError(t("f.no_planner"))
    m = re.search(r"<title>(.*?)</title>", page, re.S)
    import html as _html
    title = _html.unescape(m.group(1)).split("|")[0].strip() if m else None
    from sources import guide_sections
    return ids, title, guide_sections(page, r"<h2[^>]*>", SKIP_SECTIONS)


def fetch(url: str, progress) -> dict:
    from sources import PoeVault
    ids, title, notes = profile_ids(url, progress)
    md = MaxrollData(progress)
    ver = PoeVault(progress).latest_version()
    gd = gamedata.get(ver)
    variants, cls, asc = [], "", ""
    for pid in ids:
        progress(t("f.build", uid=pid))
        root = json.loads(http(PROFILE.format(id=pid)))
        d = json.loads(root["data"]) if isinstance(root.get("data"), str) else root.get("data") or {}
        title = title or root.get("name")
        items = d.get("items") or {}
        if d.get("globalNotes"):
            text = lexical_text(d["globalNotes"])
            if text:
                notes.insert(0, {"title": M("note.note"), "text": text})
        for pr in d.get("profiles") or []:
            cls = cls or md.classes.get(pr.get("class"), "")
            asc = asc or gd.asc_names.get(pr.get("ascendancy")) or md.asc.get(pr.get("ascendancy"), "")
            variants.append(_variant(pr, items, md, gd))
    return {
        "title": title or "maxroll build",
        "source": "maxroll",
        "cls": cls,
        "asc": asc,
        "ver": gd.version,
        "notes": notes,
        "variants": variants,
    }


def _base_name(path: str, md: "MaxrollData", gd) -> str:
    name = gd.bases.get(path) or md.bases.get(path) or slug_to_title(path.rsplit("/", 1)[-1])
    return re.sub(r"^\[DNT[^\]]*\]\s*", "", name)


def _item(it: dict, md: MaxrollData, gd) -> dict:
    base = _base_name(it.get("base", ""), md, gd)
    mods = []
    stats = it.get("stats") or {}
    for kind, tag in MOD_KINDS:
        for line in md.stat_lines(stats.get(kind) or {}, gd):
            mods.append(f"{line}  [{tag}]" if tag else line)
    return {
        "name": it.get("name") or base,
        "base": base,
        "rarity": it.get("rarity") or "",
        "mods": mods,
        "runes": [_base_name(s, md, gd) for s in it.get("sockets") or [] if s],
        "note": "",
    }


def _variant(pr: dict, items: dict, md: MaxrollData, gd) -> dict:
    # gems
    gem_sets = []
    for step in (pr.get("skills") or {}).get("steps") or []:
        links = []
        for sk in step.get("skills") or []:
            gems = [g for g in sk.get("gems") or [] if g.get("id")]
            if not gems:
                continue
            head, sups = gems[0], gems[1:]
            links.append({"skill": gd.gem_name(head["id"]), "level": head.get("level"), "label": None,
                          "supports": [gd.gem_name(g["id"]) for g in sups]})
        if links:
            gem_sets.append({"name": step.get("name") or M("name.gems"), "links": links})

    # passive trees: replay the history. Every respec ({"remove": [...]})
    # ends a stage, so each stage is its own entry in the tree selector.
    trees = []
    for i, pv in enumerate((pr.get("passives") or {}).get("variants") or []):
        base_name = (pv.get("name") or M("name.tree")).replace("|", "/")
        order, wset = [], {}
        stages = []            # [(order snapshot, refunded node ids)]
        changed = False        # allocations since the last snapshot
        for h in pv.get("history") or []:
            if isinstance(h, dict) and "remove" in h:
                if changed:
                    stages.append([list(order), []])
                    changed = False
                refunded = [r for r in h["remove"] if r in order]
                for r in refunded:
                    order.remove(r)
                if stages:
                    stages[-1][1].extend(refunded)
                continue
            nid = h.get("id") if isinstance(h, dict) else h
            if not isinstance(nid, int):
                continue
            if nid in order:
                order.remove(nid)
            order.append(nid)
            changed = True
            if isinstance(h, dict) and h.get("set"):
                wset[str(nid)] = h["set"]
        stages.append([list(order), []])
        jewels = []
        for sock, ref in (pv.get("jewels") or {}).items():
            it = items.get(str(ref))
            if it:
                jewels.append([it.get("name") or _base_name(it.get("base", ""), md, gd), int(sock)])
        author = [lexical_text(n) for n in pv.get("notes") or [] if isinstance(n, dict)]
        attr = {k: ATTR.get(v, "") for k, v in (pv.get("attributes") or {}).items() if v in ATTR}
        total = len(stages)
        for k, (snap, refunds) in enumerate(stages, 1):
            if total == 1:
                name = base_name
            elif k == total:
                name = M("name.stage_final", f"{base_name}|{total}")
            else:
                name = M("name.stage", f"{base_name}|{k}|{total}")
            note_parts = list(author)
            if refunds:
                note_parts.append(t("note.refunds") + ", ".join(gd.node(r)["n"] for r in dict.fromkeys(refunds)))
            trees.append({
                "name": name,
                "order": [n for n in snap if gd.is_main_tree(n)],
                "asc": [n for n in snap if not gd.is_main_tree(n)],
                "attr": attr,
                "priority": [],
                "wset": {str(n): wset[str(n)] for n in snap if str(n) in wset},
                "jewels": jewels if k == total else [],
                "note": "\n\n".join(p for p in note_parts if p),
            })

    # gear: one group per equipment set of the planner
    gear = []
    evs = (pr.get("equipment") or {}).get("variants") or []
    for n, ev in enumerate(evs, 1):
        group = (ev.get("name") or f"Set {n}") if len(evs) > 1 else None
        meta = ev.get("slotMetadata") or {}
        for key, label in SLOTS:
            ref = (ev.get("items") or {}).get(key)
            it = items.get(str(ref)) if ref is not None else None
            if not it:
                continue
            entry = _item(it, md, gd)
            entry["slot"] = label
            entry["group"] = group
            note = lexical_text((meta.get(key) or {}).get("notes"))
            if note:
                entry["note"] = note
            gear.append(entry)
    for pv in ((pr.get("passives") or {}).get("variants") or [])[:1]:
        for sock, ref in (pv.get("jewels") or {}).items():
            it = items.get(str(ref))
            if it:
                entry = _item(it, md, gd)
                entry["slot"] = M("slot.jewel")
                entry["group"] = None
                gear.append(entry)

    notes = []
    wn = pr.get("widgetNotes") or {}
    for key, title in (("skills", "note.author_gems"), ("equipment", "note.author_gear"),
                       ("passives", "note.author_tree"), ("ascendancy", "note.author_asc")):
        text = lexical_text(wn.get(key))
        if text:
            notes.append({"title": M(title), "text": text})
    for key, val in wn.items():
        if key not in ("skills", "equipment", "passives", "ascendancy"):
            text = lexical_text(val)
            if text:
                notes.append({"title": M("note.author_other"), "text": text})
    return {"name": pr.get("name") or M("name.variant"), "gem_sets": gem_sets, "trees": trees,
            "gear": gear, "notes": notes}
