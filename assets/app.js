/* 퇴사나침반 EXIT COMPASS — 계산 엔진 + 화면
   근거(확인일 2027-01-01, 1차 출처는 페이지 하단 '출처' 표):
   · 고용보험법 제45조·제46조·제49조·제50조·제64조, 별표 1 (소정급여일수)
   · 고용보험법 시행령 제68조①(대통령령 제37052호, 2026-12-31 공포·2027-01-01 시행):
     상한 = 이직일 최저임금 × 8시간 × 1.374 × 60% → 2027년 70,568원 (2026-12-31까지 이직자 68,100원, 부칙 제2조)
     제84조(조기재취업수당 지급기준), 제85조(미지급일수 1/2), 제86조(12개월 후 청구)
   · 2027년 최저임금 10,700원 → 하한 10,700 × 80% × 8h = 68,480원 (2027-01-01 이후 이직자)
   · 2026년 이직자: 상한 68,100원 / 하한 10,320 × 80% × 8h = 66,048원
   · 2025년 이직자: 상한 66,000원 / 하한 10,030 × 80% × 8h = 64,192원
   · 고용노동부 고시 제2026-71호(2026-11-01 시행): 조기재취업수당 지급제외 임금액 월 3,000,000원
     → 같은 날 이후 구직급여 수급자격 인정 신청자부터 적용. 그 전 신청자는 제2024-60호 5,740,000원
   · 국민건강보험 2027: 건강보험료율 7.19%(동결), 장기요양보험료율 0.9994%(건강보험료 대비 13.90%,
     노인장기요양보험법 시행령 제4조 — 대통령령 제37003호, 2026-12-29 공포·2027-01-01 시행),
     지역가입자 재산부과점수당 211.5원(동결)·월 하한 20,160원 (NHIS 2027년 보험료 안내)
   · 피부양자: 소득 합계 연 2,000만원 이하, 재산세 과표 5.4억원 이하(5.4~9억은 소득 1,000만원 이하)
     — 국민건강보험법 시행규칙 별표 1의2
   · 임의계속가입: 퇴직 전 18개월 중 365일 이상 직장가입자, 최대 36개월 (NHIS 안내)
*/
(function () {
  'use strict';

  var D = {
    YEARS: {
      '2027': { upper: 70568, minWage: 10700, label: '2027년 이직' },
      '2026': { upper: 68100, minWage: 10320, label: '2026년 이직' },
      '2025': { upper: 66000, minWage: 10030, label: '2025년 이직' }
    },
    WAITING: 7,                 // 대기기간 7일 (고용보험법 제49조)
    WAGE_LIMIT_NEW: 3000000,    // 고시 제2026-71호 (2026-11-01 이후 수급자격 인정 신청)
    WAGE_LIMIT_OLD: 5740000,    // 고시 제2024-60호 (2026-10-31까지 신청)
    HMC: { rate: 0.0719, ltc: 0.9994, ltcRatio: 0.9994 / 7.19, propPoint: 211.5,
           keepFactor: 0.5,           // 보험료 경감고시 제9조: 임의계속가입자 보수월액보험료 50% 경감
           regionMin: 20160 },        // 월별보험료액 고시(제2026-280호): 지역가입자 월 하한 20,160원 유지(2027-01-01)
    DEP: { income: 20000000, incomeHi: 10000000, propLow: 540000000, propHigh: 900000000 },
    SENIOR_EXTRA: 30                    // 65세 이상 특례: 재취업일부터 청구 가능 → 심사·지급 1개월로 어림
  };

  var DEFAULTS = {
    salary: 3500000, years: 3, months: 0, age: 35, disabled: false,
    weeks: 6, reSalary: 2800000, reType: 'job', stay12: true,
    year: '2027', applyAfterNov: true, hours: 8,
    exclRehire: false, exclPromise: false, exclRecent: false, exclPublic: false,
    seniorEligible: false,
    postIncome: 0, depIncome: 0, property: 0, familyInsured: false, propertyUnknown: false, keepEligible: false
  };
  var state = {};
  for (var k0 in DEFAULTS) state[k0] = DEFAULTS[k0];

  var $ = function (id) { return document.getElementById(id); };
  var comma = function (n) { return new Intl.NumberFormat('ko-KR').format(Math.round(n)); };
  var won = function (n) { return comma(n) + '원'; };
  var pct = function (r) { return (Math.round(r * 1000) / 10) + '%'; };

  function krwShort(n) {
    n = Math.abs(Math.round(n));
    if (n >= 100000000) {
      var eok = Math.floor(n / 100000000), man = Math.round((n % 100000000) / 10000);
      return eok + '억' + (man ? ' ' + comma(man) + '만' : '') + '원';
    }
    if (n >= 10000) return comma(Math.round(n / 10000)) + '만원';
    return comma(n) + '원';
  }
  function axisLabel(n) {
    if (n === 0) return '0';
    if (n >= 100000000) {
      var e = n / 100000000;
      return (Math.round(e * 10) / 10) + '억';
    }
    return comma(Math.round(n / 10000)) + '만';
  }

  /* ── 제도 규칙 ───────────────────────────── */
  function benefitDays(totalMonths, age, disabled) {
    var senior = age >= 50 || disabled;
    if (totalMonths < 12) return 120;
    if (totalMonths < 36) return senior ? 180 : 150;
    if (totalMonths < 60) return senior ? 210 : 180;
    if (totalMonths < 120) return senior ? 240 : 210;
    return senior ? 270 : 240;
  }

  function dailyBenefit(salary, yearKey, hours) {
    var y = D.YEARS[yearKey] || D.YEARS['2026'];
    var lower = Math.floor(y.minWage * 0.8 * hours);
    var upper = y.upper;
    var dailyAvg = salary * 12 / 365;             // 최근 3개월 평균 월급 → 1일 평균임금(어림)
    var raw = Math.floor(dailyAvg * 0.6);
    var d = Math.min(upper, Math.max(lower, raw));
    var bound = raw > upper ? 'upper' : (raw < lower ? 'lower' : 'raw');
    return { dailyAvg: dailyAvg, raw: raw, lower: lower, upper: upper, d: d, bound: bound,
             minWage: y.minWage };
  }

  /* ── 핵심 계산 ───────────────────────────── */
  function calc(s) {
    var totalMonths = s.years * 12 + s.months;
    var N = benefitDays(totalMonths, s.age, s.disabled);
    var db = dailyBenefit(s.salary, s.year, s.hours);
    var d = db.d;
    var t = s.weeks * 7;                          // 실업 신고일 0일 기준 재취업일
    var counted = Math.max(0, Math.min(N, t - D.WAITING));  // 재취업 전날까지 지난 소정급여일수
    var R = Math.max(0, N - counted);             // 남은 소정급여일수
    var after14 = t >= 15;                        // 실업 신고일부터 14일 지난 후(15일째부터)
    var halfLeft = R * 2 >= N && R > 0;           // 1/2 이상 남음
    var over65 = s.age >= 65;
    var senior65 = over65 && s.seniorEligible !== false;   // 이직 당시 65세 이상 + 65세 전부터 피보험자격 유지
    var notCovered = over65 && !senior65;          // 65세 이후 신규 취업 등 → 구직급여 대상 아님
    var shortInsured = totalMonths < 6;            // 가입기간 6개월 미만 → 피보험단위기간 180일 요건 못 미칠 수 있음
    var noSalary = !(s.salary > 0);
    var blocked = notCovered || shortInsured || noSalary;
    var wageLimit = s.applyAfterNov ? D.WAGE_LIMIT_NEW : D.WAGE_LIMIT_OLD;
    var wageOk = s.reType === 'biz' ? true : (s.reSalary < wageLimit);
    var stayOk = !!s.stay12;
    var exclOk = !(s.exclRehire || s.exclPromise || s.exclRecent || s.exclPublic);
    var eligible = !blocked && after14 && halfLeft && wageOk && stayOk && exclOk && R > 0;
    var allowance = eligible ? Math.floor(R * 0.5 * d) : 0;
    // 청구 시점: 재취업일부터 12개월 뒤(시행령 제86조). 65세 이상 특례는 요건 인정 시 재취업일부터 청구 가능 → 심사·지급 30일로 어림
    var lumpDay = t + (senior65 ? D.SENIOR_EXTRA : 365);

    var totalBenefit = blocked ? 0 : N * d;       // 끝까지 받으면 N × 일액
    var receivedBefore = blocked ? 0 : counted * d; // 재취업 전날까지 받은 금액
    var reDaily = s.reSalary * 12 / 365;          // 재취업 후 하루 소득(월급 기준)
    var delta = (7 + N) - t;                      // 끝까지 수급 시보다 먼저 일하는 일수(음수면 늦음)
    var net = blocked ? 0 : reDaily * delta + allowance - R * d; // A − B (둘 다 12개월 지난 시점)
    var forkMonth = t / 30.4375;
    var endMonth = (7 + N) / 30.4375;
    var lumpMonth = lumpDay / 30.4375;

    return {
      totalMonths: totalMonths, N: N, d: d, db: db, t: t, counted: counted, R: R,
      after14: after14, halfLeft: halfLeft, wageOk: wageOk, stayOk: stayOk, exclOk: exclOk, senior65: senior65,
      over65: over65, notCovered: notCovered, shortInsured: shortInsured, noSalary: noSalary, blocked: blocked,
      lumpDay: lumpDay,
      wageLimit: wageLimit, eligible: eligible, allowance: allowance,
      totalBenefit: totalBenefit, receivedBefore: receivedBefore, reDaily: reDaily,
      delta: delta, net: net, forkMonth: forkMonth, endMonth: endMonth, lumpMonth: lumpMonth,
      remainPct: N ? R / N : 0,
      aTotalAllowance: receivedBefore + allowance,
      bTotalAllowance: totalBenefit
    };
  }

  /* 누적 현금(실업급여 + 조기재취업수당 + 재취업 소득) — day: 실업 신고일 0일 기준 */
  function cumA(s, c, day) {
    if (c.blocked) return 0;
    var allow = Math.min(c.counted, Math.max(0, day - D.WAITING)) * c.d;
    var lump = (c.eligible && day >= c.lumpDay) ? c.allowance : 0;
    var salary = c.reDaily * Math.max(0, day - c.t);
    return allow + lump + salary;
  }
  function cumB(s, c, day) {
    if (c.blocked) return 0;
    var allow = Math.min(c.N, Math.max(0, day - D.WAITING)) * c.d;
    var salary = c.reDaily * Math.max(0, day - (7 + c.N));
    return allow + salary;
  }
  function horizonDays(c, s) {
    var h = Math.max(c.lumpDay + 30, 7 + c.N + 30);
    return Math.ceil(h / 30.4375) * 30.4375;
  }

  /* ── 건강보험료 3갈래 ───────────────────── */
  function health(s) {
    var r = D.HMC.rate, lr = D.HMC.ltcRatio;
    var floor10 = function (x) { return Math.floor(x / 10) * 10; };
    // ① 임의계속가입 — 최근 12개월 평균 보수월액 × 7.19% × 50%(경감고시 제9조) + 장기요양(건강보험료 × 13.90%) + (보수 외 소득이 있으면 별도)
    var h1full = Math.round(s.salary * r);
    var h1 = Math.round(s.salary * r * D.HMC.keepFactor);
    var l1 = floor10(h1 * lr);
    var t1 = h1 + l1;
    // ② 지역가입자 — 소득분(소득월액 × 7.19%) + 재산점수 × 211.5원(별도). 2026년 월 하한 20,160원
    var mIncome = s.postIncome / 12;
    var h2raw = Math.round(mIncome * r);
    var h2 = Math.max(D.HMC.regionMin, h2raw);
    var l2 = floor10(h2 * lr);
    var t2 = h2 + l2;
    var atMin = h2raw <= D.HMC.regionMin;
    // ③ 가족 피부양자
    var limitInc, propState;
    if (s.property <= D.DEP.propLow) { limitInc = D.DEP.income; propState = 'low'; }
    else if (s.property <= D.DEP.propHigh) { limitInc = D.DEP.incomeHi; propState = 'mid'; }
    else { limitInc = -1; propState = 'over'; }
    var dep = { family: !!s.familyInsured, limitInc: limitInc, propState: propState, ok: false, why: '', unknown: !!s.propertyUnknown };
    if (!s.familyInsured) { dep.why = 'none'; }
    else if (s.propertyUnknown) { dep.why = 'unknown'; }
    else if (limitInc < 0) { dep.why = 'prop'; }
    else if (s.depIncome > limitInc) { dep.why = 'income'; }
    else { dep.ok = true; dep.why = 'ok'; }
    return { t1: t1, h1: h1, l1: l1, h1full: h1full, keepEligible: !!s.keepEligible,
             t2: t2, h2: h2, l2: l2, h2raw: h2raw, mIncome: mIncome, atMin: atMin,
             dep: dep };
  }

  /* ── 상태 ↔ 입력 ─────────────────────────── */
  function clampNum(v, lo, hi, dflt) {
    v = Number(v);
    if (!isFinite(v)) return dflt;
    return Math.min(hi, Math.max(lo, v));
  }
  function parseMoneyStr(str) { return Number(String(str).replace(/[^0-9]/g, '')) || 0; }

  function fillFromState() {
    setMoney('salary', state.salary);
    setMoney('re-salary', state.reSalary);
    $('post-income').value = comma(state.postIncome || 0);
    $('dep-income').value = comma(state.depIncome || 0);
    $('property').value = comma(state.property || 0);
    $('age').value = state.age;
    $('years').value = String(state.years);
    $('months').value = String(state.months);
    $('disabled').checked = state.disabled;
    $('weeks').value = state.weeks;
    $('year').value = state.year;
    $('apply-nov').value = state.applyAfterNov ? '1' : '0';
    $('hours').value = String(state.hours);
    $('stay12').checked = state.stay12;
    $('family-insured').checked = state.familyInsured;
    $('excl-rehire').checked = state.exclRehire;
    $('excl-promise').checked = state.exclPromise;
    $('excl-recent').checked = state.exclRecent;
    $('excl-public').checked = state.exclPublic;
    $('senior-eligible').checked = state.seniorEligible;
    $('property-unknown').checked = state.propertyUnknown;
    $('keep-eligible').checked = state.keepEligible;
    $('senior-wrap').style.display = state.age >= 65 ? '' : 'none';
    setPressed('reType', state.reType);
    syncReType();
    updateRangeUI();
    syncQuickChips();
  }
  function syncReType() {
    var biz = state.reType === 'biz';
    var lbl = $('re-salary-label'), hint = $('re-salary-hint'), field = $('re-salary-field');
    if (lbl) lbl.textContent = biz ? '재취업 후 예상 월 사업소득 (세전)' : '재취업 후 예상 월급 (세전)';
    if (hint) hint.style.display = biz ? 'none' : '';
    if (field) field.style.display = '';
  }
  function setMoney(id, v) { $(id).value = v ? comma(v) : ''; }
  function setPressed(group, val) {
    var btns = document.querySelectorAll('[data-' + group + ']');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', btns[i].getAttribute('data-' + group) === String(val) ? 'true' : 'false');
    }
  }
  function syncQuickChips() {
    var map = [['salary', 'salary', state.salary], ['reSalary', 're-salary', state.reSalary], ['weeks', 'weeks', state.weeks]];
    for (var i = 0; i < map.length; i++) {
      var btns = document.querySelectorAll('[data-' + map[i][0] + ']');
      for (var j = 0; j < btns.length; j++) {
        btns[j].setAttribute('aria-pressed', Number(btns[j].getAttribute('data-' + map[i][0])) === Number(map[i][2]) ? 'true' : 'false');
      }
    }
  }
  function updateRangeUI() {
    var r = $('weeks');
    var min = Number(r.min || 0), max = Number(r.max || 24);
    var p = ((Number(r.value) - min) / (max - min)) * 100;
    r.style.setProperty('--fill', p + '%');
  }

  /* ── 렌더 ────────────────────────────────── */
  var animTokens = {};
  function countUp(el, target, fmt) {
    if (!el) return;
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var key = el.id || el.className;
    var cur = el._val;
    var token = (animTokens[key] = (animTokens[key] || 0) + 1);   // 이전 프레임 애니메이션 무효화(빠른 갱신 경로 포함)
    if (reduce || cur === undefined || Math.abs(target - cur) > target * 0.9 + 100000) {
      el._val = target; el.textContent = fmt(target); return;
    }
    var from = cur, start = null, dur = 420;
    function step(ts) {
      if (animTokens[key] !== token) return;
      if (!start) start = ts;
      var p = Math.min(1, (ts - start) / dur);
      var e = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(from + (target - from) * e);
      if (p < 1) requestAnimationFrame(step);
      else { el._val = target; el.textContent = fmt(target); }
    }
    requestAnimationFrame(step);
  }

  function render() {
    var s = state;
    var c = calc(s);
    var h = health(s);

    /* 입력 힌트 */
    var senior = s.age >= 50 || s.disabled;
    $('step2-hint').innerHTML = '이 조건의 소정급여일수는 <b>' + c.N + '일</b> · ' +
      (s.disabled ? '장애인(50세 이상과 같은 표)' : (senior ? '50세 이상' : '50세 미만')) +
      ' · 가입기간 ' + c.totalMonths + '개월' +
      (c.shortInsured ? ' · <b>6개월 미만 — 피보험단위기간 180일 요건을 못 미칠 수 있어요</b>' : '');
    var boundTxt = c.db.bound === 'upper' ? '상한액 적용' : (c.db.bound === 'lower' ? '하한액 적용' : '평균임금의 60% 그대로');
    $('daily-hint').innerHTML = c.noSalary ? '퇴사 전 월급을 입력해 주세요.' : ('평균임금 60% = ' + won(c.db.raw) + ' → ' + boundTxt +
      ' (' + D.YEARS[s.year].label + ', 상한 ' + won(c.db.upper) + ' · 하한 ' + won(c.db.lower) + ')');
    $('weeks-out').textContent = s.weeks + '주';
    $('weeks-sub').textContent = '실업 신고 후 ' + (s.weeks * 7) + '일째 · 소정급여의 ' + Math.round(c.remainPct * 100) + '% 남음';
    $('weeks').setAttribute('aria-valuetext', s.weeks + '주 뒤 재취업, 소정급여일수 ' + Math.round(c.remainPct * 100) + '% 남음');

    /* 판정 밴드 */
    var vmain = $('v-main'), vsub = $('v-sub'), vchips = $('v-chips');
    var cls = 'verdict';
    if (c.noSalary) {
      vmain.innerHTML = '퇴사 전 월급을 입력해 주세요';
      vsub.innerHTML = '월급이 <b>0원</b>이면 계산할 수 없어요. 퇴사 직전 3개월 평균 월급(세전)을 넣으면 바로 계산돼요.';
      cls += ' is-off';
    } else if (c.notCovered) {
      vmain.innerHTML = '구직급여 <em>대상이 아니에요</em>';
      vsub.innerHTML = '이직 당시 <b>65세 이상</b>이면 <b>65세 전부터 피보험자격을 유지</b>한 경우에만 구직급여를 받을 수 있어요. 유지했다면 위 체크박스를 켜면 다시 계산돼요.';
      cls += ' is-off';
    } else if (c.shortInsured) {
      vmain.innerHTML = '구직급여 <em>수급 가능성 낮음</em> — 가입기간 6개월 미만';
      vsub.innerHTML = '이직 전 18개월간 <b>피보험단위기간 180일</b> 요건을 못 미칠 수 있어요(지금 ' + c.totalMonths + '개월). 고용센터에서 피보험단위기간을 확인하세요.';
      cls += ' is-off';
    } else if (c.eligible) {
      vmain.innerHTML = '조기재취업수당 <em>' + won(c.allowance) + '</em>';
      vsub.innerHTML = '실업 신고 <b>' + s.weeks + '주</b> 뒤(' + c.t + '일째) 재취업하면 남은 <b>' + c.R + '일</b>의 절반을 ' +
        '<b>' + (c.senior65 ? '재취업일부터 바로 청구(65세 이상 특례)' : '12개월 뒤 한 번에') + '</b> 받아요. 그때까지 실업급여 <b>' + won(c.receivedBefore) + '</b>은 먼저 받고요.';
    } else if (c.R <= 0) {
      vmain.innerHTML = '조기재취업수당 <em>0원</em> — 남은 급여가 없어요';
      vsub.innerHTML = '실업 신고 <b>' + c.t + '일</b>째면 소정급여일수 <b>' + c.N + '일</b>을 이미 다 지난 뒤예요. 재취업을 서두르거나, “끝까지 받기”와 비교해 보세요.';
    } else {
      var reasons = [];
      if (!c.after14) reasons.push('실업 신고 후 <b>14일</b>이 지나야 해요(지금 ' + c.t + '일째, 15일째부터 가능)');
      if (!c.halfLeft) reasons.push('소정급여일수의 <b>절반 이상</b>이 남아야 해요(남은 ' + c.R + '일 / ' + c.N + '일)');
      if (!c.wageOk) reasons.push('재취업 월급이 <b>' + comma(c.wageLimit) + '원 미만</b>이어야 해요(지금 ' + won(s.reSalary) + ')');
      if (!c.stayOk) reasons.push('재취업 후 <b>' + (c.senior65 ? '6개월' : '12개월') + ' 이상</b> 계속 일해야 해요');
      if (!c.exclOk) reasons.push('<b>지급 제외 사유</b>에 해당해요(체크한 제외 사유)');
      vmain.innerHTML = '조기재취업수당 <em>0원</em> — 조건이 하나 빠졌어요';
      vsub.innerHTML = reasons.join(' · ');
      cls += ' is-off';
    }
    $('verdict').className = cls;
    var chipHtml = '';
    chipHtml += '<span class="vchip' + (c.eligible ? '' : ' is-off') + '">' + (c.eligible ? '요건 충족' : '요건 미충족') + '</span>';
    chipHtml += '<span class="vchip">1일 ' + won(c.d) + '</span>';
    chipHtml += '<span class="vchip">' + c.N + '일</span>';
    chipHtml += '<span class="vchip">남은 ' + Math.round(c.remainPct * 100) + '%</span>';
    if (c.senior65) chipHtml += '<span class="vchip">65세 이상 특례</span>';
    vchips.innerHTML = chipHtml;

    /* KPI */
    countUp($('k-daily'), c.d, won);
    countUp($('k-days'), c.N, function (v) { return Math.round(v) + '일'; });
    countUp($('k-total'), c.totalBenefit, function (v) { return comma(v) + '원'; });
    countUp($('k-allow'), c.allowance, function (v) { return comma(v) + '원'; });
    $('k-daily-s').textContent = boundTxt;
    $('k-days-s').textContent = c.totalMonths + '개월 · ' + (s.disabled ? '장애인' : (senior ? '50세 이상' : '50세 미만'));
    $('k-total-s').textContent = c.blocked ? '수급 요건 미달' : (c.N + '일 × ' + comma(c.d) + '원');
    $('k-allow-s').textContent = c.eligible ? ('남은 ' + c.R + '일의 절반 · ' + (c.senior65 ? '65세 특례 · 재취업일부터 청구' : '12개월 뒤 지급')) : '요건 미충족';

    /* 두 갈래 */
    var hDay = horizonDays(c, s);
    $('pa-total').textContent = won(c.receivedBefore + c.allowance);
    $('pa-allow').textContent = won(c.receivedBefore);
    $('pa-lump').textContent = won(c.allowance);
    $('pa-lump-label').textContent = '조기재취업수당 (' + (c.senior65 ? '65세 특례 · 재취업일부터 청구, 심사·지급 30일 가정' : '12개월 뒤') + ')';
    $('pa-salary').textContent = won(s.reSalary * 12);
    $('pa-final').textContent = won(cumA(s, c, hDay));
    $('pa-sub').textContent = s.weeks + '주 뒤 재취업 · 실업급여 + 수당 (재취업 소득 제외)';
    $('pb-total').textContent = won(c.totalBenefit);
    $('pb-allow').textContent = won(c.totalBenefit);
    $('pb-months').textContent = Math.round(c.endMonth) + '개월쯤';
    $('pb-start').textContent = Math.round(7 + c.N) + '일째 재취업 가정';
    $('pb-final').textContent = won(cumB(s, c, hDay));
    $('pb-sub').textContent = '실업급여 끝까지 · 재취업은 그 뒤';

    /* 차이 밴드 */
    var deltaEl = $('delta');
    var dnum = c.net;
    if (c.blocked) {
      deltaEl.className = 'delta';
      $('delta-ico').textContent = '—';
      $('delta-txt').innerHTML = '수급 요건을 충족하면 두 갈래 누적 현금을 비교해 드려요.';
      $('delta-num').textContent = '—';
    } else if (Math.abs(dnum) < 1) {
      deltaEl.className = 'delta';
      $('delta-ico').textContent = '=';
      $('delta-txt').innerHTML = '두 길의 돈이 <b>같아요</b>. 지금 조건에서는 차이가 없어요. (급여+수당+재취업 소득 합산 그래프 기준)';
      $('delta-num').textContent = '±0원';
    } else if (dnum > 0) {
      deltaEl.className = 'delta';
      $('delta-ico').textContent = '▲';
      $('delta-txt').innerHTML = '<b>급여+수당+소득 합산</b> 기준 — 조기재취업 길이 <b>끝까지 수급보다 ' + krwShort(dnum) + ' 더 남아요</b>. ' +
        '실업급여를 ' + won(c.R * c.d - c.allowance) + ' 덜 받는 대신, ' + Math.max(0, c.delta) + '일 먼저 일해서 버는 돈이 더 커요.';
      $('delta-num').textContent = '＋' + won(dnum);
    } else {
      deltaEl.className = 'delta is-b';
      $('delta-ico').textContent = '▼';
      $('delta-txt').innerHTML = '<b>급여+수당+소득 합산</b> 기준 — 지금 조건에선 <b>끝까지 수급이 ' + krwShort(-dnum) + ' 더 남아요</b>. ' +
        (c.eligible ? '남은 실업급여의 절반을 포기하는 금액이 먼저 일해서 버는 돈보다 커요.' : '조기재취업수당 없이 남은 급여 ' + won(c.R * c.d) + '를 포기하는 셈이에요.');
      $('delta-num').textContent = '−' + won(-dnum);
    }

    renderChart(s, c);
    renderTable(s, c);
    renderChecks(s, c);
    renderHealth(s, h);
    $('result').setAttribute('data-state', c.eligible ? 'eligible' : 'ineligible');
    window.__exitResult = c;
  }

  /* ── 그래프 ──────────────────────────────── */
  var chartW = 0;
  function renderChart(s, c) {
    var small = (window.innerWidth || 1280) < 560;
    var W = small ? 400 : 640, H = small ? 252 : 300, padL = small ? 44 : 56, padR = small ? 10 : 14, padT = small ? 16 : 18, padB = small ? 30 : 34;
    var fs = small ? 10.5 : 10.5, fs2 = small ? 10 : 11;
    chartW = W;
    var Hd = horizonDays(c, s);
    var M = Math.round(Hd / 30.4375);
    var pts = [];
    for (var k = 0; k <= M; k++) {
      var day = k * 30.4375;
      pts.push({ k: k, day: day, a: cumA(s, c, day), b: cumB(s, c, day) });
    }
    var ymaxRaw = Math.max(pts[M].a, pts[M].b, 1);
    var pow = Math.pow(10, Math.floor(Math.log(ymaxRaw) / Math.LN10));
    var mult = ymaxRaw / pow;
    var nice = mult <= 1 ? 1 : mult <= 2 ? 2 : mult <= 2.5 ? 2.5 : mult <= 5 ? 5 : 10;
    var ymax = nice * pow;
    function X(k) { return padL + (k / M) * (W - padL - padR); }
    function Y(v) { return padT + (1 - v / ymax) * (H - padT - padB); }

    function pathFor(key) {
      var d = '';
      for (var i = 0; i < pts.length; i++) d += (i ? 'L' : 'M') + X(pts[i].k).toFixed(1) + ' ' + Y(pts[i][key]).toFixed(1);
      return d;
    }
    var grid = '', yl = '';
    for (var g = 0; g <= 4; g++) {
      var v = ymax * g / 4, y = Y(v);
      grid += '<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + y.toFixed(1) +
        '" stroke="rgba(13,26,38,' + (g === 0 ? '.2' : '.08') + '" stroke-width="1"/>';
      yl += '<text x="' + (padL - 7) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" font-size="' + fs + '" fill="#7B8FA3">' + axisLabel(v) + '</text>';
    }
    var step = M <= 8 ? 1 : (M <= 12 ? 2 : 3);
    var xl = '';
    for (var xk = 0; xk <= M; xk += step) {
      var lab = xk === 0 ? '0' : (xk === M ? M + '개월' : String(xk));
      xl += '<text x="' + X(xk).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="' + fs + '" fill="#7B8FA3">' + lab + '</text>';
    }
    if ((M % step) !== 0) xl += '<text x="' + X(M).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="end" font-size="' + fs + '" fill="#7B8FA3">' + M + '개월</text>';

    var forkX = X(Math.min(M, c.forkMonth));
    var marks = '';
    marks += '<line x1="' + forkX.toFixed(1) + '" y1="' + padT + '" x2="' + forkX.toFixed(1) + '" y2="' + (H - padB) +
      '" stroke="rgba(14,147,168,.35)" stroke-width="1.2" stroke-dasharray="3 4"/>';
    marks += '<text x="' + Math.min(W - 74, forkX + 5).toFixed(1) + '" y="' + (padT + 11) + '" font-size="' + fs + '" font-weight="700" fill="#0A7385">재취업 ' + s.weeks + '주</text>';

    if (c.eligible && c.lumpMonth <= M) {
      var lx = X(c.lumpDay / 30.4375), ly = Y(cumA(s, c, c.lumpDay));
      marks += '<circle cx="' + lx.toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="4.5" fill="#0E93A8" stroke="#fff" stroke-width="1.6"/>';
      marks += '<text x="' + (lx - 8).toFixed(1) + '" y="' + (ly - 9).toFixed(1) + '" font-size="' + fs + '" font-weight="700" fill="#0A7385" text-anchor="end">수당 ' + krwShort(c.allowance) + '</text>';
    }
    if (c.endMonth <= M) {
      var ex = X((7 + c.N) / 30.4375), ey = Y(cumB(s, c, 7 + c.N));
      marks += '<circle cx="' + ex.toFixed(1) + '" cy="' + ey.toFixed(1) + '" r="4" fill="#DB8B1F" stroke="#fff" stroke-width="1.6"/>';
      marks += '<text x="' + Math.max(padL + 30, Math.min(W - 40, ex)).toFixed(1) + '" y="' + (ey + 17).toFixed(1) + '" font-size="' + fs + '" font-weight="700" fill="#9C6311" text-anchor="middle">수급 종료</text>';
    }

    var svg = '<svg class="chart-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' +
      '두 갈래 길의 누적 현금 그래프. ' + M + '개월 뒤 조기재취업 길은 ' + won(cumA(s, c, Hd)) + ', 끝까지 수급 길은 ' + won(cumB(s, c, Hd)) + '입니다.">' +
      '<defs><linearGradient id="areaA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5CE1E6" stop-opacity=".22"/><stop offset="1" stop-color="#5CE1E6" stop-opacity="0"/></linearGradient></defs>' +
      grid + yl + xl +
      '<path d="' + pathFor('a') + 'L' + X(M).toFixed(1) + ' ' + Y(0).toFixed(1) + 'L' + padL + ' ' + Y(0).toFixed(1) + 'Z" fill="url(#areaA)"/>' +
      marks +
      '<path class="chart-line la" d="' + pathFor('a') + '" stroke="#0E93A8" pathLength="1"/>' +
      '<path class="chart-line lb" d="' + pathFor('b') + '" stroke="#DB8B1F" pathLength="1"/>' +
      '</svg>';
    $('chart').innerHTML = svg;
    $('chart-range').textContent = M + '개월 · ' + D.YEARS[s.year].label + ' · ' + Math.round(7 + c.N) + '일 수급 기준';
  }

  /* ── 월별 표 ─────────────────────────────── */
  function renderTable(s, c) {
    var Hd = horizonDays(c, s), M = Math.round(Hd / 30.4375);
    var rows = '<tr><th>개월</th><th>조기재취업 (A)</th><th>끝까지 수급 (B)</th><th>차이 (A−B)</th></tr>';
    for (var k = 0; k <= M; k++) {
      var day = k * 30.4375;
      var a = cumA(s, c, day), b = cumB(s, c, day), dd = a - b;
      rows += '<tr><td>' + k + '개월' + (k === 0 ? '' : '') + '</td><td class="a">' + won(a) + '</td><td class="b">' + won(b) +
        '</td><td>' + (dd > 0 ? '＋' : dd < 0 ? '−' : '') + won(Math.abs(dd)) + '</td></tr>';
    }
    $('mtable').innerHTML = rows;
  }

  /* ── 요건 체크리스트 ─────────────────────── */
  function renderChecks(s, c) {
    var items = [];
    if (c.notCovered) items.push(['no', false, '이직 당시 65세 이상 + 65세 전부터 피보험자격 유지', '미충족 — 구직급여 대상이 아니에요(65세 이후 신규 가입은 제외)']);
    if (c.shortInsured) items.push(['no', false, '이직 전 18개월간 피보험단위기간 180일 이상', '가입기간 ' + c.totalMonths + '개월 — 6개월 미만이면 180일에 못 미칠 수 있어요']);
    if (c.noSalary) items.push(['no', false, '퇴사 전 월급 입력', '월급을 입력해야 계산할 수 있어요']);
    items.push([c.after14 ? 'ok' : 'no', c.after14, '실업 신고일부터 14일 지난 뒤(15일째부터) 재취업',
      '지금 ' + c.t + '일째 ' + (c.after14 ? '— 통과' : '— 15일째부터 가능')]);
    items.push([c.halfLeft ? 'ok' : 'no', c.halfLeft, '재취업 전날 기준 소정급여일수 1/2 이상 남음',
      '남은 ' + c.R + '일 / ' + c.N + '일 (' + Math.round(c.remainPct * 100) + '%)']);
    if (s.reType === 'biz') {
      items.push(['ok', true, '자영업은 재취업 임금 기준 없음', '12개월 이상 사업을 영위해야 해요']);
    } else {
      items.push([c.wageOk ? 'ok' : 'no', c.wageOk, '재취업 월평균 임금이 기준 미만',
        (s.applyAfterNov ? '2026-11-01 이후 신청 → 월 ' + comma(D.WAGE_LIMIT_NEW) + '원 미만' : '2026-10-31 이전 신청 → 월 ' + comma(D.WAGE_LIMIT_OLD) + '원 미만') +
        ' · 지금 ' + won(s.reSalary)]);
    }
    items.push([c.stayOk ? 'ok' : 'no', c.stayOk, (c.senior65 ? '6개월 이상 계속 고용될 것으로 인정(65세 이상 특례)' : '12개월 이상 계속 고용(사업 영위)'),
      c.senior65 ? '이직 당시 65세 이상 + 65세 전부터 피보험자격 유지 + 고용센터 인정' : '사업주가 바뀌어도 기간이 끊기지 않으면 인정']);
    items.push([c.exclOk ? 'ok' : 'no', c.exclOk, '지급 제외 사유에 해당하지 않음',
      c.exclOk ? '재고용·사전 채용 약속·2년 내 수령·공무원 등 아님' : '체크한 제외 사유(재고용·사전 약속·2년 내 수령·공무원 등)에 해당']);
    var ask = [
      ['수급자격 인정 — 비자발적 이직, 이직 전 18개월간 피보험단위기간 180일 이상', '고용24·고용센터 심사 (자발적 퇴사는 원칙 제외)']
    ];
    var html = '';
    for (var i = 0; i < items.length; i++) {
      html += '<li><span class="chip ' + items[i][0] + '">' + (items[i][1] ? '충족' : '미충족') + '</span><div><b>' + items[i][2] + '</b> · ' + items[i][3] + '</div></li>';
    }
    for (var j = 0; j < ask.length; j++) {
      html += '<li><span class="chip ask">직접 확인</span><div><b>' + ask[j][0] + '</b> · ' + ask[j][1] + '</div></li>';
    }
    $('check-list').innerHTML = html;
    $('check-note').innerHTML = '금액은 <b>구직급여일액 × 미지급일수 × 1/2</b>(시행령 제85조). 실제 미지급일수는 고용센터가 정한 실업인정 내역을 기준으로 확인하세요. ' +
      '청구 시점은 재취업일부터 <b>' + (c.senior65 ? '바로 가능(65세 이상 특례 — 6개월 이상 계속 고용될 것으로 센터 인정을 받으면)' : '12개월 뒤') + '</b>(시행령 제86조).' +
      (c.senior65 ? ' 65세 이상 특례의 심사·지급 기간은 <b>30일로 가정</b>했어요.' : '');
  }

  /* ── 건강보험 카드 ───────────────────────── */
  function renderHealth(s, h) {
    $('h-keep').textContent = won(h.t1) + ' /월';
    $('h-keep-sub').innerHTML = '건강 ' + won(h.h1) + ' + 장기요양 ' + won(h.l1) +
      '<br>보험료율 7.19%의 50% 경감 반영(경감 전 ' + won(h.h1full) + ') · 직장 다닐 때 본인 부담과 같은 수준';
    var kt = $('h-keep-tag');
    kt.className = 'tag' + (h.keepEligible ? '' : ' warn');
    kt.textContent = h.keepEligible ? '대상 조건 충족' : '대상 아님·확인 필요';
    $('h-region').textContent = won(h.t2) + ' + 재산분';
    $('h-region-sub').innerHTML = h.atMin
      ? '소득이 적어 <b>최저보험료</b>(건강 20,160 + 장기요양) 적용 · 재산분은 별도'
      : '연소득 ' + won(s.postIncome) + ' 기준 소득분 (월 ' + won(h.mIncome) + ' × 7.19%) + 장기요양 · 재산분은 별도';
    var depTag = $('h-dep-tag'), depTxt = $('h-dep-txt');
    if (!h.dep.family) {
      depTag.className = 'tag warn'; depTag.textContent = '해당 없음';
      depTxt.innerHTML = '가족 중 <b>직장가입자</b>가 있어야 피부양자로 등록할 수 있어요. 없으면 지역가입자로 전환돼요.';
    } else if (h.dep.why === 'unknown') {
      depTag.className = 'tag warn'; depTag.textContent = '확인 필요';
      depTxt.innerHTML = '재산세 과표를 모르면 피부양자 여부를 단정할 수 없어요. 소득 합계 ' + won(s.depIncome) + '은 기준 안이지만 <b>재산 과표 5.4억·9억</b>과 <b>부양요건</b>을 공단 피부양자 조회로 확인하세요.';
    } else if (h.dep.why === 'prop') {
      depTag.className = 'tag no'; depTag.textContent = '불가';
      depTxt.innerHTML = '재산세 과세표준이 <b>9억원</b>을 넘어요. 소득과 관계없이 피부양자가 될 수 없어요.';
    } else if (h.dep.why === 'income') {
      depTag.className = 'tag no'; depTag.textContent = '소득 초과';
      depTxt.innerHTML = '연 소득 합계 ' + won(s.depIncome) + '이 기준 <b>' + comma(h.dep.limitInc) + '원</b>을 넘어요' +
        (h.dep.propState === 'mid' ? ' (과표 5.4억 초과 → 1,000만원 기준)' : '') + '. 지역가입자로 전환돼요.';
    } else {
      depTag.className = 'tag'; depTag.textContent = '가능성 있음';
      depTxt.innerHTML = '소득 합계 ' + won(s.depIncome) + ' ≤ ' + comma(h.dep.limitInc) + '원 · 재산 과표 ' + won(s.property) +
        ' ≤ ' + (h.dep.propState === 'mid' ? '9억원(소득 1,000만원 기준)' : '5.4억원') + '. ' +
        '<b>부양요건(생계 유지)·사업소득·기혼자 부부 둘 다 충족</b> 여부는 공단 확인이 필요해요. ' +
        '피부양자 소득 요건은 위 칸에 넣은 <b>소득 합계</b>(근로 총급여·연금 전액 등) 기준이에요.';
    }
  }

  /* ── 링크 공유(해시) ─────────────────────── */
  function encodeState(st) {
    var o = {};
    for (var k in DEFAULTS) o[k] = st[k];
    var json = JSON.stringify(o);
    return btoa(encodeURIComponent(json)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  }
  function decodeState(str) {
    try {
      var b = String(str).replace(/-/g, '+').replace(/_/g, '/');
      while (b.length % 4) b += '=';
      var o = JSON.parse(decodeURIComponent(atob(b)));
      var out = {};
      for (var k in DEFAULTS) out[k] = (o && typeof o[k] !== 'undefined') ? o[k] : DEFAULTS[k];
      // 최소 검증
      out.salary = clampNum(out.salary, 0, 100000000, DEFAULTS.salary);
      out.reSalary = clampNum(out.reSalary, 0, 100000000, DEFAULTS.reSalary);
      out.postIncome = clampNum(out.postIncome, 0, 1000000000, 0);
      out.depIncome = clampNum(out.depIncome, 0, 1000000000, 0);
      out.property = clampNum(out.property, 0, 10000000000, 0);
      out.age = Math.round(clampNum(out.age, 18, 99, DEFAULTS.age));
      out.years = clampNum(out.years, 0, 40, DEFAULTS.years);
      out.months = clampNum(out.months, 0, 11, DEFAULTS.months);
      out.weeks = Math.round(clampNum(out.weeks, 1, 24, DEFAULTS.weeks));
      out.hours = clampNum(out.hours, 4, 8, DEFAULTS.hours);
      out.disabled = !!out.disabled; out.stay12 = out.stay12 !== false; out.familyInsured = !!out.familyInsured;
      out.exclRehire = !!out.exclRehire; out.exclPromise = !!out.exclPromise; out.exclRecent = !!out.exclRecent; out.exclPublic = !!out.exclPublic;
      out.seniorEligible = out.seniorEligible !== false; out.propertyUnknown = !!out.propertyUnknown;
      out.keepEligible = out.keepEligible !== false;
      out.applyAfterNov = out.applyAfterNov !== false;
      out.year = (String(out.year) === '2025' || String(out.year) === '2026') ? String(out.year) : '2027';
      out.reType = out.reType === 'biz' ? 'biz' : 'job';
      return out;
    } catch (e) { return null; }
  }
  var toastTimer;
  function toast(msg) {
    var el = $('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2200);
  }

  /* ── 이벤트 연결 ─────────────────────────── */
  function bind() {
    $('salary').addEventListener('input', function () {
      var v = parseMoneyStr(this.value);
      this.value = v ? comma(v) : '';
      state.salary = v; syncQuickChips(); render();
    });
    $('re-salary').addEventListener('input', function () {
      var v = parseMoneyStr(this.value);
      this.value = v ? comma(v) : '';
      state.reSalary = v; syncQuickChips(); render();
    });
    $('post-income').addEventListener('input', function () {
      var v = parseMoneyStr(this.value);
      this.value = v ? comma(v) : '';
      state.postIncome = v; render();
    });
    $('dep-income').addEventListener('input', function () {
      var v = parseMoneyStr(this.value);
      this.value = v ? comma(v) : '';
      state.depIncome = v; render();
    });
    $('property').addEventListener('input', function () {
      var v = parseMoneyStr(this.value);
      this.value = v ? comma(v) : '';
      state.property = v; render();
    });
    $('age').addEventListener('input', function () {
      state.age = Math.round(clampNum(this.value, 18, 99, DEFAULTS.age));
      if (this.value !== '' && Number(this.value) !== state.age) this.value = state.age;
      $('senior-wrap').style.display = state.age >= 65 ? '' : 'none';
      render();
    });
    $('years').addEventListener('change', function () { state.years = Number(this.value); render(); });
    $('months').addEventListener('change', function () { state.months = Number(this.value); render(); });
    $('disabled').addEventListener('change', function () { state.disabled = this.checked; render(); });
    $('weeks').addEventListener('input', function () {
      state.weeks = Number(this.value); updateRangeUI(); render();
    });
    $('year').addEventListener('change', function () { state.year = this.value; render(); });
    $('apply-nov').addEventListener('change', function () { state.applyAfterNov = this.value === '1'; render(); });
    $('hours').addEventListener('change', function () { state.hours = Number(this.value); render(); });
    $('stay12').addEventListener('change', function () { state.stay12 = this.checked; render(); });
    $('family-insured').addEventListener('change', function () { state.familyInsured = this.checked; render(); });
    $('excl-rehire').addEventListener('change', function () { state.exclRehire = this.checked; render(); });
    $('excl-promise').addEventListener('change', function () { state.exclPromise = this.checked; render(); });
    $('excl-recent').addEventListener('change', function () { state.exclRecent = this.checked; render(); });
    $('excl-public').addEventListener('change', function () { state.exclPublic = this.checked; render(); });
    $('senior-eligible').addEventListener('change', function () { state.seniorEligible = this.checked; render(); });
    $('property-unknown').addEventListener('change', function () { state.propertyUnknown = this.checked; render(); });
    $('keep-eligible').addEventListener('change', function () { state.keepEligible = this.checked; render(); });

    // 빠른 선택 칩
    var qs = document.querySelectorAll('.qchip');
    for (var i = 0; i < qs.length; i++) {
      qs[i].addEventListener('click', function () {
        if (this.hasAttribute('data-salary')) { state.salary = Number(this.getAttribute('data-salary')); setMoney('salary', state.salary); }
        if (this.hasAttribute('data-reSalary')) { state.reSalary = Number(this.getAttribute('data-reSalary')); setMoney('re-salary', state.reSalary); }
        if (this.hasAttribute('data-weeks')) { state.weeks = Number(this.getAttribute('data-weeks')); $('weeks').value = state.weeks; updateRangeUI(); }
        syncQuickChips(); render();
      });
    }
    var segs = document.querySelectorAll('[data-reType]');
    for (var j = 0; j < segs.length; j++) {
      segs[j].addEventListener('click', function () {
        state.reType = this.getAttribute('data-reType');
        setPressed('reType', state.reType);
        syncReType();
        render();
      });
    }
    $('reset').addEventListener('click', function () {
      for (var k in DEFAULTS) state[k] = DEFAULTS[k];
      fillFromState();
      render();
      toast('예시값으로 되돌렸어요');
    });
    $('share-btn').addEventListener('click', function () {
      var url = location.href.split('#')[0] + '#c=' + encodeState(state);
      try { history.replaceState(null, '', '#c=' + encodeState(state)); } catch (e) {}
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { toast('이 조건 링크(입력값 포함)를 복사했어요'); },
          function () { toast('주소창의 링크를 복사해 주세요'); });
      } else { toast('주소창의 링크를 복사해 주세요'); }
    });
    $('print-btn').addEventListener('click', function () { window.print(); });
    var rt;
    window.addEventListener('resize', function () {
      clearTimeout(rt);
      rt = setTimeout(function () {
        var small = (window.innerWidth || 1280) < 560;
        if ((small ? 400 : 640) !== chartW) render();
      }, 160);
    });
  }

  /* ── 시작 ────────────────────────────────── */
  function fillSelects() {
    var y = '';
    for (var i = 0; i <= 30; i++) y += '<option value="' + i + '">' + i + '년</option>';
    $('years').innerHTML = y;
    var mo = '';
    for (var j = 0; j <= 11; j++) mo += '<option value="' + j + '">' + j + '개월</option>';
    $('months').innerHTML = mo;
  }
  function init() {
    fillSelects();
    // 해시에 담긴 조건 복원
    var m = /[#&]c=([A-Za-z0-9_\-]+)/.exec(location.hash || '');
    if (m) {
      var dec = decodeState(m[1]);
      if (dec) state = dec;
    }
    bind();
    fillFromState();
    render();
  }

  window.ExitCompass = {
    D: D, DEFAULTS: DEFAULTS, calc: calc, health: health, dailyBenefit: dailyBenefit,
    benefitDays: benefitDays, cumA: cumA, cumB: cumB, horizonDays: horizonDays,
    encodeState: encodeState, decodeState: decodeState,
    getState: function () { return state; },
    setState: function (patch) { for (var k in patch) state[k] = patch[k]; fillFromState(); render(); }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
