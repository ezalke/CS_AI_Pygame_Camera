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
