from ctypes import byref
from math import sin

import pico2d.pico2d as canvas
from pico2d import (
    get_events, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP, SDLK_ESCAPE, SDLK_p, SDLK_SPACE, SDLK_w,
    SDL_PumpEvents, SDL_HasEvent,
    clear_canvas, update_canvas, load_image,
)
from background import Background, JungleBackground
from boss_stage import DemonVergil, SealedSanctum, VergilIntro
from character import Character
from vesper import Vesper
from nox import Nox
from lava_torrent import LavaTorrent
from ember_wisp import EmberWisp
from monsters import BellExecutioner, ChainHound, ChoirShade, Gargoyle
from jungle_monsters import BriarJaguar, JadeHornet, OrchidMantis, RootGuardian, SporeToad
from hud import PlayerHUD
from stage_spawner import StageSpawner
from monster_movement import MovementAtlas
from stage_result import StageResult
from stage_portal import StagePortal, StageTransition
import game_world


character = None
hud = None
running = False
intro = None
p_held = False
spawner = None
stage_result = None
result_elapsed = 0.0
portal = None
completed_result = None
transition = None


def init(player_type=None):
    global character, hud, running, intro, p_held, transition
    transition = None
    if intro is not None:
        intro.close()
    intro, p_held = None, False
    if hud is not None:
        hud.close()
    if player_type is None:
        player_type = Character
    character = player_type(ground_y=Background.GROUND_Y, enemies=[])
    _load_stage(1)
    hud = PlayerHUD()
    running = True


def _load_stage(stage):
    global spawner, stage_result, result_elapsed, portal, completed_result, p_held
    p_held = False
    portal = completed_result = None
    stage_result, result_elapsed = None, 0.0
    spawner = None
    character.combo.finish()
    enemies = []
    ground = Background.GROUND_Y
    lava_spawns = (
        (EmberWisp, 'assets/ember_wisp.png', 730, 360),
        (ChainHound, 'assets/enemies/chain_hound.png', 200, ground + 52),
        (Gargoyle, 'assets/enemies/gargoyle.png', 1180, 540),
        (BellExecutioner, 'assets/enemies/bell_executioner.png', 1620, ground + 78),
        (ChoirShade, 'assets/enemies/choir_shade.png', 410, 625),
    )
    if stage == 1:
        background = Background()
        spawns = lava_spawns
    elif stage == 2:
        background = JungleBackground(character)
        shelf = background.platforms[2]
        spawns = (
            (BriarJaguar, 'assets/enemies/briar_jaguar.png', 240, ground + BriarJaguar.FOOT_OFFSET),
            (OrchidMantis, 'assets/enemies/orchid_mantis.png', 1380, ground + OrchidMantis.FOOT_OFFSET),
            (SporeToad, 'assets/enemies/spore_toad.png', shelf.x, shelf.top + SporeToad.FOOT_OFFSET),
            (JadeHornet, 'assets/enemies/jade_hornet.png', 670, 665),
            (RootGuardian, 'assets/enemies/root_guardian.png', 1740, ground + RootGuardian.FOOT_OFFSET),
        )
    else:
        background = SealedSanctum()
        spawns = ((DemonVergil, 'assets/enemies/human_vergil_actions.png', 1440, ground + DemonVergil.FOOT_OFFSET),)
    images = {path: load_image(path) for _, path, _, _ in spawns}
    slam_image = load_image('assets/enemies/bell_executioner_slam.png') if stage == 1 else None
    movement = None
    if stage in (1, 2):
        name = 'lava' if stage == 1 else 'jungle'
        movement = MovementAtlas(load_image(f'assets/enemies/{name}_movement.png'), stage)

    def create_enemy(point):
        kind, path, x, y = point
        enemy = kind(images[path], x, y, character)
        enemy.movement = movement
        if stage == 3:
            enemy.facing = -1
        if isinstance(enemy, BellExecutioner):
            enemy.slam_image = slam_image
        return enemy

    enemies.extend(create_enemy(point) for point in spawns)
    game_world.clear()
    game_world.add_object(background, 0)
    character.platforms = background.platforms
    character.enemies = enemies
    for enemy in enemies:
        game_world.add_object(enemy, 1)
    game_world.add_object(character, 1)
    if stage == 1:
        game_world.add_object(LavaTorrent(character), 1)
    if stage in (1, 2):
        spawner = StageSpawner(character, spawns, create_enemy, PlayerHUD.ROUND_SECONDS)


def _advance_stage():
    global intro
    stage = hud.stage + 1
    if stage == 3 or stage_result is not None:
        character.x, character.y = 480, character.ground_y
        character.velocity_y = 0
        character.ignore_platforms_until_ground = False
        character.pressed_keys.clear()
        character.read_direction()
        character.face_dir = 1
        character.machine.set_state('IDLE')
        character.reset_animation()
    _load_stage(stage)
    character.clear_stage_attacks()
    if stage == 3:
        intro = VergilIntro()
    else:
        hud.start_stage(stage)


def handle_events():
    global running, p_held, stage_result, result_elapsed, transition
    # 설치된 pico2d 1.5.0의 get_events는 SDL_QUIT를 반환하지 않으므로 먼저 확인합니다.
    SDL_PumpEvents()
    if SDL_HasEvent(SDL_QUIT):
        running = False
        return
    for event in get_events():
        if event.type == SDL_QUIT:
            running = False
            break
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            running = False
            break
        elif transition is not None:
            continue
        elif stage_result is not None:
            if (event.type == SDL_KEYDOWN and event.key == SDLK_SPACE
                    and not getattr(event, 'repeat', False) and result_elapsed >= .5):
                target = stage_result.stage + 1 if stage_result.stage < hud.TOTAL_STAGES else None
                transition = StageTransition(target)
                break
        elif portal is not None:
            if event.type == SDL_KEYDOWN and event.key == SDLK_w:
                if not getattr(event, 'repeat', False) and portal.can_enter(character):
                    stage_result = completed_result
                    result_elapsed = 0.0
                    character.clear_stage_attacks()
                    character.pressed_keys.clear()
                    character.read_direction()
                    break
            elif event.type in (SDL_KEYDOWN, SDL_KEYUP) and event.key == SDLK_p:
                continue
            else:
                character.handle_event(event)
        elif event.type in (SDL_KEYDOWN, SDL_KEYUP) and event.key == SDLK_p:
            if (event.type == SDL_KEYDOWN and not p_held and not getattr(event, 'repeat', False)
                    and intro is None and character.health > 0):
                # 다음 갱신에서 자연 만료와 동일한 포털 생성 경로를 실행합니다.
                hud.deadline = 0.0
            p_held = event.type == SDL_KEYDOWN
        elif intro is not None:
            if event.type == SDL_KEYDOWN and event.key == SDLK_SPACE:
                intro.elapsed = intro.duration
            elif intro.transformation and event.type == SDL_KEYUP:
                character.handle_event(event)
        else:
            character.handle_event(event)


def update(delta_time):
    global intro, stage_result, result_elapsed, portal, completed_result, spawner, transition, running
    if transition is not None:
        transition.update(delta_time)
        if transition.covered and not transition.loaded:
            transition.loaded = True
            if transition.target_stage is not None:
                _advance_stage()
            # 전환 순간에는 완전히 덮인 화면을 최소 한 프레임 유지합니다.
            transition.elapsed = transition.CLOSE_TIME
        if transition.done:
            if transition.target_stage is None:
                running = False
            elif intro is None:
                hud.start_stage(transition.target_stage)
            transition = None
        return
    if stage_result is not None:
        result_elapsed += max(0, delta_time)
        return
    character.combo.update()
    if portal is not None:
        game_world.update(max(0, delta_time))
        return
    if intro is not None:
        if intro.update(delta_time):
            if intro.transformation:
                character.enemies[0].finish_transformation()
                hud.resume_timer()
            else:
                hud.start_stage(3)
            intro.close()
            intro = None
        return
    if character.health > 0 and hud.remaining_seconds() <= 0:
        character.combo.finish()
        completed_result = StageResult(hud.stage, character.combo.total_score)
        character.clear_stage_attacks()
        character.enemies.clear()
        spawner = None
        portal = StagePortal(character.canvas_width / 2, character.ground_y,
                             final=hud.stage == hud.TOTAL_STAGES)
        # 몬스터와 남은 투사체, 용암을 함께 지워 포털로 안전하게 이동합니다.
        game_world.world[1][:] = [portal, character]
        return
    if isinstance(character, (Vesper, Nox)):
        delta_time = character.advance_feedback(delta_time)
    if delta_time > 0:
        game_world.update(delta_time)
    if character.health <= 0:
        character.combo.finish()
    if spawner is not None:
        spawner.update(hud.remaining_seconds())
    if hud.stage == 3 and character.enemies[0].form == 'transforming':
        hud.pause_timer()
        intro = VergilIntro(transformation=True)


def _render_world():
    if not isinstance(character, (Vesper, Nox)) or character.shake_remaining <= 0:
        game_world.render()
        return
    # 월드만 흔들고 원래 뷰포트를 복구해 HUD와 다음 프레임에 영향을 주지 않습니다.
    viewport = canvas.SDL_Rect()
    canvas.SDL_RenderGetViewport(canvas.renderer, byref(viewport))
    t = character.shake_remaining
    offset = int(7 * min(1, t / .12) * sin(t * 155))
    shifted = canvas.SDL_Rect(viewport.x + offset, viewport.y - offset // 2,
                              viewport.w, viewport.h)
    canvas.SDL_RenderSetViewport(canvas.renderer, byref(shifted))
    try:
        game_world.render()
    finally:
        canvas.SDL_RenderSetViewport(canvas.renderer, byref(viewport))


def draw():
    clear_canvas()
    if intro is not None and transition is None:
        intro.draw(hud)
    else:
        if stage_result is not None:
            game_world.render()
        else:
            _render_world()
        hud.draw(character)
        if portal is not None and stage_result is None:
            portal.draw_prompt(hud.stage_font, character)
        if stage_result is not None:
            hud.draw_result(stage_result, result_elapsed)
    if transition is not None:
        transition.draw()
    update_canvas()


def finish():
    global character, hud, running, intro, p_held, spawner, stage_result, result_elapsed
    global portal, completed_result, transition
    portal = completed_result = transition = None
    stage_result, result_elapsed = None, 0.0
    spawner = None
    if intro is not None:
        intro.close()
    intro, p_held = None, False
    game_world.clear()
    character = None
    if hud is not None:
        hud.close()
    hud = None
    Character.images = None
    running = False
