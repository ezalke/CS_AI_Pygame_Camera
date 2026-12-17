import os
import time
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg
import play
from game import Fruit, Run, Store
from camera import gesture, Tracker


class Fixes(unittest.TestCase):
    def test_outside(self):
        hand = [SimpleNamespace(x=.5, y=.5) for _ in range(21)]
        self.assertEqual(gesture([hand])[0], (.5, .5))
        hand[8].x = 1.01
        self.assertEqual(gesture([hand]), (None, False))
        self.assertEqual(gesture([]), (None, False))

    def test_gap(self):
        g = play.Game.__new__(play.Game)
        g.run = Run("Training")
        g.trail, g.effects, g.buttons = [], [], []
        g.previous = None
        g.reach, g.smoothing = "Low", "Off"
        g.camera = SimpleNamespace(error=None, sample=(time.monotonic(), 1, (.2,.5), None, False))
        g.begin_tracking()
        self.assertFalse(g.camera.preview_enabled)
        g.run.fruits = [Fruit("Apple",480,270)]
        g.update(.01)
        g.camera.sample = (time.monotonic()+.01, 3, (.8,.5), None, False)
        g.update(.01)
        self.assertEqual(g.run.score, 0)
        g.camera.sample = None
        for _ in range(21):
            g.update(.1)
        self.assertTrue(g.gesture_pause)
        self.assertIsNone(g.previous)
        for i in range(12):
            g.camera.sample = (time.monotonic(), 4 if i<6 else 6, (.4,.5), None, False)
            g.update(.1)
        self.assertTrue(g.gesture_pause)
        for _ in range(6):
            g.update(.1)
        self.assertFalse(g.gesture_pause)

    def test_moving(self):
        r = Run("Training")
        f = Fruit("Kiwi",50,10)
        r.fruits = [f]
        r.remember_positions()
        f.y = 90
        self.assertEqual(len(r.slice((0,50),(100,50))),1)

    def test_near_miss(self):
        r = Run("Training")
        f = Fruit("Mango",10,150)
        r.fruits = [f]
        r.remember_positions()
        f.y = 50
        self.assertFalse(r.slice((0,50),(100,50)))

    def test_order(self):
        r = Run("Endless Royal")
        r.fruits = [Fruit("Apple",150,0), Fruit("Bomb",90,0), Fruit("Kiwi",30,0)]
        self.assertEqual(len(r.slice((0,0),(200,0))),1)
        self.assertEqual(r.reason,"Bomb sliced")

    def test_audio(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"scores.db"
            store = Store(path)
            store.db.execute("INSERT INTO users(name) VALUES ('test')")
            store.set_preferences("test",12,"Indie","Mouse","Standard","Balanced",25)
            store.db.close()
            store = Store(path)
            self.assertEqual(store.preferences("test")[1::4], ("Indie",25))
            self.assertEqual(store.preferences("other")[-1],100)
            store.db.close()
            g = play.Game.__new__(play.Game)
            g.music, g.volume = "Indie", 25
            g.audio()
            self.assertAlmostEqual(pg.mixer.music.get_volume(),.25)
            g.music = "Mute"
            g.audio()
            self.assertFalse(pg.mixer.music.get_busy())

    def test_camera_pipeline(self):
        import numpy as np
        with patch("cv2.VideoCapture") as capture:
            capture.return_value.read.return_value = (True,np.zeros((480,640,3),dtype=np.uint8))
            t = Tracker()
            try:
                for enabled in (True,False):
                    t.preview_enabled = enabled
                    deadline = time.monotonic()+10
                    while time.monotonic()<deadline and not t.error:
                        sample = t.sample
                        if sample and bool(sample[3]) == enabled:
                            break
                        time.sleep(.01)
                    else:
                        self.fail(t.error or "Camera timeout")
                    self.assertIsNone(sample[2])
            finally:
                t.close()
            capture.return_value.release.assert_called_once()


if __name__ == "__main__":
    unittest.main()
