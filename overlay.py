"""PoE2 Build Overlay - entry point.

    PoE2BuildOverlay.exe                    start the overlay
    PoE2BuildOverlay.exe --webview-fetch .. (internal: page loader process)
"""
import sys

if len(sys.argv) > 1 and sys.argv[1] == "--webview-fetch":
    import webfetch
    sys.exit(webfetch.run(*sys.argv[2:6]))

import ctypes
import os
import queue
import threading
import tkinter as tk
import traceback
from ctypes import wintypes
from tkinter import messagebox, ttk

import gamedata
import sources
import i18n
from common import data_dir, load_config, load_json, save_config, save_json
from i18n import t, tr

# ---------------------------------------------------------------- colours
BG = "#14110d"
BG2 = "#1e1a14"
BG3 = "#2a241b"
FG = "#d8cfbf"
DIM = "#8a8170"
GOLD = "#c8a96a"
GOLD_HI = "#ffd27a"
GREEN = "#6fbf6f"
RED = "#e05a45"
RARITY = {"unique": "#d27c3a", "rare": "#e6d75a", "magic": "#8a8cff", "normal": "#c8c8c8"}
ATTR_SHORT = {"strength": "Str", "dexterity": "Dex", "intelligence": "Int"}

user32 = ctypes.windll.user32
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WM_HOTKEY = 0x0312
MODS = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
MOD_NOREPEAT = 0x4000
VK_NAMES = {
    "space": 0x20, "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "insert": 0x2D, "delete": 0x2E,
    "numpad0": 0x60, "numpad1": 0x61, "numpad2": 0x62, "numpad3": 0x63, "numpad4": 0x64,
    "numpad5": 0x65, "numpad6": 0x66, "numpad7": 0x67, "numpad8": 0x68, "numpad9": 0x69,
    "pause": 0x13, "scrolllock": 0x91,
}


def parse_hotkey(text: str):
    mods, vk = 0, None
    for part in text.replace(" ", "").split("+"):
        p = part.lower()
        if p in MODS:
            mods |= MODS[p]
        elif p.startswith("f") and p[1:].isdigit():
            vk = 0x70 + int(p[1:]) - 1
        elif p in VK_NAMES:
            vk = VK_NAMES[p]
        elif len(p) == 1 and p.isalnum():
            vk = ord(p.upper())
    if vk is None:
        raise ValueError(f"Unbekannte Taste in '{text}'")
    return mods | MOD_NOREPEAT, vk


class HotkeyThread(threading.Thread):
    """Global hotkeys (work while PoE2 has focus) via RegisterHotKey."""

    def __init__(self, bindings: dict, out: queue.Queue):
        super().__init__(daemon=True)
        self.bindings, self.out, self.failed = bindings, out, []

    def run(self):
        names = []
        for name, combo in self.bindings.items():
            try:
                mods, vk = parse_hotkey(combo)
            except ValueError:
                self.failed.append(combo)
                continue
            names.append(name)
            if not user32.RegisterHotKey(None, len(names), mods, vk):
                self.failed.append(combo)
        self.out.put(("hotkeys_ready", self.failed))
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and 1 <= msg.wParam <= len(names):
                self.out.put(("hotkey", names[msg.wParam - 1]))


# ------------------------------------------------------------- tree steps
def make_steps(gd, order, attr, asc=False):
    """Group an allocation order into steps that each end at a notable."""
    big = ("ascendancy_notable",) if asc else ("notable", "keystone", "jewel_socket")
    steps, pending = [], []
    for nid in order:
        n = gd.node(nid)
        if n["t"] in big:
            steps.append({"key": f"{'a' if asc else 'm'}{nid}", "target": nid, "nodes": pending + [nid]})
            pending = []
        else:
            pending.append(nid)
    if pending:
        steps.append({"key": f"{'a' if asc else 'm'}rest", "target": None, "nodes": pending})
    for s in steps:
        smalls = [x for x in s["nodes"] if x != s["target"]]
        picks = {}
        for x in smalls:
            a = attr.get(str(x))
            if a:
                picks[ATTR_SHORT.get(a, a)] = picks.get(ATTR_SHORT.get(a, a), 0) + 1
        s["smalls"] = smalls
        s["picks"] = picks
    return steps


# ===================================================================== app
class Overlay:
    def __init__(self):
        self.cfg = load_config()
        self.ddir = data_dir()
        self.progress = load_json(self.ddir / "progress.json", {})
        self.events: queue.Queue = queue.Queue()
        self.build = None
        self.gd = None
        self.variant_idx = 0
        self.tree_idx = 0
        self.steps_main, self.steps_asc = [], []
        self.clickthrough = False
        self.compact = False
        self.visible = True
        self._map_info = None
        self._wset = {}
        self._map_size = None
        self.k, self.ox, self.oy = 1.0, 0.0, 0.0

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(t("app.title"))
        self.test_mode = bool(os.environ.get("POE2OV_TEST"))
        self.root.overrideredirect(True)
        if not self.test_mode:
            self.root.attributes("-topmost", True)
            self.root.attributes("-alpha", self.cfg["opacity"])
        self.root.configure(bg=BG)
        self.font = ("Segoe UI", self.cfg["font_size"])
        self.font_b = ("Segoe UI Semibold", self.cfg["font_size"])
        self.font_s = ("Segoe UI", max(7, self.cfg["font_size"] - 1))
        self._style()
        self._build_ui()
        self.root.geometry(self.cfg["geometry"])
        self.root.deiconify()
        if self.test_mode:
            # off-screen, opaque, no hotkeys: for automated screenshots only
            self.root.geometry(os.environ["POE2OV_TEST"])
        else:
            self.root.after(50, self._apply_exstyle)
            HotkeyThread(self.cfg["hotkeys"], self.events).start()
        self.root.after(100, self._poll_events)
        self.root.after(2000, self._keep_on_top)
        self._refresh_build_list(select=self.cfg.get("last_build"))

    # ---------------------------------------------------------------- style
    def _style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, fieldbackground=BG2, font=self.font,
                     bordercolor=BG3, lightcolor=BG3, darkcolor=BG3, troughcolor=BG2)
        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(2, 2, 2, 0))
        st.configure("TNotebook.Tab", background=BG2, foreground=DIM, padding=(10, 3))
        st.map("TNotebook.Tab", background=[("selected", BG3)], foreground=[("selected", GOLD)])
        st.configure("TCombobox", fieldbackground=BG2, background=BG3, foreground=FG, arrowcolor=GOLD)
        st.map("TCombobox", fieldbackground=[("readonly", BG2)], foreground=[("readonly", FG)],
               selectbackground=[("readonly", BG2)], selectforeground=[("readonly", GOLD)])
        st.configure("Treeview", background=BG, fieldbackground=BG, foreground=FG, borderwidth=0,
                     rowheight=int(self.cfg["font_size"] * 2.2))
        st.map("Treeview", background=[("selected", BG3)], foreground=[("selected", GOLD_HI)])
        st.configure("Vertical.TScrollbar", background=BG3, arrowcolor=GOLD, troughcolor=BG)
        st.configure("TPanedwindow", background=BG3)
        self.root.option_add("*TCombobox*Listbox.background", BG2)
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", BG3)
        self.root.option_add("*TCombobox*Listbox.selectForeground", GOLD_HI)

    def _btn(self, parent, text, cmd, tip=None):
        b = tk.Label(parent, text=text, bg=BG2, fg=GOLD, font=self.font_b, padx=6, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: (b.configure(fg=GOLD_HI), self._status(tip) if tip else None))
        b.bind("<Leave>", lambda e: b.configure(fg=GOLD))
        return b

    # ------------------------------------------------------------------- ui
    def _build_ui(self):
        self.full = tk.Frame(self.root, bg=BG, highlightthickness=1, highlightbackground=BG3)
        self.full.pack(fill="both", expand=True)

        head = tk.Frame(self.full, bg=BG2)
        head.pack(fill="x")
        self.title_lbl = tk.Label(head, text=t("app.title"), bg=BG2, fg=GOLD, font=self.font_b, anchor="w", padx=6)
        hk = self.cfg["hotkeys"]
        for text, cmd, tip in (
            ("✕", self.quit, t("tip.quit")),
            ("—", self.toggle_visible, t("tip.hide", key=hk["toggle_visible"])),
            ("▭", self.toggle_compact, t("tip.compact", key=hk["toggle_compact"])),
            ("🔒", self.toggle_clickthrough, t("tip.clickthrough", key=hk["toggle_clickthrough"])),
            ("◐", self.cycle_opacity, t("tip.opacity")),
            (i18n.language().upper(), self.toggle_language, t("tip.language")),
            ("＋", self.open_import, t("tip.import")),
        ):
            self._btn(head, text, cmd, tip).pack(side="right")
        # packed after the buttons so a long title can't push them out
        self.title_lbl.pack(side="left", fill="x", expand=True)
        for w in (head, self.title_lbl):
            self._make_draggable(w)

        sel = tk.Frame(self.full, bg=BG)
        sel.pack(fill="x", padx=4, pady=(4, 2))
        self.build_cb = ttk.Combobox(sel, state="readonly")
        self.build_cb.pack(side="left", fill="x", expand=True)
        self.build_cb.bind("<<ComboboxSelected>>", lambda e: self._on_build_selected())
        self._btn(sel, "⟳", self.refetch, t("tip.refetch")).pack(side="left", padx=(3, 0))
        self._btn(sel, "🗑", self.delete_build, t("tip.delete")).pack(side="left", padx=(3, 0))
        sel2 = tk.Frame(self.full, bg=BG)
        sel2.pack(fill="x", padx=4, pady=(0, 4))
        self.variant_cb = ttk.Combobox(sel2, state="readonly")
        self.variant_cb.pack(side="left", fill="x", expand=True)
        self.variant_cb.bind("<<ComboboxSelected>>", lambda e: self._on_variant_selected())
        self.tree_cb = ttk.Combobox(sel2, state="readonly", width=26)
        self.tree_cb.bind("<<ComboboxSelected>>", lambda e: self._on_tree_selected())

        self.nb = ttk.Notebook(self.full)
        self.nb.pack(fill="both", expand=True, padx=2)
        self._build_tree_tab()
        self.gems_txt = self._text_tab(t("tab.gems"))
        self.gear_txt = self._text_tab(t("tab.gear"))
        self.notes_txt = self._text_tab(t("tab.notes"))

        foot = tk.Frame(self.full, bg=BG2)
        foot.pack(fill="x", side="bottom")
        self.status_lbl = tk.Label(foot, text="", bg=BG2, fg=DIM, font=self.font_s, anchor="w", padx=6)
        self.status_lbl.pack(side="left", fill="x", expand=True)
        grip = tk.Label(foot, text="◢", bg=BG2, fg=DIM, cursor="size_nw_se")
        grip.pack(side="right")
        grip.bind("<ButtonPress-1>", self._resize_start)
        grip.bind("<B1-Motion>", self._resize_move)

        # compact strip
        self.compact_frame = tk.Frame(self.root, bg=BG, highlightthickness=1, highlightbackground=BG3)
        top = tk.Frame(self.compact_frame, bg=BG2)
        top.pack(fill="x")
        self.c_title = tk.Label(top, text="", bg=BG2, fg=GOLD, font=self.font_s, anchor="w", padx=4)
        self.c_title.pack(side="left", fill="x", expand=True)
        self._btn(top, "▭", self.toggle_compact, t("tip.full")).pack(side="right")
        for w in (top, self.c_title):
            self._make_draggable(w)
        row = tk.Frame(self.compact_frame, bg=BG)
        row.pack(fill="x", padx=4, pady=2)
        self._btn(row, "✓", self.check_next, t("tip.check_next", key=hk["check_next"])).pack(side="left")
        self.c_main = tk.Label(row, text="", bg=BG, fg=FG, font=self.font_b, anchor="w", justify="left")
        self.c_main.pack(side="left", fill="x", expand=True, padx=4)
        self.c_asc = tk.Label(self.compact_frame, text="", bg=BG, fg=DIM, font=self.font_s, anchor="w", padx=6)
        for lbl, asc in ((self.c_main, False), (self.c_asc, True)):
            lbl.configure(cursor="hand2")
            lbl.bind("<Button-1>", lambda e, a=asc: self._copy_next(a))
        self.c_asc.pack(fill="x")

    def _text_tab(self, name):
        f = tk.Frame(self.nb, bg=BG)
        txt = tk.Text(f, bg=BG, fg=FG, font=self.font, wrap="word", borderwidth=0, highlightthickness=0,
                    padx=6, pady=4, cursor="arrow", insertwidth=0)
        sb = ttk.Scrollbar(f, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("h1", foreground=GOLD, font=(self.font_b[0], self.cfg["font_size"] + 1), spacing1=8, spacing3=2)
        txt.tag_configure("h2", foreground=GOLD, font=self.font_b, spacing1=6)
        txt.tag_configure("skill", foreground=GOLD_HI, font=self.font_b)
        txt.tag_configure("sup", foreground=FG)
        txt.tag_configure("dim", foreground=DIM, font=self.font_s)
        txt.tag_configure("mod", foreground="#9db4d6", lmargin1=14, lmargin2=14)
        txt.tag_configure("note", foreground=DIM, lmargin1=8, lmargin2=8)
        txt.tag_bind("copyable", "<Enter>", lambda e: txt.configure(cursor="hand2"))
        txt.tag_bind("copyable", "<Leave>", lambda e: txt.configure(cursor="arrow"))
        for r, c in RARITY.items():
            txt.tag_configure(r, foreground=c, font=self.font_b, spacing1=6)
        txt.configure(state="disabled")
        self.nb.add(f, text=name)
        return txt

    def _build_tree_tab(self):
        f = tk.Frame(self.nb, bg=BG)
        pw = ttk.Panedwindow(f, orient="vertical")
        pw.pack(fill="both", expand=True)
        mapf = tk.Frame(pw, bg=BG)
        self.canvas = tk.Canvas(mapf, bg="#0c0a08", highlightthickness=0, height=220)
        self.canvas.pack(fill="both", expand=True)
        self.detail = tk.Label(mapf, text="", bg=BG, fg=DIM, font=self.font_s, anchor="w", justify="left",
                               wraplength=400, padx=4)
        self.detail.pack(fill="x")
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<ButtonPress-1>", self._pan_start)
        self.canvas.bind("<B1-Motion>", self._pan_move)
        self.canvas.bind("<ButtonRelease-1>", self._map_click)
        self.canvas.bind("<MouseWheel>", self._zoom)
        pw.add(mapf, weight=2)

        listf = tk.Frame(pw, bg=BG)
        self.steps_tv = ttk.Treeview(listf, show="tree", selectmode="browse")
        sb = ttk.Scrollbar(listf, orient="vertical", command=self.steps_tv.yview)
        self.steps_tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.steps_tv.pack(side="left", fill="both", expand=True)
        self.steps_tv.tag_configure("done", foreground=GREEN)
        self.steps_tv.tag_configure("next", foreground=GOLD_HI, font=self.font_b)
        self.steps_tv.tag_configure("todo", foreground=FG)
        self.steps_tv.tag_configure("head", foreground=GOLD, font=self.font_b)
        self.steps_tv.bind("<<TreeviewSelect>>", lambda e: self._on_step_select())
        self.steps_tv.bind("<Double-1>", lambda e: self._toggle_selected())
        self.steps_tv.bind("<Button-1>", self._on_step_click)
        pw.add(listf, weight=3)
        self.nb.add(f, text=t("tab.tree"))

    # ------------------------------------------------------------- windowing
    def _make_draggable(self, w):
        w.bind("<ButtonPress-1>", self._drag_start)
        w.bind("<B1-Motion>", self._drag_move)
        w.bind("<ButtonRelease-1>", lambda e: self._save_geometry())

    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _resize_start(self, e):
        self._rs = (e.x_root, e.y_root, self.root.winfo_width(), self.root.winfo_height())

    def _resize_move(self, e):
        x0, y0, w0, h0 = self._rs
        w, h = max(300, w0 + e.x_root - x0), max(250, h0 + e.y_root - y0)
        self.root.geometry(f"{w}x{h}")
        self._save_geometry_later()

    def _save_geometry_later(self):
        if getattr(self, "_geo_job", None):
            self.root.after_cancel(self._geo_job)
        self._geo_job = self.root.after(600, self._save_geometry)

    def _save_geometry(self):
        key = "compact_geometry" if self.compact else "geometry"
        self.cfg[key] = self.root.geometry()
        save_config(self.cfg)

    def _hwnd(self):
        return int(self.root.wm_frame(), 16)

    def _apply_exstyle(self):
        hwnd = self._hwnd()
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if self.clickthrough:
            style |= WS_EX_TRANSPARENT
        else:
            style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        self.root.attributes("-alpha", self.cfg["opacity"])

    def _keep_on_top(self):
        if self.visible and not self.test_mode:
            self.root.attributes("-topmost", True)
            self.root.lift()
        self.root.after(2000, self._keep_on_top)

    def _status(self, text, ms=6000):
        self.status_lbl.configure(text=text or "")
        if getattr(self, "_st_job", None):
            self.root.after_cancel(self._st_job)
        if text:
            self._st_job = self.root.after(ms, lambda: self.status_lbl.configure(text=""))

    # --------------------------------------------------------------- toggles
    def toggle_visible(self):
        self.visible = not self.visible
        if self.visible:
            self.root.deiconify()
            self.root.after(50, self._apply_exstyle)
        else:
            self.root.withdraw()

    def toggle_clickthrough(self):
        self.clickthrough = not self.clickthrough
        self._apply_exstyle()
        hk = self.cfg["hotkeys"]["toggle_clickthrough"]
        msg = t("st.clickthrough_on", key=hk) if self.clickthrough else t("st.clickthrough_off")
        self._status(msg)
        self.c_title.configure(text=self._compact_title())

    def toggle_compact(self):
        self._save_geometry()
        self.compact = not self.compact
        if self.compact:
            self.full.pack_forget()
            self.compact_frame.pack(fill="both", expand=True)
            self.root.geometry(self.cfg["compact_geometry"])
        else:
            self.compact_frame.pack_forget()
            self.full.pack(fill="both", expand=True)
            self.root.geometry(self.cfg["geometry"])
        self._update_compact()

    def toggle_language(self):
        langs = i18n.LANGUAGES
        new = langs[(langs.index(i18n.language()) + 1) % len(langs)]
        i18n.set_language(new)
        self.cfg["language"] = new
        save_config(self.cfg)
        # Rebuild every widget in the new language, keep build and tab.
        tab = self.nb.index(self.nb.select())
        sel = self.cfg.get("last_build")
        self.full.destroy()
        self.compact_frame.destroy()
        self._map_size = None  # redraw the map once the new canvas has its size
        self._build_ui()
        if self.compact:
            self.full.pack_forget()
            self.compact_frame.pack(fill="both", expand=True)
        self._refresh_build_list(select=sel)
        if self.build:
            self.nb.select(tab)

    def cycle_opacity(self):
        levels = [0.95, 0.85, 0.7, 0.55]
        cur = self.cfg["opacity"]
        nxt = next((l for l in levels if l < cur - 0.01), levels[0])
        self.cfg["opacity"] = nxt
        self.root.attributes("-alpha", nxt)
        save_config(self.cfg)
        self._status(t("st.opacity", pct=int(nxt * 100)))

    def quit(self):
        self._save_geometry()
        self.root.destroy()

    # ----------------------------------------------------------------- events
    def _poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "hotkey":
                    {"toggle_visible": self.toggle_visible,
                     "toggle_clickthrough": self.toggle_clickthrough,
                     "toggle_compact": self.toggle_compact,
                     "check_next": self.check_next}.get(payload, lambda: None)()
                elif kind == "hotkeys_ready" and payload:
                    self._status(t("st.hotkey_failed", keys=", ".join(payload)), 12000)
                elif kind == "call":
                    payload()
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)

    # ----------------------------------------------------------------- builds
    def _build_files(self):
        out = []
        for p in sorted((self.ddir / "builds").glob("*.json")):
            b = load_json(p, None)
            if b and b.get("variants"):
                out.append((p.stem, f"{b.get('title', p.stem)}  [{b.get('source', '')}]"))
        return out

    def _refresh_build_list(self, select=None):
        self._builds = self._build_files()
        self.build_cb["values"] = [label for _, label in self._builds]
        ids = [i for i, _ in self._builds]
        if not ids:
            self.build_cb.set("")
            self._show_empty()
            return
        idx = ids.index(select) if select in ids else 0
        self.build_cb.current(idx)
        self._on_build_selected()

    def _show_empty(self):
        self.build = None
        self.title_lbl.configure(text=t("app.title"))
        for t_ in (self.gems_txt, self.gear_txt):
            self._fill_text(t_, [(t("empty.no_build"), "dim")])
        self._fill_text(self.notes_txt, [
            (t("help.title"), "h1"),
            (t("help.1"), None),
            (t("help.1b"), "dim"),
            (t("help.2"), None),
            (t("help.3"), None),
            (t("help.4"), None),
            (t("help.hotkeys"), "h2"),
            *[(f"{combo}  –  {t('hk.' + name)}\n", "dim") for name, combo in self.cfg["hotkeys"].items()],
        ])
        self.steps_tv.delete(*self.steps_tv.get_children())
        self.canvas.delete("all")
        self.nb.select(3)
        self._update_compact()

    def _on_build_selected(self):
        i = self.build_cb.current()
        if i < 0:
            return
        bid = self._builds[i][0]
        b = load_json(self.ddir / "builds" / f"{bid}.json", None)
        if not b:
            return
        self.build = b
        self.cfg["last_build"] = bid
        save_config(self.cfg)
        self.title_lbl.configure(text=f"{b.get('asc') or b.get('cls') or ''}  ·  {b.get('title', '')}")
        self.variant_cb["values"] = [tr(v["name"]) for v in b["variants"]]
        saved = self._prog().get("_variant", 0)
        self.variant_idx = saved if saved < len(b["variants"]) else 0
        self.variant_cb.current(self.variant_idx)
        try:
            self.gd = gamedata.get(b.get("ver"))
        except Exception as e:
            self.gd = None
            self._status(t("st.gamedata_failed", err=e), 15000)
        self._on_variant_selected(keep_tree=True)

    def _on_variant_selected(self, keep_tree=False):
        self.variant_idx = max(0, self.variant_cb.current())
        self._prog()["_variant"] = self.variant_idx
        v = self.build["variants"][self.variant_idx]
        names = [tr(x["name"]) for x in v.get("trees", [])]
        self.tree_cb["values"] = names
        if len(names) > 1:
            self.tree_cb.pack(side="left", padx=(4, 0))
        else:
            self.tree_cb.pack_forget()
        saved = self._vprog().get("_tree", 0) if keep_tree else 0
        self.tree_idx = saved if saved < len(names) else 0
        if names:
            self.tree_cb.current(self.tree_idx)
        self._save_progress()
        self._render_all()

    def _on_tree_selected(self):
        self.tree_idx = max(0, self.tree_cb.current())
        self._vprog()["_tree"] = self.tree_idx
        self._save_progress()
        self._render_tree()

    def delete_build(self):
        if not self.build:
            return
        if messagebox.askyesno(t("del.title"), t("del.ask", title=self.build["title"]), parent=self.root):
            (self.ddir / "builds" / f"{self.build['id']}.json").unlink(missing_ok=True)
            self.progress.pop(self.build["id"], None)
            self._save_progress()
            self._refresh_build_list()

    def refetch(self):
        if self.build:
            self.open_import(self.build.get("url", ""), auto=True)

    # --------------------------------------------------------------- progress
    def _prog(self):
        return self.progress.setdefault(self.build["id"], {})

    def _vprog(self):
        return self._prog().setdefault(str(self.variant_idx), {})

    def _done(self) -> set:
        tp = self._vprog().setdefault(f"tree{self.tree_idx}", [])
        return set(tp)

    def _set_done(self, keys: set):
        self._vprog()[f"tree{self.tree_idx}"] = sorted(keys)
        self._save_progress()

    def _save_progress(self):
        save_json(self.ddir / "progress.json", self.progress)

    # ------------------------------------------------------------- rendering
    def _fill_text(self, w, parts):
        """parts: (text, style) or (text, style, copy_value). Parts with a
        copy value become clickable and put that value on the clipboard."""
        w.configure(state="normal")
        w.delete("1.0", "end")
        for tag in w.tag_names():
            if tag.startswith("cp"):
                w.tag_delete(tag)
        for i, part in enumerate(parts):
            text, style = part[0], part[1]
            tags = (style,) if style else ()
            if len(part) > 2 and part[2]:
                cp = f"cp{i}"
                tags += (cp, "copyable")
                w.tag_bind(cp, "<Button-1>", lambda e, v=part[2]: self._copy(v))
            w.insert("end", text, tags)
        w.configure(state="disabled")
        w.yview_moveto(0)

    def _copy(self, text):
        """Name to the clipboard, e.g. for the in-game passive tree or stash search."""
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        msg = t("st.copied", text=text)
        self._status(msg, 3000)
        if self.compact:
            self.c_title.configure(text=msg)
            self.root.after(2000, lambda: self.c_title.configure(text=self._compact_title()))

    def _render_all(self):
        if not self.build:
            return
        v = self.build["variants"][self.variant_idx]
        self._render_tree()
        # gems
        parts = []
        for s in v.get("gem_sets", []):
            parts.append((tr(s["name"]) + "\n", "h1"))
            for l in s["links"]:
                # "Spectre: Plague Harvester" -> the gem itself is "Spectre"
                parts.append((l["skill"], "skill", l["skill"].split(": ")[0]))
                if l.get("level"):
                    parts.append((f" ({l['level']})", "skill"))
                if l.get("label"):
                    parts.append((f"  · {tr(l['label'])}", "dim"))
                parts.append(("\n", None))
                if l["supports"]:
                    parts.append(("   ", "sup"))
                    for i, sup in enumerate(l["supports"]):
                        if i:
                            parts.append(("  ·  ", "sup"))
                        parts.append((sup, "sup", sup))
                    parts.append(("\n", None))
        self._fill_text(self.gems_txt, parts or [(t("none.gems"), "dim")])
        # gear
        parts = []
        group = None
        for g in v.get("gear", []):
            if g.get("group") and g["group"] != group:
                group = g["group"]
                parts.append((tr(group) + "\n", "h1"))
            parts.append((f"{tr(g['slot'])}: ", "h2"))
            parts.append((g["name"], g.get("rarity") if g.get("rarity") in RARITY else "h2", g["name"]))
            if g.get("base") and g["base"] != g["name"]:
                parts.append(("  (", "dim"))
                parts.append((g["base"], "dim", g["base"]))
                parts.append((")", "dim"))
            parts.append(("\n", None))
            for m in g.get("mods", []):
                # copy the mod without its "  [Crafted]" / "  ★" marker
                parts.append((m + "\n", "mod", m.split("  ")[0]))
            if g.get("runes"):
                parts.append((t("gear.sockets"), "note"))
                for i, rune in enumerate(g["runes"]):
                    if i:
                        parts.append((", ", "note"))
                    parts.append((rune, "note", rune))
                parts.append(("\n", None))
            if g.get("note"):
                parts.append((tr(g["note"]) + "\n", "note"))
        self._fill_text(self.gear_txt, parts or [(t("none.gear"), "dim")])
        # notes
        parts = [(f"{self.build.get('title')}\n", "h1"),
                 (f"{self.build.get('source')} · {self.build.get('url')}\n"
                  + t("meta.loaded", fetched=self.build.get("fetched"), ver=self.build.get("ver")), "dim")]
        tree = (v.get("trees") or [{}])[self.tree_idx] if v.get("trees") else {}
        extra = []
        if tree.get("note"):
            extra.append({"title": "@note.author_tree", "text": tree["note"]})
        if tree.get("jewels"):
            extra.append({"title": "@note.jewels", "text": "\n".join(
                t("note.jewel_line", name=name, socket=sock) for name, sock in tree["jewels"])})
        for n in v.get("notes", []) + extra + self.build.get("notes", []):
            parts += [(tr(n["title"]) + "\n", "h1"), (n["text"].strip() + "\n", None)]
        self._fill_text(self.notes_txt, parts)

    def _step_label(self, s, idx, asc=False):
        gd = self.gd
        if s["target"] is not None:
            name = gd.node(s["target"])["n"]
            kind = gd.node(s["target"])["t"]
            tag = {"keystone": " ◆", "jewel_socket": t("step.jewel")}.get(kind, "")
            ws = self._wset.get(str(s["target"]))
            if ws:
                tag += t("step.wset", n=ws)
            text = f"{idx}. {name}{tag}"
        else:
            text = t("step.rest", idx=idx)
        extra = []
        if s["smalls"]:
            extra.append(f"+{len(s['smalls'])}")
        if s["picks"]:
            extra.append(" ".join(f"{n}×{a}" for a, n in s["picks"].items()))
        return text + (f"   ({', '.join(extra)})" if extra else "")

    def _render_tree(self):
        tv = self.steps_tv
        tv.delete(*tv.get_children())
        self.steps_main, self.steps_asc = [], []
        v = self.build["variants"][self.variant_idx] if self.build else None
        if not v or not v.get("trees") or not self.gd:
            self._update_compact()
            return
        tree = v["trees"][self.tree_idx]
        self._wset = tree.get("wset") or {}
        self.steps_main = make_steps(self.gd, tree["order"], tree.get("attr", {}))
        self.steps_asc = make_steps(self.gd, tree.get("asc", []), {}, asc=True)
        done = self._done()
        nxt_m = next((s["key"] for s in self.steps_main if s["key"] not in done), None)
        nxt_a = next((s["key"] for s in self.steps_asc if s["key"] not in done), None)
        self._steps_by_iid = {}
        if self.steps_asc:
            tv.insert("", "end", iid="h_asc", text=t("tree.asc_head", n=len(tree.get("asc", []))),
                      tags=("head",), open=True)
            for i, s in enumerate(self.steps_asc, 1):
                self._insert_step("h_asc", s, i, done, nxt_a, asc=True)
        tv.insert("", "end", iid="h_main", text=t("tree.main_head", n=len(tree["order"])), tags=("head",), open=True)
        for i, s in enumerate(self.steps_main, 1):
            self._insert_step("h_main", s, i, done, nxt_m)
        self._draw_map(tree, done, nxt_m)
        if nxt_m:
            tv.see(nxt_m)
        self._update_compact()

    def _insert_step(self, parent, s, i, done, nxt, asc=False):
        state = "done" if s["key"] in done else "next" if s["key"] == nxt else "todo"
        box = "☑" if state == "done" else "☐"
        self.steps_tv.insert(parent, "end", iid=s["key"], text=f"{box} {self._step_label(s, i, asc)}", tags=(state,))
        self._steps_by_iid[s["key"]] = s

    def _on_step_click(self, e):
        iid = self.steps_tv.identify_row(e.y)
        if iid not in getattr(self, "_steps_by_iid", {}):
            return
        if e.x < 60:
            self._toggle(iid)
            return "break"
        target = self._steps_by_iid[iid]["target"]
        if target is not None:
            self._copy(self.gd.node(target)["n"])

    def _toggle_selected(self):
        sel = self.steps_tv.selection()
        if sel and sel[0] in self._steps_by_iid:
            self._toggle(sel[0])

    def _toggle(self, key):
        done = self._done()
        done.symmetric_difference_update({key})
        self._set_done(done)
        y = self.steps_tv.yview()[0]
        self._render_tree()
        self.steps_tv.yview_moveto(y)
        if key in self._steps_by_iid:
            self.steps_tv.selection_set(key)

    def check_next(self):
        if not self.steps_main and not self.steps_asc:
            return
        done = self._done()
        nxt = next((s for s in self.steps_main if s["key"] not in done), None)
        if nxt:
            self._toggle(nxt["key"])
            self._status(t("st.checked", step=self._step_label(nxt, self.steps_main.index(nxt) + 1)))

    def _on_step_select(self):
        sel = self.steps_tv.selection()
        if not sel or sel[0] not in self._steps_by_iid:
            return
        s = self._steps_by_iid[sel[0]]
        gd = self.gd
        lines = []
        if s["target"] is not None:
            n = gd.node(s["target"])
            lines.append(f"{n['n']}: " + " · ".join(n["s"]))
        if s["smalls"]:
            names = {}
            for x in s["smalls"]:
                nn = gd.node(x)["n"]
                names[nn] = names.get(nn, 0) + 1
            lines.append(t("tree.path") + ", ".join(f"{c}× {n}" if c > 1 else n for n, c in names.items()))
        self.detail.configure(text="\n".join(lines))
        if s["target"] is not None and gd.is_main_tree(s["target"]):
            self._center_on(s["target"])
        self._highlight_step(s)

    # -------------------------------------------------------------------- map
    def _on_canvas_resize(self, e):
        self.detail.configure(wraplength=max(200, e.width - 10))
        size = (e.width // 40, e.height // 40)
        if size != self._map_size and self.build:
            self._map_size = size
            if getattr(self, "_map_job", None):
                self.root.after_cancel(self._map_job)
            self._map_job = self.root.after(200, self._render_tree)

    def _world(self, nid):
        n = self.gd.node(nid)
        return n["x"] * self.k + self.ox, n["y"] * self.k + self.oy

    def _draw_map(self, tree, done, nxt_key):
        c, gd = self.canvas, self.gd
        c.delete("all")
        main = [nid for nid in gd.nodes if gd.is_main_tree(nid)]
        alloc = [n for n in tree["order"] if gd.is_main_tree(n)]
        w, h = max(c.winfo_width(), 200), max(c.winfo_height(), 150)
        pts = alloc or main
        xs = [gd.node(n)["x"] for n in pts]
        ys = [gd.node(n)["y"] for n in pts]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 4000)
        self.k = min(w, h) / span * 0.9
        self.ox = w / 2 - (max(xs) + min(xs)) / 2 * self.k
        self.oy = h / 2 - (max(ys) + min(ys)) / 2 * self.k
        mset = set(main)
        aset = set(alloc)
        drawn = set()
        for nid in main:
            x, y = self._world(nid)
            for cn in gd.node(nid)["c"]:
                if cn in mset and (cn, nid) not in drawn:
                    drawn.add((nid, cn))
                    x2, y2 = self._world(cn)
                    on = nid in aset and cn in aset
                    c.create_line(x, y, x2, y2, fill="#7a6136" if on else "#221e18",
                                  width=2 if on else 1, tags=("edge_on" if on else "edge",))
        c.tag_raise("edge_on")
        step_of = {}
        for s in self.steps_main:
            for x in s["nodes"]:
                step_of[x] = s["key"]
        for nid in main:
            n = gd.node(nid)
            big = n["t"] in ("notable", "keystone", "jewel_socket")
            zoom = max(0.5, min(2.0, self.k * 30))
            x, y = self._world(nid)
            if nid in aset:
                r = (6 if n["t"] == "keystone" else 4.5 if big else 2.2) * zoom
                col = GREEN if step_of.get(nid) in done else GOLD
                c.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="", tags=(f"n{nid}", "alloc"))
            else:
                r = (3 if n["t"] == "keystone" else 2 if big else 1) * zoom
                c.create_oval(x - r, y - r, x + r, y + r, fill="#4a4234" if big else "#302a21", outline="",
                              tags=(f"n{nid}", "base"))
        nxt = next((s for s in self.steps_main if s["key"] == nxt_key), None)
        if nxt:
            self._highlight_step(nxt, recenter=False)
        self._map_info = c.create_text(6, 6, anchor="nw", fill=DIM, font=self.font_s,
                                       text=t("map.hint"), tags=("hud",))

    def _highlight_step(self, s, recenter=False):
        c = self.canvas
        c.delete("hl")
        for nid in s["nodes"]:
            if not self.gd.is_main_tree(nid):
                continue
            x1, y1, x2, y2 = c.coords(f"n{nid}") or (0, 0, 0, 0)
            pad = 3 if nid == s["target"] else 1.5
            c.create_oval(x1 - pad, y1 - pad, x2 + pad, y2 + pad, outline=RED if nid == s["target"] else GOLD_HI,
                          width=2 if nid == s["target"] else 1, tags=("hl",))
        c.tag_raise("hud")

    def _center_on(self, nid):
        coords = self.canvas.coords(f"n{nid}")
        if not coords:
            return
        cx, cy = (coords[0] + coords[2]) / 2, (coords[1] + coords[3]) / 2
        dx = self.canvas.winfo_width() / 2 - cx
        dy = self.canvas.winfo_height() / 2 - cy
        self.canvas.move("all", dx, dy)
        self.canvas.move("hud", -dx, -dy)
        self.ox += dx
        self.oy += dy

    def _pan_start(self, e):
        self._pan = (e.x, e.y)
        self._press = (e.x, e.y)

    def _map_click(self, e):
        px, py = getattr(self, "_press", (e.x, e.y))
        if abs(e.x - px) > 3 or abs(e.y - py) > 3 or not self.gd:
            return  # it was a drag
        best, dist = None, 1e9
        for item in self.canvas.find_overlapping(e.x - 6, e.y - 6, e.x + 6, e.y + 6):
            tag = next((tg for tg in self.canvas.gettags(item) if tg[:1] == "n" and tg[1:].isdigit()), None)
            if not tag:
                continue
            x1, y1, x2, y2 = self.canvas.coords(item)
            d = ((x1 + x2) / 2 - e.x) ** 2 + ((y1 + y2) / 2 - e.y) ** 2
            if d < dist:
                best, dist = int(tag[1:]), d
        if best is None:
            return
        n = self.gd.node(best)
        self.detail.configure(text=f"{n['n']}: " + " · ".join(n["s"]))
        self._copy(n["n"])

    def _pan_move(self, e):
        dx, dy = e.x - self._pan[0], e.y - self._pan[1]
        self._pan = (e.x, e.y)
        self.canvas.move("all", dx, dy)
        self.canvas.move("hud", -dx, -dy)
        self.ox += dx
        self.oy += dy

    def _zoom(self, e):
        f = 1.2 if e.delta > 0 else 1 / 1.2
        self.canvas.scale("all", e.x, e.y, f, f)
        self.k *= f
        self.ox = e.x + f * (self.ox - e.x)
        self.oy = e.y + f * (self.oy - e.y)
        if self._map_info:
            self.canvas.coords(self._map_info, 6, 6)

    # --------------------------------------------------------------- compact
    def _compact_title(self):
        lock = "🔒 " if self.clickthrough else ""
        return lock + (self.build["title"] if self.build else t("app.title"))

    def _copy_next(self, asc=False):
        if not self.gd:
            return
        done = self._done()
        nxt = next((s for s in (self.steps_asc if asc else self.steps_main)
                    if s["key"] not in done and s["target"] is not None), None)
        if nxt:
            self._copy(self.gd.node(nxt["target"])["n"])

    def _update_compact(self):
        self.c_title.configure(text=self._compact_title())
        if not self.build or not self.gd:
            self.c_main.configure(text=t("compact.no_build"))
            self.c_asc.configure(text="")
            return
        done = self._done()
        nm = [(i, s) for i, s in enumerate(self.steps_main, 1) if s["key"] not in done]
        na = [(i, s) for i, s in enumerate(self.steps_asc, 1) if s["key"] not in done]
        self.c_main.configure(text=(t("compact.next") + self._step_label(nm[0][1], nm[0][0])) if nm else t("compact.tree_done"))
        self.c_asc.configure(text=(t("compact.asc") + self._step_label(na[0][1], na[0][0], True)) if na else "")

    # ---------------------------------------------------------------- import
    def open_import(self, url="", auto=False):
        win = tk.Toplevel(self.root)
        win.title(t("imp.title"))
        win.configure(bg=BG)
        win.attributes("-topmost", True)
        win.geometry(f"+{self.root.winfo_x() + 30}+{self.root.winfo_y() + 60}")
        tk.Label(win, text=t("imp.label"), bg=BG, fg=GOLD,
                 font=self.font_b).pack(anchor="w", padx=10, pady=(10, 4))
        var = tk.StringVar(value=url)
        ent = tk.Entry(win, textvariable=var, width=70, bg=BG2, fg=FG, insertbackground=GOLD, relief="flat",
                       font=self.font)
        ent.pack(fill="x", padx=10, ipady=4)
        ent.focus_set()
        status = tk.Label(win, text="", bg=BG, fg=DIM, font=self.font_s, anchor="w", justify="left", wraplength=520)
        status.pack(fill="x", padx=10, pady=6)
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=10, pady=(0, 10))
        go = self._btn(bar, t("imp.load"), lambda: start(), None)
        go.pack(side="right")
        self._btn(bar, t("imp.cancel"), win.destroy, None).pack(side="right", padx=6)
        busy = {"on": False}

        def say(msg):
            self.events.put(("call", lambda: status.winfo_exists() and status.configure(text=msg)))

        def done(build, err):
            busy["on"] = False
            if err:
                if status.winfo_exists():
                    status.configure(text=t("imp.error") + err, fg=RED)
                return
            old = self.progress.get(build["id"])
            save_json(self.ddir / "builds" / f"{build['id']}.json", build)
            if old is not None:
                self.progress[build["id"]] = old
            if win.winfo_exists():
                win.destroy()
            self._refresh_build_list(select=build["id"])
            self.nb.select(0)
            self._status(t("st.loaded", title=build["title"]))

        def work(u):
            try:
                b = sources.fetch_build(u, progress=say)
                self.events.put(("call", lambda: done(b, None)))
            except sources.FetchError as e:
                msg = str(e)
                self.events.put(("call", lambda: done(None, msg)))
            except Exception as e:
                traceback.print_exc()
                msg = f"{type(e).__name__}: {e}"
                self.events.put(("call", lambda: done(None, msg)))

        def start():
            u = var.get().strip()
            if busy["on"] or not u:
                return
            busy["on"] = True
            status.configure(text=t("imp.starting"), fg=DIM)
            threading.Thread(target=work, args=(u,), daemon=True).start()

        ent.bind("<Return>", lambda e: start())
        if auto and url:
            start()

    def run(self):
        self.root.mainloop()


def cli_import(url: str) -> int:
    """PoE2BuildOverlay.exe --import <url>: fetch and save, no window.
    The result goes to <data>/import.log (a windowed .exe has no console)."""
    log = data_dir() / "import.log"
    try:
        b = sources.fetch_build(url)
        save_json(data_dir() / "builds" / f"{b['id']}.json", b)
        cfg = load_config()
        cfg["last_build"] = b["id"]
        save_config(cfg)
        msg = t("cli.ok", id=b["id"], title=b["title"], n=len(b["variants"]))
        code = 0
    except Exception as e:
        msg = t("cli.error", err=f"{type(e).__name__}: {e}")
        code = 1
    log.write_text(msg + "\n", encoding="utf-8")
    print(msg)
    return code


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--import":
        sys.exit(cli_import(sys.argv[2]))
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = Overlay()
    app.run()


if __name__ == "__main__":
    main()
