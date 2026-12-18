import functools, http.server, os, pathlib, socketserver, threading
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent; PORT=8966
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
class S(socketserver.TCPServer): allow_reuse_address=True
httpd=S(("127.0.0.1",PORT), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch()
    for w in (1440, 390):
        ctx=b.new_context(viewport={"width":w,"height":900}, locale="ko-KR", is_mobile=w<700, has_touch=w<700, device_scale_factor=1)
        pg=ctx.new_page(); pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load"); pg.wait_for_timeout(900)
        for sel,name in (("#result","result"),("#rules","rules"),("#sources","sources"),("footer","foot"),(".steps-ol","steps")):
            pg.locator(sel).screenshot(path=str(ROOT/"screenshots"/f"el-{w}-{name}.png"))
        ctx.close()
    b.close()
httpd.shutdown()
