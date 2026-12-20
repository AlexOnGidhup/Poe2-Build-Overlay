"""Game data (gem names, passive tree) from the public data files the
poe-vault planner uses itself. Downloaded once per game version, cached
in the portable data folder."""
import json
import re

from common import data_dir, http, load_json, save_json

BASE = "https://static.icy-veins.com/wp/static/poe/data/{ver}/{name}.json"
FALLBACK_VERSION = "1.0.0.2"


def _gem_key(gem_id: str) -> str:
    return (gem_id or "").rsplit("/", 1)[-1].lower()


def _slug_key(slug: str) -> str:
    # "tasalio-s-rhythm" and "tasalios-rhythm" must meet.
    return re.sub(r"[^a-z0-9]", "", (slug or "").lower())


def _pretty_gem_id(gem_id: str) -> str:
    k = (gem_id or "").rsplit("/", 1)[-1]
    k = re.sub(r"^(SkillGem|SupportGem|Gem)", "", k)
    k = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", k)
    for word, num in ((" Two", " II"), (" Three", " III"), (" Four", " IV")):
        if k.endswith(word):
            k = k[: -len(word)] + num
    return k.strip() or gem_id


class GameData:
    def __init__(self, version: str):
        self.version = version or FALLBACK_VERSION
        self.gems_by_key: dict[str, str] = {}
        self.gems_by_slug: dict[str, str] = {}
        self.nodes: dict[int, dict] = {}
        self._load()

    # ------------------------------------------------------------------ load
    def _download(self, name: str):
        url = BASE.format(ver=self.version, name=name)
        return json.loads(http(url, timeout=60))

    def _load(self):
        cache = data_dir() / "cache" / f"gamedata2-{self.version}.json"
        slim = load_json(cache, None)
        if not slim:
            slim = self._build_slim()
            save_json(cache, slim)
        self.gems_by_key = slim["gems_by_key"]
        self.gems_by_slug = slim["gems_by_slug"]
        self.nodes = {int(k): v for k, v in slim["nodes"].items()}

    def _build_slim(self) -> dict:
        gems_by_key, gems_by_slug = {}, {}
        for name in ("skill_gems", "support_gems"):
            for g in self._download(name):
                gems_by_key[_gem_key(g.get("id"))] = g.get("name")
                if g.get("slug"):
                    gems_by_slug[_slug_key(g["slug"])] = g.get("name")
        tree = self._download("passive_tree")
        nodes = {}

        def add(n, asc_name=None):
            t = n.get("type", "")
            if asc_name is None and (t.startswith("ascendancy") or n.get("ascendancies")):
                # oracle/ascendancy nodes that live in the main dict
                asc_name = "?"
            nodes[str(n["id"])] = {
                "n": n.get("name") or "",
                "t": t.replace("_node", ""),
                "x": round(n.get("x") or 0, 1),
                "y": round(n.get("y") or 0, 1),
                "s": n.get("stats") or [],
                "c": [c["id"] for c in n.get("connections") or []],
                "a": asc_name,
                "st": str(n.get("passive_skill_id") or "").endswith("Start"),
            }

        for n in tree["nodes"].values():
            add(n)
        for cls in tree.get("classes", []):
            for asc in cls.get("ascendancies", []):
                for n in asc.get("nodes", {}).values():
                    add(n, asc.get("name"))
        return {"version": self.version, "gems_by_key": gems_by_key,
                "gems_by_slug": gems_by_slug, "nodes": nodes}

    # --------------------------------------------------------------- lookups
    def gem_name(self, gem_id: str) -> str:
        return self.gems_by_key.get(_gem_key(gem_id)) or _pretty_gem_id(gem_id)

    def gem_name_by_slug(self, slug: str) -> str:
        if _slug_key(slug) in self.gems_by_slug:
            return self.gems_by_slug[_slug_key(slug)]
        from common import slug_to_title
        return slug_to_title(slug)

    def node(self, nid: int) -> dict:
        from i18n import t
        return self.nodes.get(int(nid)) or {"n": t("node.unknown", id=nid), "t": "normal", "x": 0, "y": 0, "s": [], "c": [], "a": None}

    def is_main_tree(self, nid: int) -> bool:
        n = self.nodes.get(int(nid))
        return bool(n) and not n.get("a") and not n["t"].startswith("ascendancy")

    def neighbours(self) -> dict[int, set]:
        if not hasattr(self, "_adj"):
            adj: dict[int, set] = {}
            for nid, n in self.nodes.items():
                for c in n["c"]:
                    adj.setdefault(nid, set()).add(c)
                    adj.setdefault(c, set()).add(nid)
            self._adj = adj
        return self._adj


_cache: dict[str, GameData] = {}


def get(version: str | None) -> GameData:
    v = version or FALLBACK_VERSION
    if v not in _cache:
        try:
            _cache[v] = GameData(v)
        except Exception:
            if v == FALLBACK_VERSION:
                raise
            _cache[v] = get(FALLBACK_VERSION)
    return _cache[v]
