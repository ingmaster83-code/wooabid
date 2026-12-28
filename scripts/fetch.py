# -*- coding: utf-8 -*-
"""나라장터 입찰공고(물품·용역·공사) 최근 N주(기본 4주) 수집 → data/bids.json.gz (커밋하지 않음, 배포 때마다 새로 받음)
사용: DATA_GO_KR_API_KEY=... python scripts/fetch.py [--weeks 4]
조회기간은 한 번에 일주일씩, 호출 한도(일 1,000회)에 비해 호출 수는 100회 안팎이다.
담당자 이름·전화번호는 저장하지 않는다."""
import sys, json, gzip, math, pathlib, datetime as dt
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from api import call

ROOT = pathlib.Path(__file__).resolve().parent.parent
S = "1230000/ad/BidPublicInfoService02/getBidPblancListInfo%s02"
KINDS = [("Thng", "물품"), ("Servc", "용역"), ("Cnstwk", "공사")]
KEEP = ["bidNtceNo", "bidNtceOrd", "ntceKindNm", "bidNtceDt", "bidNtceNm", "ntceInsttNm", "dminsttNm",
        "bidMethdNm", "cntrctCnclsMthdNm", "bidQlfctRgstDt", "bidBeginDt", "bidClseDt", "opengDt",
        "presmptPrce", "asignBdgtAmt", "bdgtAmt", "sucsfbidLwltRate", "sucsfbidMthdNm", "bidNtceDtlUrl",
        "cnstrtsiteRgnNm", "mainCnsttyNm", "dtilPrdctClsfcNoNm", "srvceDivNm", "pubPrcrmntClsfcNm",
        "rgnLmtBidLocplcJdgmBssNm", "indstrytyLmtYn", "rbidPermsnYn", "reNtceYn"]
ROWS = 999

def page(op, begin, end, n):
    j = json.loads(call(S % op, pageNo=n, numOfRows=ROWS, inqryDiv=1, inqryBgnDt=begin, inqryEndDt=end, type="json"))
    if "response" not in j:
        raise RuntimeError("응답 오류 " + json.dumps(j, ensure_ascii=False)[:200])
    b = j["response"]["body"]
    return int(b["totalCount"]), b.get("items") or []

def main():
    weeks = int(sys.argv[sys.argv.index("--weeks") + 1]) if "--weeks" in sys.argv else 4
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    bids = {}
    for w in range(weeks - 1, -1, -1):
        e = today - dt.timedelta(days=7 * w)
        b = e - dt.timedelta(days=6)
        begin, end = b.strftime("%Y%m%d0000"), e.strftime("%Y%m%d2359")
        for op, kind in KINDS:
            total, items = page(op, begin, end, 1)
            for n in range(2, math.ceil(total / ROWS) + 1):
                items += page(op, begin, end, n)[1]
            if len(items) < total * 0.98:
                raise SystemExit("수집 부족 %s %s: %d / %d" % (kind, begin, len(items), total))
            for x in items:
                rec = {k: str(x[k]).strip() for k in KEEP if x.get(k) not in (None, "")}
                rec["kind"] = kind
                key = rec.get("bidNtceNo")
                if key and (key not in bids or rec.get("bidNtceOrd", "") >= bids[key].get("bidNtceOrd", "")):
                    bids[key] = rec
            print(begin[:8], end[:8], kind, total, flush=True)
    (ROOT / "data").mkdir(exist_ok=True)
    payload = {"fetched": today.strftime("%Y-%m-%d"), "weeks": weeks, "bids": list(bids.values())}
    f = ROOT / "data" / "bids.json.gz"
    f.write_bytes(gzip.compress(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6, mtime=0))
    print("saved", len(bids), "gz bytes", f.stat().st_size)

if __name__ == "__main__":
    main()
