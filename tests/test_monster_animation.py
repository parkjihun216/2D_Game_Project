import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from monsters import ChainHound, Gargoyle, BellExecutioner, ChoirShade
from jungle_monsters import BriarJaguar, OrchidMantis, SporeToad, JadeHornet, RootGuardian
from ember_wisp import EmberWisp
from monster_movement import MovementAtlas


class MonsterAnimationTests(unittest.TestCase):
    KINDS = (ChainHound, Gargoyle, BellExecutioner, ChoirShade, BriarJaguar,
             OrchidMantis, SporeToad, JadeHornet, RootGuardian, EmberWisp)

    def make_enemy(self, kind):
        player = SimpleNamespace(x=1400, y=200, ground_y=200, health=100, canvas_width=1920)
        enemy = kind(Mock(w=600, h=600), 300, 200 + kind.FOOT_OFFSET, player)
        stage = 1 if kind in (ChainHound, Gargoyle, BellExecutioner, ChoirShade, EmberWisp) else 2
        enemy.movement = MovementAtlas(Mock(w=1122, h=1402), stage)
        return enemy

    def test_each_monster_uses_different_sprite_rectangles_without_moving_hitbox(self):
        for kind in self.KINDS:
            with self.subTest(kind=kind.__name__):
                enemy = self.make_enemy(kind)
                enemy.timer = 100
                crops = set()
                for _ in range(240):
                    enemy.update(1 / 60)
                    position = enemy.x, enemy.y
                    enemy.draw_sprite(0)
                    self.assertEqual((enemy.x, enemy.y), position)
                    args = enemy.movement.image.clip_composite_draw.call_args.args
                    crops.add(args[:4])
                    self.assertEqual(args[4], 0)  # no rotation or fake body wobble
                    self.assertAlmostEqual(args[8] / args[2], args[9] / args[3])
                self.assertEqual(len(crops), 4)
                enemy.image.clip_composite_draw.assert_not_called()

    def test_ground_stop_and_warning_use_still_frame(self):
        enemy = self.make_enemy(ChainHound)
        enemy.update(.4)
        self.assertNotEqual(enemy.movement_frame(), 0)
        enemy.phase = 'warning'
        self.assertEqual(enemy.movement_frame(), 0)
        enemy.update(.01)
        self.assertEqual(enemy.move_speed, 0)
        enemy.phase = 'ready'
        self.assertEqual(enemy.movement_frame(), 0)
        enemy.health = 0
        enemy.update(.1)
        self.assertEqual(enemy.movement_frame(), 0)

    def test_ground_stride_is_based_on_distance_not_frame_rate(self):
        frames = []
        for dt in (1 / 30, 1 / 60, 1 / 120):
            enemy = self.make_enemy(ChainHound)
            for _ in range(round(.5 / dt)):
                enemy.update(dt)
            frames.append(enemy.movement_frame())
        self.assertEqual(len(set(frames)), 1)

    def test_ground_frames_share_foot_anchor_and_left_facing_flips(self):
        for kind in (ChainHound, BellExecutioner, OrchidMantis, RootGuardian):
            enemy = self.make_enemy(kind)
            enemy.facing = -1
            for frame in range(4):
                enemy.movement.draw(enemy, frame)
                args = enemy.movement.image.clip_composite_draw.call_args.args
                self.assertEqual(args[5], 'h')
                self.assertAlmostEqual(args[7] - args[9] / 2, enemy.y - enemy.FOOT_OFFSET)

    def test_flying_wings_continue_when_hovering_and_toad_tracks_jump_phase(self):
        enemy = self.make_enemy(Gargoyle)
        enemy.move_speed = 0
        frames = set()
        for age in (0, .13, .26, .39):
            enemy.age = age
            frames.add(enemy.movement_frame())
        self.assertEqual(frames, {0, 1, 2, 3})
        toad = self.make_enemy(SporeToad)
        for elapsed, frame in ((0, 0), (.13, 1), (.26, 2), (.39, 3), (.6, 0)):
            toad.patrol_time = elapsed
            self.assertEqual(toad.movement_frame(), frame)

    def test_health_bar_height_does_not_bounce_with_visual_animation(self):
        enemy = self.make_enemy(BellExecutioner)
        enemy.move_speed = 58
        enemy.move_dx = 1
        tops = []
        for distance in (0, 20, 40):
            enemy.move_distance = distance
            tops.append(enemy.draw_sprite(0))
        self.assertEqual(len(set(tops)), 1)

    def test_teleport_is_not_counted_as_a_walking_stride(self):
        enemy = self.make_enemy(ChoirShade)
        enemy.phase, enemy.timer = 'warning', 0
        enemy.target = (1400, 265)
        enemy.player.take_damage = Mock()
        enemy.update(.016)
        self.assertEqual(enemy.move_speed, 0)
        self.assertEqual(enemy.move_distance, 0)


if __name__ == '__main__':
    unittest.main()
