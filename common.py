"""Shared helpers: portable data folder, config, HTTP."""
import gzip
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

APP_NAME = "PoE2BuildOverlay"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 PoE2BuildOverlay/1.0"
)


def app_dir() -> Path:
    """Folder the program lives in (next to the .exe when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_dir() -> Path:
    """Everything the tool writes stays next to the program: portable."""
    d = app_dir() / f"{APP_NAME}-data"
    for sub in ("builds", "cache", "webview"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


DEFAULT_CONFIG = {
    "language": "en",  # "en" or "de"
    "opacity": 0.88,
    "font_size": 10,
    "geometry": "440x620+40+120",
    "compact_geometry": "520x92+40+40",
    "hotkeys": {
        "toggle_visible": "ctrl+shift+F1",
        "toggle_clickthrough": "ctrl+shift+F2",
        "toggle_compact": "ctrl+shift+F3",
        "check_next": "ctrl+shift+F4",
    },
    "last_build": None,
    "game_data_version": None,
    "poevault_actions": {},
}


def load_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    stored = load_json(data_dir() / "config.json", {})
    for k, v in stored.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def save_config(cfg: dict) -> None:
    save_json(data_dir() / "config.json", cfg)


def http(url: str, data: bytes | None = None, headers: dict | None = None, timeout=30) -> bytes:
    h = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return body


def http_text(url: str, **kw) -> str:
    return http(url, **kw).decode("utf-8", errors="replace")


def slug_to_title(slug: str) -> str:
    s = re.sub(r"^(node-|anointment-)", "", slug or "")
    words = re.split(r"[-_ ]+", s)
    roman = {"ii": "II", "iii": "III", "iv": "IV", "i": "I"}
    return " ".join(roman.get(w.lower(), w[:1].upper() + w[1:]) for w in words if w)


def lexical_text(node) -> str:
    """Plain text from mobalytics' Lexical rich-text JSON."""
    if not node:
        return ""
    if isinstance(node, dict) and "value" in node and "root" not in node:
        node = node.get("value")
    if not node:
        return ""
    out: list[str] = []

    def walk(n):
        if isinstance(n, list):
            for c in n:
                walk(c)
            return
        if not isinstance(n, dict):
            return
        t = n.get("type")
        if t == "text":
            out.append(n.get("text", ""))
        elif t == "static-data-widget":
            out.append(n.get("label") or slug_to_title(n.get("id", "")))
        elif t == "linebreak":
            out.append("\n")
        walk(n.get("children") or [])
        if t in ("paragraph", "heading", "listitem", "quote"):
            out.append("\n")

    walk(node.get("root", node) if isinstance(node, dict) else node)
    text = "".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
