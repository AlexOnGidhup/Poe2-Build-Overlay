"""Fetch a build from a guide URL and turn it into one common format.

Supported:
  * poe-vault.com guides (www.poe-vault.com/poe2/<class>/<asc>/<guide>)
    and poe-vault build planner links (.../tools/build-planner?uid=...)
  * mobalytics.gg PoE 2 builds (mobalytics.gg/poe-2/builds/<slug>)

Common format (plain JSON, saved under data/builds/<id>.json):
{
  "id", "title", "source", "url", "cls", "asc", "ver", "fetched",
  "notes": [{"title", "text"}],
  "variants": [{
     "name",
     "gem_sets": [{"name", "links": [{"skill", "level", "label", "supports": [..]}]}],
     "trees":    [{"name", "order": [node ids], "asc": [node ids],
                   "attr": {node id: "str|dex|int"}, "priority": [node ids], "note"}],
     "gear":     [{"slot", "name", "base", "rarity", "mods": [..], "runes": [..], "note"}],
     "notes":    [{"title", "text"}]
  }]
}
"""
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlparse

import gamedata
from common import data_dir, http, http_text, lexical_text, load_config, save_config, slug_to_title


class FetchError(Exception):
    pass


def fetch_build(url: str, progress=lambda msg: None) -> dict:
    url = url.strip()
    host = urlparse(url).netloc.lower()
    if "poe-vault.com" in host:
        build = PoeVault(progress).fetch(url)
    elif "mobalytics.gg" in host:
        build = Mobalytics(progress).fetch(url)
    else:
        raise FetchError("Unterstützt werden poe-vault.com und mobalytics.gg Links.")
    build["url"] = url
    build["id"] = hashlib.sha1(url.encode()).hexdigest()[:12]
    build["fetched"] = time.strftime("%Y-%m-%d %H:%M")
    return build


# ====================================================================== tree
def route_order(gd: gamedata.GameData, allocated: list[int], priority: list[int], asc=False) -> list[int]:
    """Order an unordered set of allocated nodes into a plausible allocation
    sequence: start next to the class start, walk to each priority node in
    turn along allocated nodes, then pick up the rest nearest-first."""
    alloc = [n for n in dict.fromkeys(allocated) if gd.is_main_tree(n) != asc]
    if not alloc:
        return []
    aset = set(alloc)
    adj = gd.neighbours()
    if asc:
        # Ascendancy: start at its start node (granted for free).
        start = next((n for n in alloc if gd.node(n).get("st")), alloc[0])
    else:
        # Main tree: the allocated node closest to the centre (class start area).
        start = min(alloc, key=lambda n: gd.node(n)["x"] ** 2 + gd.node(n)["y"] ** 2)
    taken = [start]
    tset = {start}

    def path_to(target):
        # BFS from every taken node through allocated nodes only.
        prev = {t: None for t in tset}
        frontier = list(tset)
        while frontier:
            nxt = []
            for cur in frontier:
                if cur == target:
                    out = []
                    while cur is not None and cur not in tset:
                        out.append(cur)
                        cur = prev[cur]
                    return list(reversed(out))
                for nb in adj.get(cur, ()):
                    if nb in aset and nb not in prev:
                        prev[nb] = cur
                        nxt.append(nb)
            frontier = nxt
        return [target]  # not connected (e.g. jewel radius / data mismatch)

    def take(nodes):
        for n in nodes:
            if n not in tset:
                taken.append(n)
                tset.add(n)

    for p in priority:
        if p in aset and p not in tset:
            take(path_to(p))
    # Remaining notables/keystones first (nearest), then small leftovers.
    big_types = ("ascendancy_notable",) if asc else ("notable", "keystone", "jewel_socket")
    big = [n for n in alloc if gd.node(n)["t"] in big_types and n not in tset]
    while big:
        best = min(big, key=lambda b: len(path_to(b)))
        take(path_to(best))
        big = [n for n in big if n not in tset]
    for n in alloc:
        if n not in tset:
            take(path_to(n))
    return taken


# ================================================================= poe-vault
SKIP_SECTIONS = {"build planner", "changelog", "table of contents"}


def _guide_sections(page_html: str) -> list[dict]:
    """Split the guide into sections by its h2 headings."""
    parts = re.split(r'<h2 class="wp-block-heading"[^>]*>', page_html)[1:]
    out = []
    for part in parts:
        title_html, _, body = part.partition("</h2>")
        title = html.unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
        # Stop at the next non-article h2 / footer.
        body = re.split(r"<h2 |<footer|<aside", body)[0]
        body = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", "", body, flags=re.S)
        body = re.sub(r"<li[^>]*>", "\n• ", body)
        body = re.sub(r"</?(p|h3|h4|tr|br|ul|ol|div)[^>]*>", "\n", body)
        text = html.unescape(re.sub(r"<[^>]+>", "", body))
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
        if title.lower() in SKIP_SECTIONS or not text:
            continue
        out.append({"title": title, "text": text})
    return out


def _fill_template(mod) -> str:
    if isinstance(mod, str):
        return mod
    k = mod.get("k", "")
    ro = list(mod.get("ro") or [])
    rg = list(mod.get("rg") or [])
    i = 0

    def rep(_m):
        nonlocal i
        val = ro[i] if i < len(ro) else None
        if val is None:
            r = rg[i] if i < len(rg) else None
            val = (r[0] if r and r[0] == r[1] else f"({r[0]}-{r[1]})") if r else "#"
        i += 1
        if isinstance(val, float) and val.is_integer():
            val = int(val)
        return str(val)

    return re.sub(r"#", rep, k)


PV_SLOTS = [
    ("weapon1", "Waffe 1"), ("weapon2", "Waffe 2 / Offhand"), ("helmet", "Helm"),
    ("body", "Rüstung"), ("gloves", "Handschuhe"), ("boots", "Stiefel"),
    ("amulet", "Amulett"), ("ring1", "Ring 1"), ("ring2", "Ring 2"), ("belt", "Gürtel"),
    ("flask_life", "Lebensflask"), ("flask_mana", "Manaflask"),
    ("charm1", "Charm 1"), ("charm2", "Charm 2"), ("charm3", "Charm 3"),
]


class PoeVault:
    PLANNER = "https://www.poe-vault.com/poe2/tools/build-planner"

    def __init__(self, progress):
        self.progress = progress
        self.cfg = load_config()

    # Next.js server actions: their ids change with every site deploy, so
    # they are looked up by function name in the planner's JS chunks.
    def _discover_actions(self) -> dict:
        self.progress("Suche Planer-Schnittstelle von poe-vault ...")
        page = http_text(self.PLANNER)
        chunks = sorted(set(re.findall(r'(/poe2/_next/static/chunks/[^"\']+?\.js)', page)))
        found = {}
        want = ("loadBuildPlannerBuild", "fetchBuildPlannerAssets")
        for c in chunks:
            try:
                js = http_text("https://www.poe-vault.com" + c)
            except Exception:
                continue
            for aid, name in re.findall(
                r'createServerReference\)\("([0-9a-f]{40,})",[^)]*?"(\w+)"\)', js
            ):
                if name in want:
                    found[name] = aid
            if all(w in found for w in want):
                break
        if "loadBuildPlannerBuild" not in found:
            raise FetchError("poe-vault hat seine Seite geändert: Planer-Schnittstelle nicht gefunden.")
        self.cfg["poevault_actions"] = found
        save_config(self.cfg)
        return found

    def _action(self, name: str, args: list):
        for attempt in (0, 1):
            actions = self.cfg.get("poevault_actions") or {}
            if name not in actions or attempt == 1:
                actions = self._discover_actions()
            try:
                raw = http_text(
                    self.PLANNER,
                    data=json.dumps(args).encode(),
                    headers={
                        "Next-Action": actions[name],
                        "Accept": "text/x-component",
                        "Content-Type": "text/plain;charset=UTF-8",
                    },
                )
            except Exception:
                if attempt == 0:
                    continue
                raise
            for line in raw.splitlines():
                if line.startswith("1:"):
                    return json.loads(line[2:])
            if attempt == 1:
                raise FetchError("Unerwartete Antwort von poe-vault.")
        raise FetchError("poe-vault nicht erreichbar.")

    def latest_version(self) -> str | None:
        try:
            assets = self._action("fetchBuildPlannerAssets", [])
            return (assets.get("versionIndex") or [None])[-1]
        except Exception:
            return None

    def fetch(self, url: str) -> dict:
        q = parse_qs(urlparse(url).query)
        notes, title, uids = [], None, []
        if "uid" in q:
            uids = q["uid"][:1]
        else:
            self.progress("Lade Guide-Seite ...")
            page = http_text(url)
            uids = list(dict.fromkeys(re.findall(r"build-planner\?uid=([A-Za-z0-9_-]+)", page)))
            m = re.search(r"<title>(.*?)</title>", page, re.S)
            title = html.unescape(m.group(1)).split("|")[0].strip() if m else None
            notes = _guide_sections(page)
            if not uids:
                raise FetchError("Im Guide wurde kein Build-Planer gefunden.")
        variants, cls, asc, ver = [], None, None, None
        for uid in uids:
            self.progress(f"Lade Build {uid} ...")
            res = self._action("loadBuildPlannerBuild", [uid])
            if not res or not res.get("success"):
                raise FetchError(f"poe-vault liefert den Build {uid} nicht ({(res or {}).get('error')}).")
            b = res["build"]
            cls, asc, ver = cls or b.get("cls"), asc or b.get("asc"), ver or b.get("ver")
            self.progress("Lade Spieldaten (Gems, Passivbaum) ...")
            gd = gamedata.get(b.get("ver"))
            for v in b.get("vs", []):
                variants.append(self._variant(v, gd))
        return {
            "title": title or f"{slug_to_title(asc or '')} {slug_to_title(cls or '')} (poe-vault)",
            "source": "poe-vault",
            "cls": slug_to_title(cls or ""),
            "asc": slug_to_title(asc or ""),
            "ver": ver or gamedata.FALLBACK_VERSION,
            "notes": notes,
            "variants": variants,
        }

    def _variant(self, v: dict, gd) -> dict:
        gem_sets = []
        for s in v.get("s", []):
            links = []
            for slot in s.get("slots", []):
                if not slot:
                    continue
                head, *sups = slot
                if isinstance(head, str):
                    head = {"id": head}
                skill, label = gd.gem_name(head.get("id")), head.get("name")
                if "{0}" in skill:  # e.g. "Spectre: {0}" -> "Spectre: Plague Harvester"
                    skill, label = skill.replace("{0}", label or "?").strip(), None
                links.append({
                    "skill": skill,
                    "level": head.get("level"),
                    "label": label,
                    "supports": [gd.gem_name(x if isinstance(x, str) else x.get("id")) for x in sups if x],
                })
            gem_sets.append({"name": s.get("name") or "Gems", "links": links})

        trees = []
        for t in (v.get("t") or {}).get("ts", []):
            ids = [a[0] if isinstance(a, list) else a for a in t.get("an", [])]
            trees.append({
                "name": t.get("n") or "Baum",
                "order": [i for i in ids if gd.is_main_tree(i)],
                "asc": [i for i in ids if not gd.is_main_tree(i)],
                "attr": {str(k): val for k, val in (t.get("at") or {}).items()},
                "priority": [],
                "note": "",
            })

        g = v.get("g") or {}
        items = dict(g.get("s") or {})
        for set_name, ws in (g.get("ws") or {}).items():
            for k, it in (ws or {}).items():
                key = k if set_name == "set1" else f"{k}_{set_name}"
                items[key] = it
        gear = []
        order = [k for k, _ in PV_SLOTS] + sorted(k for k in items if k not in dict(PV_SLOTS))
        labels = dict(PV_SLOTS)
        for key in order:
            it = items.get(key)
            if not it:
                continue
            base_key = key.split("_set")[0]
            label = labels.get(base_key, slug_to_title(base_key))
            if "_set" in key:
                label += " (Set " + key.rsplit("set", 1)[1] + ")"
            mods = []
            m = it.get("m") or {}
            for kind, tag in (("enchant", "Enchant"), ("implicit", "Implizit"), ("fractured", "Fractured"),
                              ("explicit", ""), ("crafted", "Crafted"), ("desecrated", "Desecrated")):
                for mod in m.get(kind) or []:
                    txt = _fill_template(mod)
                    mods.append(f"{txt}  [{tag}]" if tag else txt)
            gear.append({
                "slot": label,
                "name": it.get("n") or it.get("b") or "",
                "base": it.get("b") or "",
                "rarity": it.get("r") or "",
                "mods": mods,
                "runes": [slug_to_title(r) for r in it.get("rs") or [] if r],
                "note": "",
            })
        return {"name": v.get("n") or "Build", "gem_sets": gem_sets, "trees": trees, "gear": gear, "notes": []}


# ================================================================ mobalytics
def fetch_with_webview(url: str, kind: str) -> str:
    """Run webfetch.py in its own process (pywebview needs a main thread)."""
    fd, out = tempfile.mkstemp(suffix=".json", prefix="poe2ov-")
    os.close(fd)
    storage = str(data_dir() / "webview")
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--webview-fetch", url, kind, out, storage]
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        cmd = [sys.executable, os.path.join(here, "webfetch.py"), url, kind, out, storage]
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    try:
        subprocess.run(cmd, timeout=150, creationflags=flags)
        with open(out, encoding="utf-8") as f:
            res = json.load(f)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        raise FetchError(f"Seite konnte nicht geladen werden: {e}")
    finally:
        try:
            os.remove(out)
        except OSError:
            pass
    if not res.get("ok"):
        raise FetchError(res.get("error") or "Seite konnte nicht geladen werden.")
    return res["data"]


MB_SLOTS = [
    ("mainHand", "Waffe"), ("offHand", "Offhand"), ("helmet", "Helm"), ("body", "Rüstung"),
    ("gloves", "Handschuhe"), ("boots", "Stiefel"), ("amulet", "Amulett"),
    ("leftRing", "Ring 1"), ("rightRing", "Ring 2"), ("extraRing", "Ring 3"), ("belt", "Gürtel"),
    ("flask1", "Flask 1"), ("flask2", "Flask 2"),
    ("charm1", "Charm 1"), ("charm2", "Charm 2"), ("charm3", "Charm 3"),
    ("charm4", "Charm 4"), ("charm5", "Charm 5"), ("charm6", "Charm 6"),
]


def _node_id(slug: str) -> int | None:
    m = re.search(r"(\d+)$", slug or "")
    return int(m.group(1)) if m else None


class Mobalytics:
    def __init__(self, progress):
        self.progress = progress

    def fetch(self, url: str) -> dict:
        self.progress("Öffne mobalytics im eingebetteten Edge-Fenster ...")
        raw = fetch_with_webview(url, "mobalytics")
        doc = None
        for q in json.loads(raw):
            try:
                d = q["state"]["data"][0]["game"]["documents"]["userGeneratedDocumentBySlug"]["data"]
            except (KeyError, IndexError, TypeError):
                continue
            if d:
                doc = d
        if not doc:
            raise FetchError("Auf der Seite wurde kein Build gefunden.")
        self.progress("Lade Spieldaten (Gems, Passivbaum) ...")
        ver = PoeVault(self.progress).latest_version()
        gd = gamedata.get(ver)

        content = {c.get("id"): c for c in doc.get("content") or []}
        variant_meta = {}
        for c in content.values():
            for cv in (c.get("data") or {}).get("childrenVariants") or []:
                variant_meta[cv.get("id")] = cv

        tags = (doc.get("tags") or {}).get("data") or []
        cls = next((t.get("name") for t in tags if t.get("groupSlug") == "class"), "")
        asc = next((t.get("name") for t in tags if t.get("groupSlug") == "ascendancy"), "")
        d = doc.get("data") or {}

        notes = []
        for c in content.values():
            if c.get("__typename", "").startswith("NgfDocumentCmWidgetRichText"):
                text = lexical_text((c.get("data") or {}).get("simplifiedContent"))
                if text:
                    notes.append({"title": (c.get("data") or {}).get("title") or "Notiz", "text": text})
        quests = ((d.get("questRewards") or {}).get("quests")) or []
        if quests:
            lines = []
            for q in quests:
                qq, rw = q.get("quest") or {}, q.get("reward") or {}
                lines.append(f"• {qq.get('act', '')} – {qq.get('area', '')}: {qq.get('name', '')}\n"
                             f"    → {rw.get('bakedDescription') or rw.get('name', '')}")
            notes.append({"title": "Quest-Belohnungen", "text": "\n".join(lines)})
        if d.get("pobCode"):
            notes.append({"title": "Path of Building Code", "text": d["pobCode"]})

        variants = []
        for v in (d.get("buildVariants") or {}).get("values") or []:
            meta = variant_meta.get(v.get("id"), {})
            variants.append(self._variant(v, meta, content, gd))
        return {
            "title": d.get("name") or doc.get("slugifiedName") or "mobalytics Build",
            "source": "mobalytics",
            "cls": cls,
            "asc": asc,
            "ver": gd.version,
            "notes": notes,
            "variants": variants,
        }

    def _variant(self, v, meta, content, gd) -> dict:
        # Author notes of this variant's widgets (gems / tree / gear).
        widget_notes = {"gems": [], "tree": [], "gear": [], "other": []}
        for wid in meta.get("childrenIds") or []:
            w = content.get(wid) or {}
            t, wd = w.get("__typename", ""), w.get("data") or {}
            for key, val in wd.items():
                if key.startswith("description") and isinstance(val, dict):
                    text = lexical_text(val)
                    if not text:
                        continue
                    bucket = ("gems" if "SkillGems" in t else "tree" if "PassiveTree" in t
                              else "gear" if "Equipment" in t else "other")
                    widget_notes[bucket].append(text)

        sg = v.get("skillGems") or {}
        links = []
        for g in sg.get("gems") or []:
            a = g.get("activeSkill") or {}
            links.append({
                "skill": a.get("name") or gd.gem_name_by_slug(a.get("gemSlug", "")),
                "level": a.get("level"),
                "label": None,
                "supports": [gd.gem_name_by_slug(s.get("gemSlug", "")) for s in g.get("subSkills") or []],
            })
        gem_sets = [{"name": "Skills", "links": links}]
        prio = sg.get("priorityGems") or []
        if prio:
            gem_sets.append({"name": "Gem-Priorität (Reihenfolge)", "links": [
                {"skill": p.get("name") or gd.gem_name_by_slug(p.get("gemSlug", "")), "level": None,
                 "label": f"für {gd.gem_name_by_slug(p['parentActiveSkillGemSlug'])}"
                 if p.get("parentActiveSkillGemSlug") else None, "supports": []}
                for p in prio]})

        pt = v.get("passiveTree") or {}
        main = pt.get("mainTree") or {}
        sel = [n for n in (_node_id(s) for s in main.get("selectedSlugs") or []) if n is not None]
        prio_nodes = [n for n in (_node_id(p.get("slug")) for p in main.get("priorityList") or []) if n is not None]
        for key in ("set1Tree", "set2Tree", "set3Tree"):
            sel += [n for n in (_node_id(s) for s in ((pt.get(key) or {}).get("selectedSlugs") or [])) if n]
        at = pt.get("ascendancyTree") or {}
        asc_sel = [n for n in (_node_id(s) for s in at.get("selectedSlugs") or []) if n is not None]
        asc_prio = [n for n in (_node_id(p.get("slug")) for p in at.get("priorityList") or []) if n is not None]
        asc_order = route_order(gd, asc_sel + asc_prio, asc_prio, asc=True)
        attr = {}
        for a in pt.get("attributeNodes") or []:
            nid = _node_id(a.get("nodeSlug"))
            if nid is not None:
                attr[str(nid)] = {"str": "strength", "dex": "dexterity", "int": "intelligence"}.get(a.get("attribute"), a.get("attribute"))
                sel.append(nid)
        jewels = [f"{slug_to_title(j.get('jewelSlug', ''))} → Sockel {_node_id(j.get('nodeSlug'))}"
                  for j in pt.get("jewels") or []]
        note = "\n\n".join(widget_notes["tree"] + (["Juwelen:\n" + "\n".join(jewels)] if jewels else []))
        trees = [{
            "name": "Passivbaum",
            "order": route_order(gd, sel, prio_nodes),
            "asc": asc_order,
            "attr": attr,
            "priority": prio_nodes,
            "note": note,
        }]

        eq = v.get("equipment") or {}
        gear = []
        for key, label in MB_SLOTS:
            slot = eq.get(key)
            if not slot:
                continue
            entries = [(label, slot)]
            if "set1" in slot or "set2" in slot:
                entries = [(f"{label} (Set {i})", slot.get(f"set{i}")) for i in (1, 2, 3)]
            for lab, s in entries:
                if not s or not s.get("commonItem"):
                    continue
                it = s["commonItem"]
                mods = []
                for e in it.get("explicitDescriptions") or []:
                    desc = e.get("description") if isinstance(e, dict) else str(e)
                    tags = (e.get("modifiers") or []) if isinstance(e, dict) else []
                    must = isinstance(e, dict) and e.get("mustHave")
                    mods.append(desc + (f"  [{', '.join(tags)}]" if tags else "") + ("  ★" if must else ""))
                note = ""
                if s.get("anointment"):
                    note = "Anoint: " + slug_to_title(s["anointment"].get("slug", "").replace("anointment-", "").split("_")[-1])
                gear.append({
                    "slot": lab,
                    "name": it.get("name") or slug_to_title(it.get("slug", "")),
                    "base": "",
                    "rarity": "unique" if it.get("isUnique") else "",
                    "mods": mods,
                    "runes": [slug_to_title(r.get("slug", "")) for r in s.get("runes") or []],
                    "note": note,
                })
        vnotes = []
        if (meta.get("description") or {}).get("value"):
            vnotes.append({"title": "Variante", "text": lexical_text(meta["description"])})
        for bucket, title in (("gems", "Gems"), ("gear", "Ausrüstung"), ("other", "Weitere Hinweise")):
            if widget_notes[bucket]:
                vnotes.append({"title": f"Hinweise: {title}", "text": "\n\n".join(widget_notes[bucket])})
        return {"name": meta.get("title") or "Variante", "gem_sets": gem_sets, "trees": trees,
                "gear": gear, "notes": vnotes}
