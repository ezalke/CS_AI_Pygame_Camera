"""Replay hand landmarks and frame gaps without a physical webcam."""
from types import SimpleNamespace as Point
from unittest import TestCase
from unittest.mock import patch

from camera import gesture
from game import Fruit, Run
from play import Game


class TrackingTests(TestCase):
    def test_cropped_outer_palm(self):
        hand = [Point(x=.87, y=.5) for _ in range(21)]
        hand[8].y = .23
        hand[17].x = 1.03
        hand[13].x = 1.01
        self.assertEqual(gesture([hand]), ((.87, .23), False))
        hand[8].x = 1.01
        self.assertEqual(gesture([hand]), (None, False))

    def test_unanchored_tip(self):
        hand = [Point(x=.5, y=.5) for _ in range(21)]
        hand[5].y = hand[6].y = 1.1
        self.assertEqual(gesture([hand]), (None, False))

    def test_point_towards_lens_and_real_fist(self):
        hand = [Point(x=.5, y=.5, z=0) for _ in range(21)]
        hand[0].y = .8
        for joint in (6, 10, 14, 18):
            hand[joint].y = .38
        hand[5].y = .41
        hand[6].z = -.10
        hand[8].z = -.31
        hand[8].y = .40
        self.assertFalse(gesture([hand])[1])
        hand[8].z, hand[8].y = 0, .53
        self.assertTrue(gesture([hand])[1])

    def game(self):
        g = Game.__new__(Game)
        g.run = Run("Training")
        g.trail, g.effects, g.buttons = [], [], []
        g.previous = None
        g.reach, g.smoothing = "Low", "Balanced"
        g.sfx = "Off"
        g.camera = Point(error=None, sample=(1,1,(.2,.5),None,False))
        with patch("play.time.monotonic", return_value=1):
            g.begin_tracking()
            g.update(.01)
        return g

    def test_short_movement_and_stationary_noise(self):
        g = self.game()
        x,y = g.previous
        g.follow_tip((x+1,y))
        self.assertEqual(g.previous,(x,y))
        g.follow_tip((x+3,y))
        self.assertEqual(g.previous,(x+2,y))
        g.follow_tip((x+40,y))
        self.assertEqual(g.previous,(x+40,y))

    def test_ring_contact_without_larger_bombs(self):
        g = self.game()
        x,y = g.previous
        g.run.fruits = [Fruit("Orange", x+50, y+31), Fruit("Bomb", x+80,y+31)]
        g.follow_tip((x+120,y))
        self.assertEqual(g.run.score,1)
        self.assertEqual([f.kind for f in g.run.fruits],["Bomb"])

    def test_quick_out_and_back_between_draws(self):
        g = self.game()
        g.run.fruits = [Fruit("Apple",480,270)]
        path = ((1.03,(.65,.5)),(1.06,(.21,.5)))
        g.track_path((1.06,1,(.21,.5),None,False,path),(201,270))
        self.assertEqual(g.run.score,1)

    def test_return_across_gap_has_no_cut(self):
        g = self.game()
        g.run.fruits = [Fruit("Apple",480,270)]
        g.track_path((1.07,3,(.8,.5),None,False,((1.04,(.6,.5)),)),(767,270))
        self.assertEqual(g.run.score,0)

    def test_aim_feedback(self):
        g = self.game()
        with patch("play.time.monotonic",return_value=1.05):
            self.assertIn("Pointing",g.tracking_status(g.camera.sample))
            self.assertIn("Fist",g.tracking_status((1,2,(.4,.4),None,True)))
            self.assertIn("Hand lost",g.tracking_status((1,3,None,None,False)))
            self.assertEqual(g.tracking_status((.2,1,(.4,.4),None,False)),"Camera delayed")
