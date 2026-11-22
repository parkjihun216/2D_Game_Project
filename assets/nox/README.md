# 녹스 리소스

사용자가 승인한 두 번째 디자인(악마의 얼굴·뿔·흑요석 외피)을 기준으로 제작합니다.
이미지 생성에는 내장 imagegen 도구를 사용했습니다.

- `concept.png`: 승인된 인간형·악마형 디자인 원본.
- `human.png`: 투명 배경, 4열×4행. 위에서부터 대기 / 달리기 / 시전 / 점프.
- 각 행의 네 프레임을 왼쪽부터 재생하며 모든 포즈는 오른쪽을 향합니다.
- 렌더링 크기 256픽셀. 실제 출력은 1254×1254이며 반올림한 셀 경계를 사용합니다.
- 발 기준점은 프레임별 실제 알파 영역에 맞춰 `Nox.FOOT_ANCHORS`에서 보정합니다.

## 인간형 생성 프롬프트

```text
Use case: stylized-concept. Create a production-ready 2D game SPRITE ATLAS from the supplied approved NOX concept. Reference image is character identity reference only, not an edit target. Use ONLY the HUMAN form from the LEFT of reference, not the demon. Square canvas, exactly 4 columns by 4 rows of equal square cells, sixteen full-body animation frames total, true transparent RGBA background. No text, no grid lines, no floor, no shadows on floor, no panel borders, no labels or background. Each frame isolated and centered in its own cell, generous empty transparent padding so no neighboring frames touch. Character faces RIGHT in a consistent side/three-quarter side view in every frame, camera locked orthographic for a side-scrolling game. Same scale throughout, human height about 78 percent of each cell, toes on common baseline 92 percent down each cell, head around 14 percent down. Boots fully visible. Same lean adult male with swept-back black hair and silver forelock, tailored long black leather gothic coat with petrol-teal lining, engraved silver trim, waistcoat, dark trousers, boots, chained floating open grimoire near his waist, small teal sigil details. Preserve approved costume and face identity. Not a swordsman, no weapons besides grimoire. Professional detailed semi-realistic painterly game sprite rendering, strong readable silhouettes at 230 pixels tall, visible black leather against transparent background, restrained teal glow. Arrange rows top to bottom: ROW 1 four quiet idle loop frames, subtle breathing and coat/book bob, identical ground alignment. ROW 2 four clearly different grounded RUN cycle frames moving RIGHT, alternating long leg strides, contact-passing-contact-passing, forward torso lean, coat tails streaming backward LEFT, arms managing floating book. ROW 3 four spellcast frames: gathers palm near chest, opens book and draws hand back, thrusts right hand toward RIGHT to release a spell, follows through and lowers arm. Do NOT bake large spell projectiles or giant rings into the frames. ROW 4 four jump action frames: crouched launch, rising with bent knees, falling with coat lifted, crouched landing. Jump stages still keep a consistent cell ground anchor; game moves the sprite in world space. Do not draw multiple characters in one cell. Exactly sixteen frames in a rigid regular 4x4 square grid, equal spacing and equal scale. Transparent outside the character and grimoire, no checkerboard painted in.
```
