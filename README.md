# 우아입찰 (wooabid.wooahouse.com)
조달청 나라장터 입찰공고정보서비스(15129394, BidPublicInfoService02) 기반 정적 사이트.
- `data/` 는 커밋하지 않는다. 배포 때마다 `scripts/fetch.py` 로 최근 4주분(약 4만 건)을 새로 받는다(호출 100회 안팎)
- 생성: `python scripts/build_site.py` → `_site/` (약 4.7만 페이지, 540MB)
- 매일 06:10 KST 재배포. 저장소 시크릿 `DATA_GO_KR_API_KEY` 필요
- 담당자 이름·전화번호는 저장·표시하지 않는다. 4주가 지난 공고 페이지는 사라진다
