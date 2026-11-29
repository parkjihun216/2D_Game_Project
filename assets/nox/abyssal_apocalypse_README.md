# 심연의 묵시록 / Abyssal Apocalypse

승인된 녹스 악마화 전용 L 궁극기의 이미지. 내장 image_gen 도구로 제작했으며
원본 투명 PNG를 픽셀 편집 없이 사용한다. 기존 demon.png의 악마형 외형을 참조했다.

- `abyssal_apocalypse.png`: 4열×2행, 봉인 해제 → 구속 → 광선 시전 → 책 닫기 → 회복의 8개 동작.
- `abyssal_apocalypse_fx.png`: 2열×2행, 좌상 심연의 눈/여섯 손, 우상 마법진, 좌하 공간 붕괴, 우하 금서.
- 원본 생성 ID: exec-9c86761e-058d-437b-bfbf-505a87af8f5e, exec-5e829ae1-db76-42b2-bcd7-5dd326e26edc.

## 조작과 동작

- 인간 상태 L: 기존 악마 변신. 변신 완료 후 L을 떼었다가 다시 누르면 궁극기.
- 재사용 대기 12초, 동작 3초 + 적중 시 히트스톱. 변신 시간이 만료돼도 시전 중 동작은 마무리한다.
- 최대 6명 구속(12 피해), 광선 6회(각 12 피해), 마지막 광역 공간 붕괴(90 피해).
- 보스는 강제로 공중에 띄우지 않으며 변신 중 무적을 존중한다.
- 시전 중 일반 공격에 무적이지만 용암 피해는 유지한다.
- 사망이나 스테이지 종료 시 구속된 적의 높이와 AI를 복구한다.
- 코드: `abyssal_apocalypse.py`, `nox.py`. 기존 U/I/O/K 마법은 유지한다.

## Sprite generation prompt

Production game sprite animation atlas. Exactly EIGHT separate full-body sprites in a strict FOUR columns by TWO rows equal square cells, wide landscape sheet. Reference image is character identity only: preserve the fully demonic Nox, slender obsidian bone/chitin plates, elongated crown horns swept backward, faceless inhuman mask, vivid turquoise glowing sternum, clawed hands and feet, ragged organic cloak strips, floating pale gold pages. No human form, no swords, no bat wings. Same detailed 2D dark-fantasy game illustration style as reference. All eight poses face RIGHT in three-quarter side view and same anatomical scale, full character including tendrils entirely within own cell with 14 percent empty margin all around; ample transparent gaps, absolutely NO crossing cell boundaries. True transparent PNG alpha background, no environment, no grid, no text. Character's feet at y85 percent and body centered at x50 percent in every cell, animate levitation via code not varying sheet position. A physical black gold-trimmed grimoire is present near the hands in each frame. Row 1 left to right: 1 crouched invocation, holding closed grimoire before chest with both claws, cloak curled; 2 opens book wide, raises chin and bends backwards, claws spreading; 3 elevated full-body commanding pose, arms fully outstretched, open book levitates in front of chest, ragged cloak fanned; 4 leans forward with right claw fiercely extended at distant enemies, left claw sustaining open book, strong binding gesture. Row 2 left to right: 5 both arms spread very wide, palms up, grand demonic casting pose, open grimoire in front, crown horns silhouetted; 6 torso twists and both hands reach toward open grimoire, starting to compress it, flowing cloak; 7 decisive forceful fist closed and grimoire SNAPPED SHUT, low powerful stance, closed book clearly visible and tilted; 8 recovery upright ominous stance, closed book held low, cloak settling. Distinct poses with coherent anatomy, claws and book must stay legible. Fine metallic bone highlights and cyan glow, minimal tiny magic motes only, no big visual effects that obscure poses. Detailed polished game-ready 2D atlas, not a storyboard.

## Effect generation prompt

Create one production-ready 2D dark fantasy magic VFX atlas with exactly FOUR separate effects in a strict 2x2 equal square grid. Genuine transparent PNG background, no checkerboard, no labels, no text captions, no borders, no characters, no scenery. All four effects completely contained in their own quadrants, transparent 10 percent gutters, never touching adjacent cells. Palette: turquoise, pale mint, antique gold, obsidian black, sharp ivory light cores. High quality intricately painted game effects with precise metallic rune ornaments and soft transparent energy halos. TOP LEFT: enormous circular upright abyss portal, black swirling void interior with a luminous mint vertical-pupil eldritch eye at center, ornate concentric antique-gold rune rings; exactly SIX spectral claw hands emerging evenly around the circumference, each hand holding a small empty turquoise circular casting seal pointing inward/forward. Eye and black vortex must remain dark and opaque with bright gold and mint rim. The six spectral hands must be distinct and fully visible. TOP RIGHT: symmetrical isolated circular golden occult sigil, two thin concentric rings, twelve geometric glyph clusters, a central six-point geometry pattern, almost entirely transparent between fine glowing gold and mint lines, useful as a rotating floor magic circle. BOTTOM LEFT: spherical spell implosion core: opaque black circular hole with narrow mint-white blazing rim, shattered glasslike jagged space fragments pointing outwards, fine teal plasma wisps, bright ring around BLACK center, circular overall silhouette, do not fill with white. BOTTOM RIGHT: one ornate black leather gold-trimmed open grimoire floating frontal three-quarter view, ivory pages, glowing mint script, small spiral of ten detached pale-gold pages around it, no character or hands. All four effects equal visual importance. Professional high detail VFX sprites ready to crop into quadrants. Strong dark centers, beautiful sharp magical rimlight, transparent exterior, no landscape.
