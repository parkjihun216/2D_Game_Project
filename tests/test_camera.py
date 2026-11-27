import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from camera import WorldCamera
from stage_portal import StagePortal


class CameraTests(unittest.TestCase):
    def test_tracks_player_and_clamps_at_both_edges(self):
        camera = WorldCamera(3840)
        for player_x, expected in ((0, 0), (960, 0), (1440, 480),
                                    (1920, 960), (2880, 1920), (3800, 1920)):
            camera.follow(player_x)
            self.assertEqual(camera.x, expected)
        camera.follow(1440)
        self.assertEqual(1440 - camera.x, 960)

    def test_single_screen_world_does_not_scroll(self):
        camera = WorldCamera(1920)
        for x in (100, 960, 1800):
            camera.follow(x)
            self.assertEqual(camera.x, 0)

    def test_portal_prompt_and_interaction_use_different_coordinate_spaces(self):
        portal = StagePortal(1440, 200)
        portal.update(1)
        player = SimpleNamespace(x=1440, y=200, health=100)
        font = Mock()
        portal.draw_prompt(font, player, camera_x=480)
        self.assertEqual(font.draw.call_args.args[0], 860)
        self.assertTrue(portal.can_enter(player))
        player.x = 960
        self.assertFalse(portal.can_enter(player))
