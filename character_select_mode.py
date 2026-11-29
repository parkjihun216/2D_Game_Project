from dataclasses import dataclass
from enum import Enum, auto
from importlib.resources import files

from pico2d import (
    SDL_KEYDOWN, SDL_QUIT, SDL_HasEvent, SDL_PumpEvents,
    SDLK_ESCAPE, SDLK_KP_ENTER, SDLK_LEFT, SDLK_RETURN, SDLK_RIGHT, SDLK_a, SDLK_d,
    TTF_CloseFont, clear_canvas, delay, draw_line, draw_rectangle, get_events,
    get_time, load_font, load_image, update_canvas,
)

from character import Character
from vesper import Vesper
from nox import Nox
from play_records import CHARACTER_NAMES, best_record, load_records, score_text


class Navigation(Enum):
    BACK = auto()
    QUIT = auto()


@dataclass(frozen=True)
class Slot:
    name: str
    player_type: type | None = None
    idle_sheet: str | None = None
    portrait: str | None = None
    portrait_clip: tuple | None = None
    description: str = ''


ROSTER = (
    Slot('단테', Character, 'character1.png', 'assets/dante/portrait.png'),
    Slot('베스퍼', Vesper, Vesper.HUMAN_SHEET, 'assets/vesper/portrait.png'),
    Slot('녹스', Nox, Nox.HUMAN_SHEET, 'assets/nox/concept.png', portrait_clip=(0, 0, 550, 1024),
         description='금서의 계약자'),
)


def draw_lock(x, y, size, color):
    shackle = ((-.42, .16), (-.42, .63), (-.23, .83), (.23, .83), (.42, .63), (.42, .16))
    for (ax, ay), (bx, by) in zip(shackle, shackle[1:]):
        draw_line(x + ax * size, y + ay * size, x + bx * size, y + by * size, *color)
    draw_rectangle(x - .64 * size, y - .6 * size, x + .64 * size, y + .16 * size, *color)
    draw_line(x, y - .14 * size, x, y - .34 * size, *color)


def draw(selected, backdrop, previews, portraits, heading, label, small, records=None):
    records = records or {}
    clear_canvas()
    draw_rectangle(0, 0, 1919, 1079, 13, 12, 17, filled=True)
    backdrop.draw(960, 540, 1920, 1080)
    accent = (225, 71, 71)
    ivory = (245, 235, 221)
    draw_rectangle(108, 950, 116, 1004, *accent, filled=True)
    heading.draw(144, 978, '캐릭터 선택', ivory)

    slot = ROSTER[selected]
    if slot.portrait:
        portrait = portraits[slot.portrait]
        if slot.portrait_clip:
            left, bottom, width, height = slot.portrait_clip
            scale = min(590 / width, 590 / height)
            portrait.clip_draw(left, bottom, width, height, 1476, 615, width * scale, height * scale)
        else:
            scale = min(590 / portrait.w, 590 / portrait.h)
            portrait.draw(1476, 615, portrait.w * scale, portrait.h * scale)
    if slot.description:
        small.draw(144, 891, slot.description, ivory)
    if slot.idle_sheet:
        sprite = previews[slot.idle_sheet]
        frame = int(get_time() / Character.ANIMATIONS['IDLE']['interval']) % 4
        left = round(frame * sprite.w / 4)
        right = round((frame + 1) * sprite.w / 4)
        top = round(sprite.h / 4)
        sprite.clip_draw(left, sprite.h - top, right - left, top, 686, 682, 770, 770)
        if slot.player_type is Vesper:
            small.draw(144, 891, 'U  활 사격     L  악마 변신 / 화살비', ivory)
        elif slot.player_type is Nox:
            small.draw(144, 845, 'U  마법     L  악마 변신 / 심연의 묵시록', ivory)
    elif slot.portrait_clip:
        portrait.clip_draw(550, 0, 475, 1024, 686, 610, 320, 690)
    else:
        draw_lock(686, 595, 92, (200, 183, 168))

    for index, entry in enumerate(ROSTER):
        left = 108 + index * 576
        right = left + 550
        focused = index == selected
        color = ivory if focused else (173, 160, 157)
        panel = (49, 28, 31) if focused else (29, 25, 30)
        draw_rectangle(left, 140, right, 281, *panel, filled=True)
        draw_rectangle(left, 140, right, 281, *(accent if focused else (83, 71, 75)))
        if focused:
            draw_rectangle(left, 274, right, 281, *accent, filled=True)
        label.draw(left + 30, 232, entry.name, color)
        record = records.get(entry.player_type.__name__) if entry.player_type else None
        status = (f'최고 평균  {score_text(record.average)}  ·  {record.rank}' if record else
                  '완주 기록 없음' if entry.player_type else '추가 예정')
        small.draw(left + 32, 176, status, color)
        if entry.player_type is None:
            draw_lock(right - 48, 212, 23, color)

    # 캐릭터를 바꿔 선택해도 전체 최고 기록은 고정으로 보여 줍니다.
    record = best_record(records)
    draw_rectangle(905, 920, 1810, 1025, 25, 21, 29, filled=True)
    draw_rectangle(905, 920, 1810, 1025, 137, 110, 72)
    small.draw(930, 992, '최고 플레이 점수', (230, 197, 139))
    label.draw(1210, 983, score_text(record.average) if record else '—', ivory)
    small.draw(1670, 985, record.rank if record else '', (255, 215, 149))
    detail = (f'{CHARACTER_NAMES[record.character]}  ·  3스테이지 평균 점수' if record else
              '보스전까지 3스테이지를 완료하면 기록이 남습니다')
    small.draw(930, 945, detail, (174, 164, 158))

    draw_rectangle(0, 0, 1919, 110, 22, 19, 23, filled=True)
    small.draw(108, 56, '좌우 방향키 / A·D   이동', ivory)
    if slot.player_type:
        small.draw(730, 56, 'Enter   선택', ivory)
    small.draw(1528, 56, 'Esc   뒤로', ivory)
    update_canvas()


def run():
    records = load_records()
    backdrop = load_image('assets/title_cathedral.png')
    backdrop.opacify(.53)
    previews = {slot.idle_sheet: load_image(slot.idle_sheet) for slot in ROSTER if slot.idle_sheet}
    portraits = {slot.portrait: load_image(slot.portrait) for slot in ROSTER if slot.portrait}
    font_path = str(files('pico2d').joinpath('data', 'ConsolaMalgun.ttf'))
    heading, label, small = (load_font(font_path, size) for size in (64, 44, 26))
    selected = 0
    try:
        while True:
            draw(selected, backdrop, previews, portraits, heading, label, small, records)
            SDL_PumpEvents()
            if SDL_HasEvent(SDL_QUIT):
                return Navigation.QUIT
            for event in get_events():
                if event.type == SDL_QUIT:
                    return Navigation.QUIT
                if event.type != SDL_KEYDOWN:
                    continue
                if event.key == SDLK_ESCAPE:
                    return Navigation.BACK
                if event.key in (SDLK_LEFT, SDLK_a):
                    selected = (selected - 1) % len(ROSTER)
                elif event.key in (SDLK_RIGHT, SDLK_d):
                    selected = (selected + 1) % len(ROSTER)
                elif event.key in (SDLK_RETURN, SDLK_KP_ENTER) and ROSTER[selected].player_type:
                    return ROSTER[selected].player_type
            delay(.03)
    finally:
        for font in (heading, label, small):
            TTF_CloseFont(font.font)
