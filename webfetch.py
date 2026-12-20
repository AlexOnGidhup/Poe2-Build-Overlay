"""Load a page in an embedded Edge (WebView2) window and read its state.

Runs in its own process (pywebview needs the main thread), started by
fetchers.fetch_with_webview(). The window starts hidden; if the page has not
delivered its data after a few seconds (for example because the site shows a
"verify you are human" check), the window is shown so the user can deal with
it themselves.
"""
import json
import sys
import time

# Returns the Apollo/React-Query cache that mobalytics renders into the page.
MOBALYTICS_JS = r"""
(function(){
  try {
    var q = window.__PRELOADED_STATE__.poe2State.apollo.graphqlV2.queries;
    return JSON.stringify(q);
  } catch (e) { return null; }
})()
"""

SCRIPTS = {"mobalytics": MOBALYTICS_JS}


def run(url: str, kind: str, out_path: str, storage_dir: str) -> int:
    import webview

    js = SCRIPTS[kind]
    result = {"ok": False, "error": "Zeitüberschreitung beim Laden der Seite"}
    win = webview.create_window(
        "PoE2 Build Overlay - lade Build ...", url, width=1100, height=800, hidden=True
    )

    def worker():
        start = time.time()
        shown = False
        while time.time() - start < 120:
            time.sleep(1.0)
            try:
                data = win.evaluate_js(js)
            except Exception:
                data = None
            if data:
                result.update(ok=True, data=data, error=None)
                break
            if not shown and time.time() - start > 15:
                # Page is not ready yet: let the user see it (cookie banner,
                # browser check). They handle it; we keep polling.
                try:
                    win.show()
                except Exception:
                    pass
                shown = True
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f)
        win.destroy()

    webview.start(worker, private_mode=False, storage_path=storage_dir)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]))
