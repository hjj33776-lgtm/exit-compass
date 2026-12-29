#!/usr/bin/env python3
"""퇴사나침반(EXIT COMPASS) 빌드 — index.src.html + assets + 공방 공통 레이어 → index.html.

사용: python3 work/venture/exit_compass/build.py
"""
from __future__ import annotations

import datetime
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import pf_mate as M  # noqa: E402
from brand_marks import mark  # noqa: E402

DOMAIN = "https://exit.pickteller.com/"
HERE = "exit"

# 딸깍공방 24칩(23개 도구 + 허브). 순서·표기는 brand_sync.TOOLS 와 같다.
TOOLS = [
    ("tax", "환급시계", "tax", "TAXCLOCK"),
    ("forms", "서식자판기", "forms", "FORMS"),
    ("quote", "견적방패", "quote", "QUOTE SHIELD"),
    ("payout", "정산저울", "payout", "PAYOUT SCALE"),
    ("seller", "팔면얼마", "seller", "SELLER FEE"),
    ("homeshop", "진짜총액", "homeshop", "REAL PRICE"),
    ("care", "효도영수증", "care", "CARE BENEFIT"),
    ("stay", "요양갈림길", "stay", "CARE FORK"),
    ("pension", "연금 출발선", "pension", "PENSION START"),
    ("chairstack", "ChairStack", "chairstack", "DENTAL STACK"),
    ("lens", "혜택돋보기", "benefit", "BENEFIT LENS"),
    ("saju", "팔자나침반", "saju", "PALJA COMPASS"),
    ("vitals", "건강계기판", "vitals", "VITALS GAUGE"),
    ("imo", "이모딱지", "imo", "IMO DDAKJI"),
    ("exit", "퇴사나침반", "exit", "EXIT COMPASS"),
    ("lighthouse", "간병등대", "lighthouse", "CARE LIGHTHOUSE"),
    ("jeonse", "전세문턱", "jeonse", "JEONSE THRESHOLD"),
    ("customs", "직구통관체크", "customs", "CUSTOMS PASS"),
    ("rental", "보편문턱", "rental", "RENTAL THRESHOLD"),
    ("alba", "알바보험돋보기", "alba", "ALBA INSURANCE"),
    ("relocate", "이전수당", "move", "RELOCATE BENEFIT"),
    ("implant", "임플란트 문턱", "implant", "IMPLANT GATE"),
    ("aipass", "AI 성장권 판정기", "aipass", "AI GROWTH PASS"),
    ("hub", "딸깍공방", "pickteller.com", "PICKTELLER LAB"),
]

MATE_LINE = ("월급·가입기간·나이·재취업 시점만 넣으면 <b>두 갈래 길</b>의 돈을 계산해 줄게요. "
             "슬라이더를 움직여 보세요")
MATE_NOTE = ("숫자는 모두 세전이에요. 실제 수급 자격과 금액은 고용24·고용센터 심사로 정해져요.")
MATE_WORDS = [
    ("구직급여일액", "하루치 실업급여. 퇴직 전 평균임금의 60%가 기본이고, 2026년 <b>1일 8시간 기준</b> 하루 <b>66,048~68,100원</b>으로 묶여요."),
    ("소정급여일수", "받을 수 있는 실업급여 일수. 가입기간과 나이로 정해져 <b>120~270일</b>이에요."),
    ("평균임금", "퇴직 직전 3개월 동안 받은 임금을 그 기간 일수로 나눈 하루 평균. 상여·수당도 들어가요."),
    ("대기기간", "실업 신고일부터 <b>7일</b>. 이 기간에는 실업급여를 받지 못해요(건설일용 제외)."),
    ("피보험단위기간", "보수를 받은 날. 이직 전 18개월 동안 <b>180일 이상</b>이어야 수급자격이 생겨요."),
    ("조기재취업수당", "실업급여를 절반 이상 남기고 일찍 재취업해 12개월 이상 계속 일하면, 남은 급여의 절반을 한 번에 받는 돈."),
    ("미지급일수", "아직 받지 않은 소정급여일수. 조기재취업수당은 이 일수의 절반에 하루치 급여를 곱한 금액이에요."),
    ("임의계속가입", "퇴사 후에도 직장가입자 보험료(보험료율 7.19%의 <b>50% 경감</b>)를 최대 36개월 낼 수 있는 제도. 임의계속보험료가 지역보험료보다 적으면 유리해요."),
    ("지역가입자", "직장·피부양자가 아닌 사람. 소득월액 × 7.19%에 재산 점수 × 211.5원을 더해 내고, 소득이 적어도 월 하한 <b>20,160원</b>은 나와요."),
    ("피부양자", "직장가입자의 피부양자로 등록돼 건강보험료를 안 내는 상태. 소득 연 2,000만원, 재산세 과표 5.4억원(초과~9억은 소득 1,000만원) 이하여야 해요."),
]


def family_bar(indent: str = "    ") -> str:
    rows = [f'{indent}<nav class="pf-family" aria-label="딸깍공방 무료 도구">']
    for key, name, sub, en in TOOLS:
        here = key == HERE
        if here:
            rows.append(f'{indent}  <a class="pf-tool is-here" aria-current="page" href="./" title="{name} — 퇴사나침반">')
        elif key == "hub":
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://pickteller.com/" title="딸깍공방 — pickteller.com">')
        else:
            rows.append(f'{indent}  <a class="pf-tool" target="_blank" rel="noopener" href="https://{sub}.pickteller.com/" title="{name} — {sub}.pickteller.com">')
        rows.append(f'{indent}    <span class="pf-mark" aria-hidden="true">{mark(key, 30, suffix="nav")}</span>')
        rows.append(f'{indent}    <span class="pf-txt"><b>{name}</b><i>{en}</i></span>')
        rows.append(f"{indent}  </a>")
    rows.append(f"{indent}</nav>")
    return "\n".join(rows)


def main() -> int:
    src = (ROOT / "index.src.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "app.css").read_text(encoding="utf-8")
    js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
    mate = M.guide(MATE_LINE, note=MATE_NOTE, c1="#0E93A8", c2="#5CE1E6", sfx="ec") + "\n" + \
        M.words(MATE_WORDS, sfx="ec", c1="#0E93A8", lead="어려운 용어 10개를 한 줄로 풀었습니다.")
    out = src
    out = out.replace("__APP_CSS__", css)
    out = out.replace("__PF_MATE_CSS__", M.CSS)
    out = out.replace("__PF_MOTION__", M.MOTION_JS)
    out = out.replace("__APP_JS__", js)
    out = out.replace("<!--PF_MATE-->", '<div class="pf-mate-wrap">\n' + mate + "\n</div>")
    out = out.replace("<!--PF_BRAND_MARK-->", mark("exit", 34, suffix="hd"))
    out = out.replace("<!--PF_FAMILY-->", family_bar())
    for ph in ("__APP_CSS__", "__APP_JS__", "<!--PF_MATE-->", "<!--PF_FAMILY-->", "<!--PF_BRAND_MARK-->"):
        if ph in out:
            raise SystemExit(f"자리표시자 남음: {ph}")
    (ROOT / "index.html").write_text(out, encoding="utf-8")

    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}sitemap.xml\n", encoding="utf-8")
    today = datetime.date.today().isoformat()
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url>\n    <loc>{DOMAIN}</loc>\n    <lastmod>{today}</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>\n</urlset>\n',
        encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"index.html {len(out)/1024:.1f}KB · 패밀리 칩 {len(TOOLS)}개 · 용어 {len(MATE_WORDS)}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
