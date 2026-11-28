# 진홍의 심판 / Crimson Judgment

단테 전용. 인간 상태의 L은 기존 악마 변신이며, 변신 완료 후 L을 새로 누르면
진홍의 심판을 사용한다. 변신 도중이나 재사용 대기 중에는 재발동하지 않는다.
기존 U/I/O/K 공격은 유지한다.

- 재사용 대기: 9초. 연출: 2.48초 + 적중 시 짧은 히트스톱.
- 돌진 14 피해 → 공중 4회 각 14 피해 → 지옥 낙하 72 피해.
- 일반 적은 공중에 띄우고 AI를 잠시 멈춘다. 보스는 위치를 강제 변경하지 않는다.
- 시전 중 일반 공격에 무적. 용암 등 환경 피해는 그대로 받는다.
- 변신 잔여 시간이 끝나도 시전 중인 동작은 마무리한다.
- 사망, 스테이지 종료, 기술 해제 시 적의 높이와 AI를 복구한다.

## Assets

- `crimson_judgment.png`: 4×4, 16개 악마 동작. 행 순서: 준비, 돌진/상승, 공중 참격, 낙하/착지.
- `crimson_judgment_fx.png`: 2×2. 좌상: 초승달 참격, 우상: 지면 링, 좌하: 검 기둥, 우하: 폭발.
- 픽셀 편집 없이 생성된 PNG 원본을 사용하며 알파 투명도를 유지한다.
- 캐릭터 시트는 일반 알파 합성, 이펙트는 additive 합성 후 원래 모드를 복구한다.
- 내장 `image_gen` 도구로 생성. CLI/API 경로를 사용하지 않았다.
- 캐릭터 참조: `devil_trigger_transform_v2.png`의 마지막 완전 악마형.
- 승인 시안: `exec-13d17786-84fa-4dbd-8c97-34d76c5b37a3.png`.

## Final sprite edit prompt (verbatim)

Repair this exact sixteen-pose animation atlas for safe game-engine cropping. Preserve the SAME 4 by 4 layout, SAME detailed crimson winged demon identity, SAME 16 distinct poses and SAME order. Crucial correction: ALL SIXTEEN sprites must be substantially SMALLER inside their own equal square cell: the entire silhouette including sword, wings, tail and glow must fit inside the CENTRAL 65 PERCENT WIDTH AND CENTRAL 75 PERCENT HEIGHT of EACH cell. Keep at least 15 percent cell width empty transparent margin on BOTH left and right, and 12 percent above and below. No pixel crosses a cell boundary. Especially the swords in row two column two and row three column four MUST fit completely inside their own cell and not enter neighboring cells. Uniform anatomical scale across poses; pose body center at x50percent, lowest foot at y85percent within each cell. True transparent PNG alpha, no background, no grid, no border, no labels. Do not add effects or scenery. Retain fine black-red armor detail, red glowing cracks, greatsword, wing shapes and strong action poses. Keep full sword tips visible. All 16 cells clearly isolated by ample transparent spacing. High resolution square sprite atlas.

## VFX generation prompt (verbatim)

Production 2D action game VFX atlas PNG with genuine transparent alpha background. Exactly FOUR independent effect sprites in a strict 2 columns x 2 rows equal square grid. No characters, no scenery, no text, no labels, no checkerboard. Each effect completely isolated in its quadrant with at least 12 percent empty margin on every side, no crossing cell boundaries. High quality hand-painted AAA gothic demon sword effects: deep crimson and bright scarlet layered with orange sparks, razor-sharp hot ivory luminous cores, feathered luminous edges, excellent clean silhouettes. TOP LEFT: one large sweeping crescent sword slash, a broad elegantly tapered curved red energy blade tracing a 210 degree arc, visible variations in width, several thin parallel wisps, crescent open to the right, white cutting edge and crimson motion trails. TOP RIGHT: a low horizontal elliptical ground shockwave ring, rippling red-orange hellfire burst going sideways, oval center hollow transparent, pointed embers racing outwards, flattened width to height ratio about 2.5:1. BOTTOM LEFT: a single tall magical greatsword made of white-hot light and orange-red flame thrust upward from a small fiery base, distinct crossguard and long tapered blade pointing straight up, slender vertical pillar, sword ratio height to width about 3:1. BOTTOM RIGHT: a massive radial landing-impact starburst, volcanic red energy and orange sparks ejected from central white-hot point, jagged tapered rays, scattered tiny embers, transparent spaces between rays, core not a flat white disk, roughly circular silhouette. Render fine energy filaments and natural soft glow using actual transparency. Strong red fantasy palette, avoid purple and blue. Each effect must be cleanly cuttable with equal quadrant coordinates. Square atlas, highly detailed.
