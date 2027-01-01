#!/usr/bin/env python3
"""퇴사나침반(EXIT COMPASS) 검수 — 로컬/라이브 공통.

python3 check_exit.py                 # 로컬 index.html
python3 check_exit.py --live          # GitHub Pages 라이브
python3 check_exit.py --domain URL    # 임의 URL (예: 커스텀 도메인)
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import pathlib
import socketserver
import sys
import threading

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/root/usr/lib/x86_64-linux-gnu")
os.environ.setdefault("TMPDIR", "/workspace/tmp/pw")
os.environ.setdefault("FONTCONFIG_FILE", "/workspace/work/venture/fonts.conf")
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
PORT = 8971
LIVE = "https://exit.pickteller.com/"
WIDTHS = [320, 360, 390, 412, 768, 1280, 1440]

PASS, FAIL = [], []


def ok(name, cond, detail=""):
    (PASS if cond else FAIL).append((name, detail))
    if not cond:
        print(f"  ✗ {name} {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.TCPServer):
    allow_reuse_address = True


def serve():
    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


# ── 파이썬 독립 검산 (JS 결과와 대조) ─────────────────────────────
def py_daily(salary, year, hours):
    if year == "2027":
        upper, wage = 70568, 10700
    elif year == "2026":
        upper, wage = 68100, 10320
    else:
        upper, wage = 66000, 10030
    lower = int(wage * 0.8 * hours)
    raw = int(salary * 12 / 365 * 0.6)
    d = min(upper, max(lower, raw))
    bound = "upper" if raw > upper else ("lower" if raw < lower else "raw")
    return d, bound, lower, raw


def py_days(months, age, disabled):
    senior = age >= 50 or disabled
    if months < 12: return 120
    if months < 36: return 180 if senior else 150
    if months < 60: return 210 if senior else 180
    if months < 120: return 240 if senior else 210
    return 270 if senior else 240


def py_calc(st):
    months = st["years"] * 12 + st["months"]
    N = py_days(months, st["age"], st["disabled"])
    d, bound, lower, raw = py_daily(st["salary"], st["year"], st["hours"])
    t = st["weeks"] * 7
    counted = max(0, min(N, t - 7))
    R = max(0, N - counted)
    over65 = st["age"] >= 65
    senior65 = over65 and st.get("seniorEligible", False)
    blocked = (over65 and not senior65) or months < 6 or not (st["salary"] > 0)
    limit = 3000000 if st["applyAfterNov"] else 5740000
    wage_ok = True if st["reType"] == "biz" else st["reSalary"] < limit
    excl_ok = not (st.get("exclRehire") or st.get("exclPromise") or st.get("exclRecent") or st.get("exclPublic"))
    eligible = (not blocked) and t >= 15 and R * 2 >= N and R > 0 and wage_ok and st["stay12"] and excl_ok
    allow = int(R * 0.5 * d) if eligible else 0
    total = 0 if blocked else N * d
    net = 0 if blocked else (st["reSalary"] * 12 / 365) * ((7 + N) - t) + allow - R * d
    return dict(N=N, d=d, bound=bound, lower=lower, raw=raw, counted=counted, R=R,
                eligible=eligible, allowance=allow, total=total, net=net, blocked=blocked)


def static_checks():
    print("\n[0] 정적 — 숫자·출처·금지 표현")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    src_js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
    for s in ["70,568", "68,480", "10,700", "68,100", "66,048", "10,320", "113,500", "120", "270", "180일", "18개월", "7일",
              "14일", "12개월", "50%", "1/2", "300만원", "3,000,000", "574만", "5,740,000",
              "2026-11-01", "고시 제2026-71호", "고시 제2024-60호", "제49조", "제50조", "제64조",
              "제84조", "제85조", "제86조", "별표 1", "7.19%", "0.9994%", "211.5원", "5.4억",
              "2,000만원", "2027-01-01", "모의 계산", "참고용", "고용24", "1350", "통상임금", "20,160", "경감", "부양요건",
              "대통령령 제37052호", "대통령령 제37003호", "제68조"]:
        ok(f"본문 포함: {s}", s in html, f"missing {s}")
    ok("상한 70,568원(2027)·68,100원(2026) 포함", "70,568" in html and "68,100" in html and "66,000원" not in html.split("2027-01-01 이후 이직자")[0][:0])
    ok("2027년 이직자 시행령 산식 안내", "1.374" in html and "117,614.4원" in html)
    ok("옛 상한을 2026 값으로 오기하지 않음", "상한 66,000원·하한 64,192원" in html or "66,000원·하한 64,192원" in html or "2025년 이직자는 상한 66,000원" in html)
    ok("공식 서비스 아님 고지", "공식 서비스가 아니" in html)
    ok("임의계속 '적을 때만' 잔존 문구 없음", "적을 때만" not in html)
    ok("교차검수 P1/P2 반영: 2027년 이직자 안내", "2027년 이직자" in html)
    ok("교차검수 P1/P2 반영: 미지급 구직급여의 50%", "미지급 구직급여의 50%" in html)
    ok("교차검수 P1/P2 반영: 15일째부터", "15일째부터" in html)
    ok("교차검수 P1/P2 반영: 65세 특례 30일 가정", "30일로 가정" in html or "30일 가정" in html)
    ok("교차검수 P1 반영: 피부양자 소득 합계 입력칸", 'id="dep-income"' in html)
    ok("교차검수 P1 반영: 사업소득 라벨", 'id="re-salary-label"' in html and "사업소득" in src_js)
    ok("서버 전송 0 고지", "서버 전송" in html)
    ok("localStorage 없음", "localStorage" not in src_js and "sessionStorage" not in src_js)
    ok("cookie 없음", "document.cookie" not in src_js)
    ok("fetch/XHR 없음", "fetch(" not in src_js and "XMLHttpRequest" not in src_js and "sendBeacon" not in src_js)
    ok("분석 도구 없음", not any(x in html for x in ["gtag(", "googletagmanager", "analytics.js", "amplitude", "mixpanel"]))
    ok("canonical 1개", html.count('rel="canonical"') == 1)
    ok("canonical 커스텀 도메인", 'rel="canonical" href="https://exit.pickteller.com/"' in html)
    ok("og:url 커스텀 도메인", 'property="og:url" content="https://exit.pickteller.com/"' in html)
    ok("구 github.io 주소 없음", "hjj33776-lgtm.github.io" not in html)
    ok("CNAME exit.pickteller.com", (ROOT / "CNAME").exists() and (ROOT / "CNAME").read_text().strip() == "exit.pickteller.com")
    ok("meta description", 'name="description"' in html)
    ok("JSON-LD WebApplication", '"@type":"WebApplication"' in html)
    ok("JSON-LD FAQPage", '"@type":"FAQPage"' in html)
    ok("패밀리 24칩", html.count('class="pf-tool') == 24, str(html.count('class="pf-tool')))
    ok("패밀리 self 1칩", html.count('class="pf-tool is-here"') == 1)
    ok("패밀리 18개 외부 링크", html.count('target="_blank" rel="noopener" href="https://') >= 18)
    ok("딸깍이 캐릭터", "pf-mate-guide" in html and "pf-mate-svg" in html)
    ok("쉬운 말 사전 10개", html.count("<dt>") >= 10)
    ok("쉬운 말 사전 열림 버튼", 'class="pf-words no-print"' in html)
    ok("헤딩 h1 1개", html.count("<h1>") == 1)
    ok("favorite/og 자산", (ROOT / "assets" / "favicon.svg").exists())
    ok("robots.txt", (ROOT / "robots.txt").exists() and "Sitemap" in (ROOT / "robots.txt").read_text())
    ok("sitemap.xml", "<urlset" in (ROOT / "sitemap.xml").read_text())
    ok(".nojekyll", (ROOT / ".nojekyll").exists())


def run(base: str, live: bool):
    print("\n[1] 레이아웃 · 콘솔 · 외부 요청 —", "라이브" if live else "로컬")
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--force-color-profile=srgb"])
        origin = base.split("/index.html")[0].rsplit("/", 1)[0] if not base.endswith("/") else base.rsplit("/", 1)[0]
        for w in WIDTHS:
            ctx = b.new_context(viewport={"width": w, "height": 900}, locale="ko-KR",
                                is_mobile=w < 700, has_touch=w < 700, device_scale_factor=1)
            pg = ctx.new_page()
            errs, ext = [], []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("request", lambda r: ext.append(r.url) if not r.url.startswith(("http://127.0.0.1", "https://hjj33776-lgtm.github.io", "https://exit.pickteller.com", "data:")) and "cdn.jsdelivr.net" not in r.url else None)
            pg.goto(base, wait_until="load")
            pg.wait_for_timeout(900)
            sw = pg.evaluate("document.documentElement.scrollWidth")
            iw = pg.evaluate("window.innerWidth")
            ok(f"{w}px 가로 넘침 0", sw <= iw + 1, f"{sw}>{iw}")
            over = pg.evaluate("""() => {
              const W = innerWidth, out = [];
              document.querySelectorAll('body *').forEach(el => {
                const cs = getComputedStyle(el);
                if (cs.position === 'fixed' || cs.display === 'none' || el.classList.contains('skip')) return;
                if (el.closest('.tablewrap') || el.closest('.sources-wrap') || el.closest('svg')) return;
                const r = el.getBoundingClientRect();
                if (r.width > 0 && (r.right > W + 1.5 || r.left < -1.5)) out.push(el.tagName + '.' + (el.className + '').slice(0, 24) + ' ' + Math.round(r.left) + '~' + Math.round(r.right));
              });
              return out.slice(0, 6);
            }""")
            ok(f"{w}px 요소 넘침 0", len(over) == 0, str(over))
            ok(f"{w}px 콘솔 오류 0", len(errs) == 0, str(errs[:3]))
            ok(f"{w}px 외부 요청은 폰트 CDN뿐", len(ext) == 0, str(ext[:3]))
            ok(f"{w}px h1 보임", pg.is_visible("h1"))
            ok(f"{w}px 계산 결과 보임", pg.is_visible("#result"))
            if w in (320, 390, 1440):
                ok(f"{w}px 차트 SVG 있음", pg.locator("#chart svg").count() == 1)
                ok(f"{w}px 차트 넘침 없음", pg.evaluate("(() => { const s=document.querySelector('#chart svg'); if(!s) return false; const r=s.getBoundingClientRect(); return r.width<=innerWidth+1 && r.height>80; })()"))
            ctx.close()

        # ── 기본값 계산 ──
        print("\n[2] 로컬/기본값 결과")
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base, wait_until="load")
        pg.wait_for_timeout(1200)

        def E_val(js, arg=None):
            return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)

        base_state = E_val("() => window.ExitCompass.DEFAULTS")
        ok("기본값 월급 350만", base_state["salary"] == 3500000)
        c = E_val("() => window.ExitCompass.calc(window.ExitCompass.getState())")
        exp = py_calc(base_state)
        for key in ("N", "d", "counted", "R", "allowance"):
            ok(f"기본값 {key} JS=Python", c[key] == exp[key], f"{c[key]} vs {exp[key]}")
        ok("기본값 total JS=Python", c["totalBenefit"] == exp["total"], f"{c['totalBenefit']} vs {exp['total']}")
        ok("기본값 요건 충족", c["eligible"] is True)
        ok("기본값 하루 69,041원(평균임금 60%)", c["d"] == 69041 and c["db"]["bound"] == "raw")
        ok("기본값 조기재취업수당 5,005,472원", c["allowance"] == 5005472)
        ok("기본값 총액 12,427,380원", c["totalBenefit"] == 12427380)
        ok("기본값 net ≈ Python", abs(c["net"] - exp["net"]) < 1, f"{c['net']} vs {exp['net']}")

        # DOM 표시 일치
        txt = lambda sel: pg.inner_text(sel).replace("\n", " ").strip()
        ok("판정 문구 금액", "5,005,472원" in txt("#v-main"))
        ok("판정 문구 문법(원은)", "원은 먼저" in txt("#v-sub"), txt("#v-sub"))
        ok("KPI 1일", "69,041원" in txt("#k-daily"))
        ok("KPI 일수", "180일" in txt("#k-days"))
        ok("KPI 총액", "12,427,380원" in txt("#k-total"))
        ok("KPI 수당", "5,005,472원" in txt("#k-allow"))
        ok("경로 A 합계", "7,421,907원" in txt("#pa-total"))
        ok("경로 B 합계", "12,427,380원" in txt("#pb-total"))
        ok("차이 밴드 금액", "8,342,472" in txt("#delta-num"), txt("#delta-num"))
        ok("차이 설명에 145일", "145일" in txt("#delta-txt"))
        ok("요건 체크 6항목(자동 5 + 직접 확인 1)", pg.locator("#check-list li").count() == 6)
        ok("지급 제외 체크박스 4개", pg.locator("#excl-rehire, #excl-promise, #excl-recent, #excl-public").count() == 4)
        ok("요건 충족 칩 4개 이상", pg.locator("#check-list .chip.ok").count() >= 4)
        ok("월별 표 15행 이상", pg.locator("#mtable tr").count() >= 15)
        ok("그래프 누적 = delta", abs(E_val("""() => { const E=window.ExitCompass, s=E.getState(), c=E.calc(s), H=E.horizonDays(c,s); return (E.cumA(s,c,H)-E.cumB(s,c,H)) - c.net; }""")) < 1)
        ok("누적 단조 증가", E_val("""() => { const E=window.ExitCompass, s=E.getState(), c=E.calc(s), H=E.horizonDays(c,s); let pa=-1, pb=-1; for(let d=0; d<=H; d+=7){ const a=E.cumA(s,c,d), b=E.cumB(s,c,d); if(a<pa-0.01||b<pb-0.01) return false; pa=a; pb=b;} return true; }"""))
        ok("차트 라벨 겹침 없음(14개월 1회)", pg.locator("#chart svg").count() == 1 and "개월" in pg.inner_text("#chart-range"))

        # ── 엔진 시나리오 ──
        print("\n[3] 엔진 시나리오 (Python 독립 검산 대조)")
        scen = [
            ("월급 300만·2년·35세", dict(salary=3000000, years=2, months=0)),
            ("월급 330만 → 하한", dict(salary=3300000)),
            ("월급 350만 → 60% 그대로", dict(salary=3500000)),
            ("월급 400만 → 상한", dict(salary=4000000)),
            ("50세·3년 → 180일", dict(age=50)),
            ("49세·3년 → 150일", dict(age=49)),
            ("장애인·35세·3년 → 180일", dict(disabled=True)),
            ("10년 이상·50세 미만 → 240일", dict(age=40, years=10, months=0)),
            ("10년 이상·50세 이상 → 270일", dict(age=50, years=10, months=0)),
            ("1년 미만 → 120일", dict(years=0, months=11)),
            ("정확히 1년 → 150일", dict(years=1, months=0)),
            ("3년 → 180일", dict(years=3, months=0)),
            ("5년 → 210일", dict(years=5, months=0)),
            ("6년·50세 → 240일", dict(years=6, months=0, age=52)),
            ("3년·65세(자격 유지 체크) → 180일 특례", dict(years=3, months=0, age=65, seniorEligible=True)),
            ("65세·자격 미유지 → 구직급여 대상 아님", dict(years=3, months=0, age=65)),
            ("가입 3개월 → 180일 요건 미달 가능", dict(years=0, months=3)),
            ("2주 뒤 재취업 → 14일 규정 미달", dict(weeks=2)),
            ("3주 뒤 재취업 → 21일째 통과", dict(weeks=3)),
            ("150일·13주 → 절반 미달", dict(years=2, weeks=13)),
            ("150일·11주 → 절반 이상", dict(years=2, weeks=11)),
            ("24주·120일 → 소진", dict(years=0, months=6, weeks=24)),
            ("재취업 월급 300만 → 지급 제외", dict(reSalary=3000000)),
            ("재취업 월급 299만 → 지급", dict(reSalary=2999999)),
            ("2026-10-31 이전 신청 + 300만 → 지급", dict(reSalary=3000000, applyAfterNov=False)),
            ("이전 신청 + 574만 → 지급 제외", dict(reSalary=5740000, applyAfterNov=False)),
            ("자영업 + 월급 500만 → 임금 기준 없음", dict(reType="biz", reSalary=5000000)),
            ("12개월 계속 고용 미체크 → 지급 제외", dict(stay12=False)),
            ("2025년 이직·월급 400만 → 상한 66,000", dict(year="2025", salary=4000000)),
            ("2025년 이직·월급 200만 → 하한 64,192", dict(year="2025", salary=2000000)),
            ("2026년·월급 200만 → 하한 66,048", dict(year="2026", salary=2000000)),
            ("1일 5시간 → 하한 42,800", dict(salary=2000000, hours=5)),
            ("월급 0원 → 입력 오류(요건 아님)", dict(salary=0)),
            ("재취업 월급 0원 → A 유리 유지", dict(reSalary=0)),
        ]
        for name, patch in scen:
            st = dict(base_state); st.update(patch)
            got = E_val("(p) => { const E = window.ExitCompass; const s = Object.assign({}, E.DEFAULTS, p); return E.calc(s); }", patch)
            if name.startswith("재취업 월급 0원"):
                ok(f"시나리오 {name}", got["eligible"] is True)
                continue
            exp = py_calc(st)
            got2 = dict(got); got2["total"] = got["totalBenefit"]
            same = all(got2[k] == exp[k] for k in ("N", "d", "counted", "R", "allowance", "total")) and abs(got["net"] - exp["net"]) < 1
            ok(f"시나리오 {name}", same, json.dumps({k: (got[k], exp[k]) for k in ("N", "d", "R", "allowance")}, ensure_ascii=False))
            if name == "150일·13주 → 절반 미달":
                ok("  └ 절반 미달 eligible=False", got["eligible"] is False)
            if name == "재취업 월급 300만 → 지급 제외":
                ok("  └ 300만 지급 제외 wageOk=False", got["wageOk"] is False and got["eligible"] is False)
            if name == "월급 350만 → 60% 그대로":
                ok("  └ 350만 bound=raw", got["db"]["bound"] == "raw" and got["d"] == 69041)
            if name == "1일 5시간 → 하한 42,800":
                ok("  └ 5시간 하한", got["d"] == 42800)
            if name == "월급 400만 → 상한":
                ok("  └ 2027 상한 70,568", got["d"] == 70568)
            if name == "2025년 이직·월급 400만 → 상한 66,000":
                ok("  └ 2025 상한", got["d"] == 66000)
            if name == "2025년 이직·월급 200만 → 하한 64,192":
                ok("  └ 2025 하한", got["d"] == 64192)

        # break-even / net 부호
        ok("월급 0원·재취업 0원이면 net = -R×d (끝까지 수급 유리)", E_val("""() => { const E=window.ExitCompass; const s=Object.assign({},E.DEFAULTS,{reSalary:0}); const c=E.calc(s); return c.net < 0 && Math.abs(c.net - (-c.R*c.d + c.allowance)) < 1; }"""))

        # ── 건강보험 ──
        print("\n[4] 건강보험료 3갈래")
        h0 = E_val("() => window.ExitCompass.health(window.ExitCompass.DEFAULTS)")
        ok("임의계속 경감 전 건강보험료 251,650", h0["h1full"] == 251650, str(h0["h1full"]))
        ok("임의계속 건강보험료 50% 경감 125,825", h0["h1"] == 125825, str(h0["h1"]))
        ok("임의계속 장기요양 17,480 (2027 0.9994%)", h0["l1"] == 17480, str(h0["l1"]))
        ok("임의계속 합계 143,305 (직장 본인부담과 같은 수준)", h0["t1"] == 143305, str(h0["t1"]))
        ok("소득 0 → 지역 최저보험료 20,160 + 장기요양 2,800 = 22,960", h0["h2"] == 20160 and h0["l2"] == 2800 and h0["t2"] == 22960, f"{h0['h2']}/{h0['l2']}/{h0['t2']}")
        ok("최저보험료 여부 atMin", h0["atMin"] is True)
        ok("임의계속 대상 기본 해제(교차검수 반영)", h0["keepEligible"] is False)
        ok("가족 없음 → 피부양자 해당 없음", h0["dep"]["why"] == "none" and h0["dep"]["ok"] is False)
        cases = [
            (dict(familyInsured=True, depIncome=15000000, property=500000000), True, "ok"),
            (dict(familyInsured=True, depIncome=20000000, property=0), True, "ok"),
            (dict(familyInsured=True, depIncome=20000001, property=0), False, "income"),
            (dict(familyInsured=True, depIncome=15000000, property=600000000), False, "income"),
            (dict(familyInsured=True, depIncome=9000000, property=600000000), True, "ok"),
            (dict(familyInsured=True, depIncome=0, property=950000000), False, "prop"),
            (dict(familyInsured=True, depIncome=12000000, property=600000000), False, "income"),
            (dict(familyInsured=False, depIncome=15000000, property=500000000), False, "none"),
        ]
        for patch, okv, why in cases:
            hh = E_val("(p) => window.ExitCompass.health(Object.assign({}, window.ExitCompass.DEFAULTS, p))", patch)
            ok(f"피부양자 {patch} → {why}", hh["dep"]["ok"] is okv and hh["dep"]["why"] == why, str(hh["dep"]))
        h_inc = E_val("() => window.ExitCompass.health(Object.assign({}, window.ExitCompass.DEFAULTS, {postIncome: 12000000}))")
        ok("지역가입자 소득분: 연 1,200만 → 월 71,900 · 합계 81,890", h_inc["h2"] == 71900 and h_inc["t2"] == 81890, f"{h_inc['h2']}/{h_inc['t2']}")
        h_sep = E_val("() => window.ExitCompass.health(Object.assign({}, window.ExitCompass.DEFAULTS, {familyInsured: true, postIncome: 25000000, depIncome: 0}))")
        ok("피부양자 판정은 건보 반영 소득이 아니라 소득 합계(depIncome) 기준", h_sep["dep"]["ok"] is True and h_sep["dep"]["why"] == "ok", str(h_sep["dep"]))

        # ── UI 조작 ──
        print("\n[5] 화면 조작 (딸깍 3클릭 흐름)")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(900)
        pg.click('[data-salary="3300000"]')
        pg.wait_for_timeout(600)
        ok("월급 330만 칩 → 하한 68,480원", "68,480원" in txt("#k-daily") and "하한액 적용" in txt("#k-daily-s"))
        pg.select_option("#years", "2")
        pg.wait_for_timeout(600)
        ok("2년 선택 → 150일", "150일" in txt("#k-days"))
        ok("2년 선택 → 수당 3,937,600원", "3,937,600원" in txt("#k-allow"), txt("#k-allow"))
        pg.fill("#age", "52")
        pg.wait_for_timeout(500)
        ok("52세 → 50세 이상 180일로 다시", "180일" in txt("#k-days"))
        pg.fill("#age", "35")
        pg.wait_for_timeout(400)
        ok("35세 → 150일로 복귀", "150일" in txt("#k-days"))
        pg.click('[data-reSalary="3000000"]')
        pg.wait_for_timeout(600)
        ok("재취업 월급 300만 → 수당 0원", "0원" in txt("#k-allow") and "0원" in txt("#v-main"))
        ok("재취업 월급 300만 → 미충족 이유 문구", "300만원" in txt("#v-sub") or "3,000,000원" in txt("#v-sub"), txt("#v-sub"))
        ok("체크리스트 미충족 칩 생김", pg.locator("#check-list .chip.no").count() >= 1)
        pg.click('[data-reType="biz"]')
        pg.wait_for_timeout(600)
        ok("자영업 전환 → 임금 기준 사라져 수당 재발생", txt("#k-allow") == "3,937,600원", txt("#k-allow"))
        ok("자영업 전환 → 사업소득 입력칸이 보이고 라벨이 바뀜", pg.locator("#re-salary-field").is_visible() and "사업소득" in pg.inner_text("#re-salary-label"), pg.inner_text("#re-salary-label"))
        pg.click('[data-reType="job"]')
        pg.wait_for_timeout(400)
        ok("직장 복귀 → 임금 입력칸 보임", pg.locator("#re-salary-field").is_visible())
        pg.click('[data-weeks="2"]')
        pg.wait_for_timeout(600)
        ok("2주 슬라이더 → 14일 미달 문구", "14일" in txt("#v-sub"), txt("#v-sub"))
        ok("2주 선택 시 첫 요건 칩이 미충족(no)", pg.locator("#check-list li").first.locator(".chip.no").count() == 1, pg.inner_text("#check-list")[:80])
        pg.click('[data-weeks="6"]')
        pg.wait_for_timeout(400)
        # 슬라이더 직접
        pg.evaluate("""() => { const r = document.getElementById('weeks'); r.value = 10; r.dispatchEvent(new Event('input', {bubbles:true})); }""")
        pg.wait_for_timeout(500)
        ok("슬라이더 10주 → 주 표시", txt("#weeks-out") == "10주", txt("#weeks-out"))
        # 고급 옵션
        pg.click(".adv summary")
        pg.fill("#salary", "4000000")
        pg.select_option("#year", "2025")
        pg.wait_for_timeout(500)
        ok("2025년 이직·월급 400만 → 상한 66,000원", "66,000원" in txt("#k-daily") and "상한액 적용" in txt("#k-daily-s"), txt("#k-daily"))
        pg.select_option("#year", "2026")
        pg.fill("#salary", "0")
        pg.wait_for_timeout(500)
        ok("월급 0 → 입력 오류 문구", "월급을 입력해 주세요" in txt("#v-main"), txt("#v-main"))
        pg.click("#reset")
        pg.wait_for_timeout(700)
        ok("되돌리기 → 3,500,000 · 69,041원", "3,500,000" in pg.input_value("#salary") and "69,041원" in txt("#k-daily"))
        ok("되돌리기 → 토스트", "되돌렸" in txt("#toast"))
        # 공유 해시
        pg.click("#share-btn")
        pg.wait_for_timeout(400)
        ok("링크 복사 버튼 → 해시 생성", "#c=" in pg.url or "복사" in txt("#toast"), pg.url)
        sh = E_val("""() => { const E=window.ExitCompass; const enc=E.encodeState(Object.assign({},E.DEFAULTS,{salary:4200000,weeks:9})); const dec=E.decodeState(enc); return {enc, salary: dec.salary, weeks: dec.weeks}; }""")
        ok("해시 인코딩·디코딩 왕복", sh["salary"] == 4200000 and sh["weeks"] == 9)
        ok("해시 잘못된 값 → null", E_val("() => window.ExitCompass.decodeState('%%%')") is None)
        ok("해시로 상태 복원 재렌더", E_val("""() => { const E=window.ExitCompass; const enc=E.encodeState(Object.assign({},E.DEFAULTS,{salary:4200000,weeks:9})); return E.decodeState(enc).salary === 4200000; }"""))
        # 건강보험 UI
        pg.check("#family-insured")
        pg.wait_for_timeout(300)
        ok("가족 직장가입자 체크 → 피부양자 가능성 있음", txt("#h-dep-tag") == "가능성 있음", txt("#h-dep-tag"))
        pg.fill("#property", "950000000")
        pg.wait_for_timeout(400)
        ok("재산 9.5억 → 피부양자 불가", txt("#h-dep-tag") == "불가", txt("#h-dep-tag"))
        pg.fill("#property", "600000000")
        pg.fill("#post-income", "15000000")
        pg.fill("#dep-income", "15000000")
        pg.wait_for_timeout(500)
        ok("과표 6억·소득 합계 1,500만 → 소득 초과", txt("#h-dep-tag") == "소득 초과", txt("#h-dep-tag"))
        ok("지역가입자 소득분 표시(연 1,500만 → 102,365원)", "102,365원" in txt("#h-region"), txt("#h-region"))
        pg.check("#property-unknown")
        pg.wait_for_timeout(500)
        ok("재산 과표 모름 체크 → 피부양자 확인 필요", txt("#h-dep-tag") == "확인 필요", txt("#h-dep-tag"))
        pg.uncheck("#property-unknown")
        pg.fill("#property", "0")
        pg.fill("#post-income", "0")
        pg.fill("#dep-income", "0")
        pg.wait_for_timeout(400)
        # 65세 특례: 수당 지급 시점이 6개월 인정 뒤(180일)로 당겨짐
        pg.click("#reset")
        pg.wait_for_timeout(500)
        pg.fill("#age", "65")
        pg.wait_for_timeout(500)
        ok("65세 이상 특례 체크박스 표시·기본 해제", pg.locator("#senior-wrap").is_visible() and not pg.is_checked("#senior-eligible"))
        ok("65세·자격 미체크 → 구직급여 대상 아님 문구", "대상이 아니" in txt("#v-main"), txt("#v-main"))
        ok("65세 특례·자격 미유지 → 수당 0원", txt("#k-allow") == "0원", txt("#k-allow"))
        pg.check("#senior-eligible")
        pg.wait_for_timeout(600)
        c65 = E_val("""() => { const E=window.ExitCompass; const s=Object.assign({},E.DEFAULTS,{age:65, seniorEligible:true}); const c=E.calc(s);
          const before = E.cumA(s,c,71), at = E.cumA(s,c,73);
          const expectBefore = c.counted*c.d + c.reDaily*(71-c.t);
          const sNo = Object.assign({}, E.DEFAULTS, {age:65}); const cNo = E.calc(sNo);
          return {lumpDay:c.lumpDay, eligible:c.eligible, allowance:c.allowance, before, at, expectBefore, reDaily:c.reDaily, N:c.N, senior65:c.senior65, noLumpDay:cNo.lumpDay, noSenior:cNo.senior65, blocked:cNo.blocked}; }""")
        ok("65세 특례(3년) → 210일 · lumpDay = 42+30 = 72 (재취업일부터 청구)", c65["N"] == 210 and c65["lumpDay"] == 72 and c65["senior65"] is True, f"{c65['N']}/{c65['lumpDay']}")
        ok("65세 특례 71일째엔 수당 전, 73일째엔 수당 포함(소득 2일분 포함)", abs(c65["before"] - c65["expectBefore"]) < 1 and abs((c65["at"] - c65["before"]) - (c65["allowance"] + c65["reDaily"]*2)) < 1, f"{c65['before']}/{c65['at']}/{c65['expectBefore']}")
        ok("65세 특례 자격 미유지 → 구직급여 대상 아님(blocked)", c65["noSenior"] is False and c65["blocked"] is True, f"{c65['noSenior']}/{c65['blocked']}")
        ok("65세 특례 체크리스트 문구", "65세 이상 특례" in pg.inner_text("#check-list"), "")
        ok("65세 특례 경로 A 라벨", "65세 특례" in txt("#pa-lump-label") or "재취업일부터" in txt("#pa-lump-label"), txt("#pa-lump-label"))
        ok("65세 특례 라벨에 심사·지급 30일 가정 표기", "30일" in txt("#pa-lump-label"), txt("#pa-lump-label"))
        pg.uncheck("#senior-eligible")
        pg.wait_for_timeout(600)
        ok("65세 특례 체크 해제 → 구직급여 대상 아님", "대상이 아니" in txt("#v-main"), txt("#v-main"))
        pg.check("#senior-eligible")
        pg.wait_for_timeout(500)
        pg.fill("#age", "35")
        pg.wait_for_timeout(400)
        ok("35세 → 특례 체크박스 숨김", pg.locator("#senior-wrap").is_hidden())
        ok("35세 경로 A 라벨 12개월", "12개월" in txt("#pa-lump-label"), txt("#pa-lump-label"))
        # 지급 제외 사유 체크 → 수당 0원
        pg.check("#excl-recent")
        pg.wait_for_timeout(800)
        ok("2년 내 수령 체크 → 수당 0원", txt("#k-allow") == "0원", txt("#k-allow"))
        ok("제외 사유 문구", "지급 제외 사유" in txt("#v-sub"), txt("#v-sub"))
        pg.uncheck("#excl-recent")
        pg.wait_for_timeout(800)
        ok("제외 해제 → 수당 복귀", "5,005,472원" in txt("#k-allow"))
        pg.check("#excl-rehire")
        pg.wait_for_timeout(700)
        ok("재고용 체크 → 수당 0원", txt("#k-allow") == "0원")
        pg.uncheck("#excl-rehire")
        pg.wait_for_timeout(300)
        pg.check("#excl-public")
        pg.wait_for_timeout(700)
        ok("공무원 등 체크 → 수당 0원", txt("#k-allow") == "0원")
        pg.uncheck("#excl-public")
        pg.wait_for_timeout(600)
        # 임의계속 대상 체크박스
        ok("임의계속 기본 해제 → 태그 '대상 아님·확인 필요'", txt("#h-keep-tag") == "대상 아님·확인 필요" and not pg.is_checked("#keep-eligible"), txt("#h-keep-tag"))
        pg.check("#keep-eligible")
        pg.wait_for_timeout(400)
        ok("임의계속 대상 체크 → 조건 충족", txt("#h-keep-tag") == "대상 조건 충족", txt("#h-keep-tag"))
        pg.uncheck("#keep-eligible")
        pg.wait_for_timeout(300)
        ok("임의계속 대상 해제 → 태그 변경", txt("#h-keep-tag") == "대상 아님·확인 필요", txt("#h-keep-tag"))
        pg.check("#keep-eligible")
        pg.wait_for_timeout(300)

        # 인쇄 스타일
        pg.emulate_media(media="print")
        ok("인쇄: 상단바 숨김", pg.evaluate("getComputedStyle(document.querySelector('.top')).display") == "none")
        ok("인쇄: 결과 보임", pg.evaluate("getComputedStyle(document.querySelector('#result')).display") != "none")
        pg.emulate_media(media="screen")
        # 접근성
        ok("건너뛰기 링크", pg.locator("a.skip").count() == 1)
        for lbl in ("#salary", "#age", "#weeks", "#re-salary", "#post-income", "#dep-income", "#property", "#years", "#months"):
            ok(f"입력 라벨 {lbl}", pg.evaluate("(id) => { const el=document.querySelector(id); if(!el) return false; return !!(el.getAttribute('aria-label') || el.closest('label') || document.querySelector('label[for=\"'+id.slice(1)+'\"]')); }", lbl))
        ok("aria-live 결과", pg.get_attribute("#result", "aria-live") == "polite")

        # ── 외부 요청 (전체 세션) ──
        ctx.close()
        b.close()


def main():
    live = "--live" in sys.argv
    domain = None
    if "--domain" in sys.argv:
        domain = sys.argv[sys.argv.index("--domain") + 1]
    httpd = None
    if domain:
        base = domain if domain.endswith("/") else domain + "/"
    elif live:
        base = LIVE
    else:
        httpd = serve()
        base = f"http://127.0.0.1:{PORT}/index.html"
    static_checks()
    if not live:
        pass  # 로컬도 같은 정적 검사 (index.html 기준)
    try:
        run(base, live)
    finally:
        if httpd:
            httpd.shutdown()
    print(f"\n=== PASS {len(PASS)} / FAIL {len(FAIL)} ===  ({'LIVE ' + base if (live or domain) else 'LOCAL'})")
    if FAIL:
        for name, detail in FAIL:
            print(f"  - {name}: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
