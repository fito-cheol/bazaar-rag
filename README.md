# The Bazaar RAG — 참조 공간

> VM 안에 만든 The Bazaar 가이드용 RAG-like 참조 공간.
> 벡터 임베딩이 아니라 SQLite FTS5(BM25) 기반 키워드 검색 + 청크 인용 방식이다.
> 패치가 자주 바뀌는 게임이라, 출처와 패치 버전을 항상 같이 본다.

## 구조

```
~/workspace/bazaar-rag/
  README.md            # 이 파일 — 사용법
  SOURCES.md           # 출처 목록, 패치 기준, 신뢰도
  sources/             # 원문/정리본 (.md) — 사람이 읽는 원본
    01-overview.md
    02-heroes.md
    03-season20-meta-builds.md
    04-first-10-wins.md
    05-keywords-mechanics.md
    06-patch-20.0-20.2-20.3.md
    07-item-db-pointers.md
    08-cruise-ship-stelle-s20.md
  data/
    builds.json        # BazaarHub 컴프 데이터: 평균 승수·10승률·런 수·출신 영웅·카드 이미지
  index/
    bazaar.db          # FTS5 인덱스 (build_index.py로 생성, git 제외)
  scripts/
    build_index.py     # sources/*.md -> index/bazaar.db
    search.py          # 검색 CLI
    score_builds.py    # 보드 JSON -> 빌드 순위 v1 (인기도 + 보유 − 타영웅 페널티)
    score_builds_v2.py # 빌드 순위 v2 (수축 평균승 + 타이밍 + 보유 가중 + 인접 − 부족 − 타영웅 티어별 − 긴급도)
    score_builds_v3.py # 빌드 순위 v3 — 현재 기본 (v2 + 보드 자리 + 골드 경제 + 상인 + 인챈트)
    identify_items.py  # 사진만으로 아이템 분별 — NCC 이미지 매칭 (LLM 없이, 아래 참조)
  PHOTO-WORKFLOW.md    # 사진 분석 워크플로: LLM은 파싱만, 판단은 스크립트
  runs/                # 사진 분석 예시 (보드 JSON + 분석 노트)
```

## 사용법

인덱스 다시 만들기 (sources를 추가/수정한 뒤):
```bash
python3 ~/workspace/bazaar-rag/scripts/build_index.py
```

검색:
```bash
python3 ~/workspace/bazaar-rag/scripts/search.py "Vanessa Anchor"
python3 ~/workspace/bazaar-rag/scripts/search.py "Pygmalien Pyg's Gym" --top 5
python3 ~/workspace/bazaar-rag/scripts/search.py "10 wins Day 1" --top 5
```

출력은 청크 + 출처 파일 + 섹션 제목을 같이 준다.
답변할 때는 이 출력을 근거로 하고, 패치 버전(현재 기준: Season 20, Patch 20.3, 2026-12-01)을 명시한다.

## 사진만으로 아이템 분별 — `scripts/identify_items.py` (2026-12-10 추가)

LLM이 아트를 매번 새로 읽는 방식은 버리고, 이미지 매칭으로 바꿨다.
보드 카드의 아트와 `cards/` 참조 아트를 NCC(정규화 상호상관, 48x48 그레이스케일,
참조는 1.0/0.85/0.70/0.55 센터크롭 뷰)로 비교한다. numpy + Pillow만 쓴다.

```bash
python3 scripts/identify_items.py --board-row <보드줄-크롭.jpg>  # 슬롯 자동 검출 + 분별
python3 scripts/identify_items.py --self-test                     # 캘리브레이션
python3 scripts/identify_items.py --enroll "이름" --image <탭-클로즈업.jpg> --origin Karnok --size Medium --tier Silver --buy 8
```

판정: MATCH ≥ 0.50, WEAK 0.40–0.50(탭으로 확인 필요), UNKNOWN < 0.40.
실측: 스텔레 Day 5 보드에서 Boosted Saucer 0.727로 MATCH, 라이브러리에 없는
7장은 전부 UNKNOWN(최고 0.455 WEAK 1장), 카르녹 Day 1 보드 3장 전부 UNKNOWN.
참조 아트가 없는 아이템은 아무리 선명해도 UNKNOWN이다 — 그건 사진 문제가
아니라 커버리지 문제라, 탭 클로즈업 한 장으로 `--enroll`하면 다음부터 분별된다.
상점 진열대(3D 물건)는 카드 아트와 매칭이 안 되니, 물건을 탭한 뒤 뜬 카드를 찍어서 식별/등록한다.

1. **출처 우선**: 기억으로 답하지 않고, sources/ 안에 있는 내용으로 답한다. 없으면 "참조 공간에 없음"이라고 말한다.
2. **패치 버전 명시**: Season 20 / Patch 20.3 기준. 21.0은 2주 연기됨 (2026-12-01 패치노트).
3. **아이템 수치는 BazaarDB를 1차로**: bazaardb.gg가 1,387개 아이템, 티어별 수치, 인챈트까지 갖고 있다. 이 공간은 빌드/전략 요약용이다.
4. **업데이트**: 새 패치가 나오면 `sources/06-patch-*.md`를 추가하고 `build_index.py`를 다시 돌린다.
   - 패치노트 출처: thebazaarzone.com, bazaardex.com/patch-notes
   - 메타 빌드 출처: mobalytics.gg/the-bazaar/guides/meta-builds
