import functools, http.server, os, pathlib, socketserver, threading, json
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent; PORT=8973
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
class S(socketserver.TCPServer): allow_reuse_address=True
httpd=S(("127.0.0.1",PORT), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page()
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load"); pg.wait_for_timeout(900)
    print("before:", pg.inner_text("#k-allow"), pg.evaluate("window.ExitCompass.getState().exclRecent"))
    pg.check("#excl-recent"); pg.wait_for_timeout(700)
    print("after:", pg.inner_text("#k-allow"), pg.evaluate("window.ExitCompass.getState().exclRecent"), pg.evaluate("document.getElementById('excl-recent').checked"))
    print("vsub:", pg.inner_text("#v-sub"))
    print("errs:", errs)
    b.close()
httpd.shutdown()
