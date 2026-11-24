import json
from pathlib import Path


class MovementAtlas:
    """Four actual poses per creature, with trimmed frame rectangles."""

    def __init__(self, image, stage):
        self.image = image
        name = 'lava' if stage == 1 else 'jungle'
        path = Path(__file__).parent / 'assets' / 'enemies' / f'{name}_movement.json'
        self.creatures = json.loads(path.read_text(encoding='utf-8'))

    def draw(self, enemy, frame, recoil=0):
        data = self.creatures[type(enemy).__name__]
        left, bottom, width, height = data['frames'][frame]
        # 모든 프레임에 같은 배율을 적용해 자세에 따른 폭의 차이를 유지합니다.
        wide = enemy.MOVE_STYLE in ('run', 'hop') or type(enemy).__name__ == 'JadeHornet'
        if wide:
            scale = enemy.SIZE[0] * enemy.DRAW_SCALE * .95 / data['max_width']
        else:
            scale = enemy.SIZE[1] * enemy.DRAW_SCALE * .94 / data['max_height']
        if enemy.FOOT_OFFSET:
            center_y = enemy.y - enemy.FOOT_OFFSET + height * scale / 2
        elif enemy.MOVE_STYLE == 'hover':
            center_y = enemy.y + (data['max_height'] - height) * scale / 2
        else:
            center_y = enemy.y + (height - data['max_height']) * scale / 2
        self.image.clip_composite_draw(left, bottom, width, height, 0,
                                       'h' if enemy.facing < 0 else '',
                                       enemy.x + recoil, center_y, width * scale, height * scale)
