import functools, http.server, os, pathlib, socketserver, threading, sys
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent; PORT=8965
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
class S(socketserver.TCPServer): allow_reuse_address=True
httpd=S(("127.0.0.1",PORT), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
W=int(sys.argv[1]) if len(sys.argv)>1 else 320
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={"width":W,"height":844}, locale="ko-KR", is_mobile=True, has_touch=True, device_scale_factor=1)
    pg=ctx.new_page(); pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load"); pg.wait_for_timeout(700)
    print(pg.evaluate("({iw:innerWidth, sw:document.documentElement.scrollWidth})"))
    res = pg.evaluate("""(W) => { const out=[]; 
      document.querySelectorAll('body *').forEach(el => { const r=el.getBoundingClientRect(); const cs=getComputedStyle(el);
        if (r.width>0 && (r.right>W+1) && cs.position!=='fixed' && !el.closest('.tablewrap') && !el.closest('.sources-wrap')) out.push([el.tagName, (el.className+'').slice(0,36), el.id, Math.round(r.left), Math.round(r.right), Math.round(r.width)]); });
      return out.slice(0,30); }""", W)
    for r in res: print(r)
    ctx.close(); b.close()
httpd.shutdown()
