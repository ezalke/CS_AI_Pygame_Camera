import os
import time
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
os.environ.setdefault("SDL_VIDEODRIVER","dummy")
os.environ.setdefault("SDL_AUDIODRIVER","dummy")
import play
import camera
import pygame as pg

class PickerTests(TestCase):
    def test_explicit_choice(self):
        with patch.dict(os.environ, {"SPEED_SLICER_CAMERA":"2"}):
            self.assertEqual(camera.camera_indices("1"), (1,))
            self.assertEqual(set(camera.camera_indices("Auto")), {0,1})

    def test_preview_and_save(self):
        pg.init()
        with tempfile.TemporaryDirectory() as tmp, patch.object(play,"ROOT",Path(tmp)), patch.object(play,"Tracker") as tracker:
            play.canvas = pg.display.set_mode(play.SIZE)
            play.background = pg.Surface(play.SIZE)
            tracker.side_effect = lambda choice: Mock(sample=None, error="Unavailable")
            g = play.Game()
            self.addCleanup(g.store.db.close)
            g.user, g.controls, g.capacity, g.reach = "player", "Webcam", 12, "Standard"
            g.start("Tutorial")
            first = g.camera
            g.render()
            g.buttons[2][1]()
            first.close.assert_called_once()
            tracker.assert_called_with("1")
            self.assertIsNone(g.store.camera_choice(g.user))
            g.camera.error = None
            g.camera.sample = (time.monotonic(),1,(.5,.5),bytes(320*240*3),False,())
            g.render()
            g.buttons[-1][1]()
            self.assertEqual(g.page, "play")
            self.assertEqual(g.store.camera_choice(g.user),"1")
            self.assertIsNone(g.store.camera_choice("other"))
            g.store.db.close()
