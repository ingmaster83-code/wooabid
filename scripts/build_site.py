# -*- coding: utf-8 -*-
"""우아입찰 정적 사이트 생성기 → _site/.  사용: python scripts/build_site.py  (data/bids.json.gz 필요: scripts/fetch.py)"""
import sys, json, gzip, shutil, time, collections, pathlib, datetime as dt
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

D = json.loads(gzip.decompress((ROOT / "data" / "bids.json.gz").read_bytes()).decode("utf-8"))
B = D["bids"]
NOW = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M:%S")
ORG_MIN = 3          # 공고가 이 건수 이상인 기관·업종만 별도 페이지

SIDO = ["서울특별시", "부산광역시", "대구광역시", "인천광역시", "전남광주통합특별시", "광주광역시", "대전광역시", "울산광역시", "세종특별자치시",
        "경기도", "강원특별자치도", "충청북도", "충청남도", "전북특별자치도", "전라남도", "경상북도", "경상남도", "제주특별자치도"]
ETC = "전국·기타"

def region(b):
    for k in ("cnstrtsiteRgnNm", "dminsttNm", "ntceInsttNm"):
        v = b.get(k, "")
        for s in SIDO:
            if v.startswith(s):
                return s
    return ETC

def won(v):
    try: n = int(float(v))
    except Exception: return ""
    if n <= 1: return ""
    if n >= 100000000:
        eok, man = divmod(n // 10000, 10000)
        return "%s억%s원" % (num(eok), (" %s만" % num(man)) if man else "")
    if n >= 10000: return "%s만원" % num(n // 10000)
    return "%s원" % num(n)

def day(s): return s[:10].replace("-", ".") if s else ""
def when(s): return (s[:10].replace("-", ".") + " " + s[11:16]) if s else ""

for b in B:
    b["region"] = region(b)
    b["type"] = b.get("mainCnsttyNm") if b["kind"] == "공사" else b.get("dtilPrdctClsfcNoNm") if b["kind"] == "물품" else b.get("pubPrcrmntClsfcNm")
    b["org"] = b.get("dminsttNm") or b.get("ntceInsttNm") or "기관 미표시"
    b["price"] = won(b.get("presmptPrce")) or won(b.get("asignBdgtAmt") or b.get("bdgtAmt"))
    b["cancel"] = b.get("ntceKindNm") == "취소공고"
    b["open"] = not b["cancel"] and b.get("bidClseDt", "") > NOW
    b["path"] = "/notice/%s/" % b["bidNtceNo"]
B.sort(key=lambda b: b.get("bidNtceDt", ""), reverse=True)

def order(lst):
    """진행 중(마감 빠른 순) 다음에 마감·취소(최근 공고 순)"""
    return sorted((b for b in lst if b["open"]), key=lambda b: b["bidClseDt"]) + [b for b in lst if not b["open"]]

BY_ORG = collections.defaultdict(list); BY_TYPE = collections.defaultdict(list); BY_REG = collections.defaultdict(list)
for b in B:
    BY_ORG[b["org"]].append(b); BY_REG[b["region"]].append(b)
    if b["type"]: BY_TYPE[(b["kind"], b["type"])].append(b)
os_, ts_ = Slugger(), Slugger()
ORGS = {o: "/org/%s/" % os_(o, 60) for o in sorted(BY_ORG) if len(BY_ORG[o]) >= ORG_MIN}
TYPES = {k: "/type/%s/" % ts_("%s %s" % k, 60) for k in sorted(BY_TYPE) if len(BY_TYPE[k]) >= ORG_MIN}
REGS = {r: "/region/%s/" % sl(r) for r in SIDO + [ETC] if BY_REG.get(r)}

def alink(u, t): return '<a href="%s">%s</a>' % (u, esc(t))
def org_link(o): return alink(ORGS[o], o) if o in ORGS else esc(o)

def state(b):
    if b["cancel"]: return '<span class="badge closed">취소</span>'
    if not b.get("bidClseDt"): return '<span class="badge closed">마감일 원문 확인</span>'
    if not b["open"]: return '<span class="badge closed">마감</span>'
    return '<span class="badge" data-close="%s">마감 %s</span>' % (b["bidClseDt"].replace(" ", "T"), b["bidClseDt"][5:10].replace("-", "."))

# 빌드 뒤에 마감된 공고는 화면에서 바꿔 표시
CLOSE_JS = ("<script>document.querySelectorAll('[data-close]').forEach(function(e){if(new Date(e.dataset.close+'+09:00')<new Date()){e.textContent='마감';e.classList.add('closed');}});</script>")
BH = ["공고명", "수요기관", "추정가격", "상태"]
def brows(lst, show_org=True):
    return [[alink(b["path"], b.get("bidNtceNm", b["bidNtceNo"])), org_link(b["org"]) if show_org else esc(b["kind"]), b["price"] or "-", state(b)] for b in lst]

def page_notice(b):
    name = b.get("bidNtceNm", b["bidNtceNo"])
    close = when(b.get("bidClseDt", ""))
    intro = "<b>%s</b>이(가) %s 공고한 %s 입찰 ‘%s’입니다. " % (esc(b.get("ntceInsttNm") or b["org"]), day(b.get("bidNtceDt", "")), b["kind"], esc(name))
    if b["cancel"]: intro += "이 공고는 <b>취소공고</b>입니다. "
    if b["price"]: intro += "추정가격(또는 예산)은 %s입니다. " % b["price"]
    if close and not b["cancel"]: intro += "입찰 마감은 %s입니다." % close
    rows = [["공고번호", "%s-%s" % (esc(b["bidNtceNo"]), esc(b.get("bidNtceOrd", "")))], ["구분", esc("%s · %s" % (b["kind"], b.get("ntceKindNm", "")))],
            ["공고기관", esc(b.get("ntceInsttNm", "-"))], ["수요기관", org_link(b["org"])],
            ["지역", alink(REGS[b["region"]], b["region"])]]
    if b["type"]:
        k = (b["kind"], b["type"])
        rows.append(["업종·품목", alink(TYPES[k], b["type"]) if k in TYPES else esc(b["type"])])
    if b.get("cnstrtsiteRgnNm"): rows.append(["공사 현장", esc(b["cnstrtsiteRgnNm"])])
    sched = [[n, when(b.get(k, ""))] for n, k in (("공고 게시", "bidNtceDt"), ("참가자격 등록 마감", "bidQlfctRgstDt"), ("입찰 시작", "bidBeginDt"), ("입찰 마감", "bidClseDt"), ("개찰", "opengDt")) if b.get(k)]
    money = [[n, v] for n, v in (("추정가격", won(b.get("presmptPrce"))), ("배정예산", won(b.get("asignBdgtAmt") or b.get("bdgtAmt"))),
                                  ("낙찰하한율", (esc(b["sucsfbidLwltRate"]) + "%") if b.get("sucsfbidLwltRate") else ""),
                                  ("낙찰자 결정", esc(b.get("sucsfbidMthdNm", ""))), ("계약방법", esc(b.get("cntrctCnclsMthdNm", ""))),
                                  ("입찰방식", esc(b.get("bidMethdNm", "")))) if v]
    body = head(esc(name), "%s %s" % (esc(b["org"]), state(b))) + lead(intro) + ad() + h2("📋 공고 정보") + table(["항목", "내용"], rows)
    if sched: body += h2("🗓️ 일정") + table(["구분", "일시"], sched)
    if money: body += h2("💰 금액·계약 조건") + table(["항목", "내용"], money)
    if b.get("bidNtceDtlUrl"):
        body += '<p class="lead"><a class="chip" href="%s" rel="nofollow">나라장터 원문 공고·첨부파일 보기</a></p>' % esc(b["bidNtceDtlUrl"])
    same = [x for x in BY_ORG[b["org"]] if x is not b]
    if same: body += h2("🏢 %s의 다른 공고" % esc(b["org"])) + table(BH, brows(order(same)[:6], show_org=False))
    if b["type"]:
        sim = [x for x in BY_TYPE[(b["kind"], b["type"])] if x["open"] and x["org"] != b["org"]][:6]
        if sim: body += h2("🔁 진행 중인 %s 공고" % esc(b["type"])) + table(BH, brows(sim))
    body += note() + CLOSE_JS
    page(b["path"], "%s — %s 입찰공고" % (name, b["org"]),
         "%s %s 입찰공고 %s. %s%s" % (b["org"], b["kind"], b["bidNtceNo"], ("추정가격 %s. " % b["price"]) if b["price"] else "", ("마감 %s." % close) if close else ""),
         body, crumbs=[("홈", "/"), ("지역별", "/region/"), (b["region"], REGS[b["region"]]), (name[:30], b["path"])], prio="0.4")

def listing(path, crumbs, title, h1, intro, lst, desc, prio="0.6", show_org=True):
    lst = order(lst)
    def render(part, i, tot, nav, p):
        body = head(h1, "진행 중 공고를 마감이 빠른 순으로 먼저 보여 드립니다") + (lead(intro) if i == 1 else "") + ad() + table(BH if show_org else ["공고명", "구분", "추정가격", "상태"], brows(part, show_org)) + nav + note() + CLOSE_JS
        page(p, title + ("" if i == 1 else " (%d쪽)" % i), desc, body, crumbs=crumbs, prio=prio)
    paged(path, lst, 100, render)

def summary(lst):
    n_open = sum(b["open"] for b in lst)
    k = collections.Counter(b["kind"] for b in lst)
    return "최근 4주 공고 %s건(%s), 지금 진행 중인 공고 %s건" % (num(len(lst)), ", ".join("%s %s" % (a, num(c)) for a, c in k.most_common()), num(n_open))

def hubs():
    rows = [[alink(u, r), num(len(BY_REG[r])), num(sum(b["open"] for b in BY_REG[r]))] for r, u in REGS.items()]
    page("/region/", "지역별 나라장터 입찰공고", "시·도별 나라장터 물품·용역·공사 입찰공고.",
         head("지역별 입찰공고", "시·도 기준") + lead("공사 현장 또는 수요기관 이름으로 지역을 구분했습니다.") + ad() + table(["지역", "공고", "진행 중"], rows, (1, 2)) + note(),
         crumbs=[("홈", "/"), ("지역별", "/region/")], prio="0.8", coupang=True)
    for r, u in REGS.items():
        listing(u, [("홈", "/"), ("지역별", "/region/"), (r, u)], "%s 입찰공고 — 물품·용역·공사" % r, "%s 입찰공고" % r,
                "<b>%s</b>의 %s입니다." % (r, summary(BY_REG[r])), BY_REG[r], "%s 나라장터 입찰공고. %s." % (r, summary(BY_REG[r])), prio="0.8")
    orgs = sorted(ORGS, key=lambda o: (-len(BY_ORG[o]), o))
    def ro(part, i, tot, nav, p):
        body = head("기관별 입찰공고 %s곳" % num(len(orgs)), "공고가 많은 순") + (search_box("기관명 검색 (예: 교육청, 병원)") if i == 1 else "") + ad() + \
            table(["수요기관", "공고", "진행 중"], [[alink(ORGS[o], o), num(len(BY_ORG[o])), num(sum(b["open"] for b in BY_ORG[o]))] for o in part], (1, 2)) + nav + note()
        page(p, "기관별 입찰공고 목록%s" % ("" if i == 1 else " (%d쪽)" % i), "수요기관 %s곳의 나라장터 입찰공고." % num(len(orgs)), body,
             crumbs=[("홈", "/"), ("기관별", "/org/")], prio="0.7", coupang=i == 1)
    paged("/org/", orgs, 200, ro)
    for o, u in ORGS.items():
        listing(u, [("홈", "/"), ("기관별", "/org/"), (o, u)], "%s 입찰공고" % o, "%s 입찰공고" % esc(o),
                "<b>%s</b>의 %s입니다." % (esc(o), summary(BY_ORG[o])), BY_ORG[o], "%s 입찰공고. %s." % (o, summary(BY_ORG[o])), prio="0.6", show_org=False)
    types = sorted(TYPES, key=lambda k: (-len(BY_TYPE[k]), k))
    def rt(part, i, tot, nav, p):
        body = head("업종·품목별 입찰공고", "공고가 많은 순") + ad() + \
            table(["업종·품목", "구분", "공고", "진행 중"], [[alink(TYPES[k], k[1]), k[0], num(len(BY_TYPE[k])), num(sum(b["open"] for b in BY_TYPE[k]))] for k in part], (2, 3)) + nav + note()
        page(p, "업종·품목별 입찰공고 목록%s" % ("" if i == 1 else " (%d쪽)" % i), "공사 업종, 물품 품목, 용역 분류별 나라장터 입찰공고.", body,
             crumbs=[("홈", "/"), ("업종·품목별", "/type/")], prio="0.7", coupang=i == 1)
    paged("/type/", types, 200, rt)
    for k, u in TYPES.items():
        listing(u, [("홈", "/"), ("업종·품목별", "/type/"), (k[1], u)], "%s %s 입찰공고" % (k[1], k[0]), "%s 입찰공고" % esc(k[1]),
                "<b>%s</b>(%s) 관련 %s입니다." % (esc(k[1]), k[0], summary(BY_TYPE[k])), BY_TYPE[k], "%s %s 입찰공고. %s." % (k[1], k[0], summary(BY_TYPE[k])), prio="0.7")

def guide():
    items = [("입찰에 참여하려면", "나라장터 이용자 등록과 입찰참가자격 등록을 먼저 해야 합니다. 전자입찰은 공동인증서 등 본인확인 수단과 지문 등 추가 인증이 필요할 수 있습니다."),
             ("추정가격과 낙찰하한율", "추정가격은 부가가치세를 뺀 예상 계약 금액입니다. 낙찰하한율이 있는 입찰은 예정가격 대비 그 비율 아래로 써 내면 낙찰에서 제외됩니다."),
             ("수의계약 견적 공고", "금액이 작은 건은 견적을 받아 수의계약을 하는 공고가 올라옵니다. 지역 제한이 붙는 경우가 많으므로 참가자격을 확인하세요."),
             ("마감 전에 확인할 것", "정정공고와 취소공고가 수시로 올라옵니다. 마감 시각, 참가자격, 지역 제한, 현장설명 참석 의무를 원문 공고에서 확인하세요.")]
    body = head("나라장터 입찰 안내 — 참여 방법과 용어") + lead("입찰공고를 볼 때 알아 두면 좋은 내용입니다.") + ad() + "".join(h2(t) + lead(d) for t, d in items) + note()
    page("/guide/", "나라장터 입찰 참여 방법 — 추정가격·낙찰하한율·수의계약", "나라장터 입찰 참가 준비와 추정가격, 낙찰하한율, 수의계약 견적 공고 안내.", body,
         faq=[("나라장터 입찰은 누구나 할 수 있나요?", "이용자 등록과 입찰참가자격 등록을 마친 사업자 등이 공고의 참가자격을 충족해야 합니다."), ("낙찰하한율이란?", "예정가격 대비 이 비율보다 낮게 투찰하면 낙찰에서 제외되는 기준입니다.")],
         crumbs=[("홈", "/"), ("입찰 안내", "/guide/")], prio="0.7")

def home():
    opens = [b for b in B if b["open"]]
    soon = sorted(opens, key=lambda b: b["bidClseDt"])[:10]
    body = '<div class="hero"><h1>%s 나라장터 입찰공고 — 지금 진행 중 %s건</h1><p>지역·기관·업종별로 물품·용역·공사 공고를 찾아보세요. %s 갱신</p></div>' % (EMOJI, num(len(opens)), D["fetched"]) + \
        search_box("기관명 검색 (예: 서울특별시교육청)") + ad() + \
        '<div class="card-grid"><a class="card" href="/region/"><b>🗺️ 지역별</b><span>시·도 %d곳</span></a><a class="card" href="/org/"><b>🏢 기관별</b><span>%s곳</span></a><a class="card" href="/type/"><b>🔧 업종·품목별</b><span>%s개</span></a><a class="card" href="/guide/"><b>📖 입찰 안내</b><span>참여 방법·용어</span></a></div>' % (len(REGS), num(len(ORGS)), num(len(TYPES))) + \
        h2("⏰ 마감 임박") + table(BH, brows(soon)) + h2("🆕 방금 올라온 공고") + table(BH, brows(B[:10])) + \
        lead("우아입찰은 조달청 나라장터 입찰공고 공공데이터에서 최근 4주 공고 %s건을 정리한 사이트입니다. 4주가 지난 공고는 내려갑니다." % num(len(B))) + note() + CLOSE_JS
    page("/", "우아입찰 — 나라장터 입찰공고 지역·기관·업종별 검색", "나라장터 물품·용역·공사 입찰공고를 지역, 수요기관, 업종별로 찾아보세요. 마감일·추정가격 표시.", body,
         faq=[("입찰공고는 얼마나 자주 갱신되나요?", "하루 한 번 갱신합니다."), ("원문 공고는 어디서 보나요?", "각 공고 페이지의 나라장터 원문 링크에서 첨부파일과 함께 볼 수 있습니다.")], prio="1.0", coupang=True)

def main():
    t0 = time.time()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    home(); hubs(); guide()
    for i, b in enumerate(B):
        page_notice(b)
        if i % 10000 == 0: print(" notice", i, round(time.time() - t0), "s", flush=True)
    index = [[o, "공고 %d" % len(BY_ORG[o]), u] for o, u in ORGS.items()]
    static_files(index, h2("📚 출처") + lead("조달청 ‘나라장터 입찰공고정보서비스’(공공데이터포털 15129394)의 물품·용역·공사 공고 가운데 최근 4주분 %s건입니다. 마지막 수집일 %s." % (num(len(B)), D["fetched"])) +
                 h2("🧭 정리 방법") + lead("같은 공고번호는 가장 마지막 차수만 보여 드립니다. 지역은 공사 현장 또는 기관 이름 앞의 시·도명으로 구분합니다. 공고 담당자의 이름과 연락처는 싣지 않습니다.") +
                 h2("⚠️ 한계") + lead(DISCLAIMER))
    write_sitemaps()
    print("notices", len(B), "open", sum(b["open"] for b in B), "pages", len(WRITTEN), "elapsed", round(time.time() - t0), "s")
    verify()

if __name__ == "__main__":
    main()
