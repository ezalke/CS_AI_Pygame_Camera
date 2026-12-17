import os
import unittest
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg
from game import Run, Store, Fruit, HEIGHT, REGULAR
from fruit_fx import sprite, burst, PALETTE
from sounds import NOTES, synthesise


class BonusTests(unittest.TestCase):
    def warned(self):
        r = Run("Endless Royal")
        r.slices = 19
        r.score = 49
        r.fruits = [Fruit("Mango", 200, 200)]
        r.slice((100,200),(300,200))
        self.assertEqual(r.warning_until, 2)
        r.next_spawn = 10
        r.advance(1.99)
        self.assertFalse(r.fruits)
        r.advance(.011)
        self.assertEqual([f.kind for f in r.fruits], ["Eggplant"])
        return r

    def test_reward_and_rearm(self):
        r = self.warned()
        r.misses = 4
        r.fruits[0].x, r.fruits[0].y = 200, 200
        r.slice((100,200),(300,200))
        self.assertEqual((r.score,r.combo,r.best_combo),(75,10,10))
        self.assertEqual((r.misses,r.next_bonus,r.slices),(0,40,20))
        r.release()
        r.fruits = [Fruit("Apple",200,200)]
        r.slice((100,200),(300,200))
        self.assertEqual((r.score,r.combo),(86,11))
        self.assertIsNone(r.warning_until)

    def test_live_combo(self):
        r = self.warned()
        r.combo, r.last_slice, r.score = 3, r.elapsed, 55
        r.fruits[0].x, r.fruits[0].y = 200,200
        r.slice((100,200),(300,200))
        self.assertEqual((r.combo,r.score),(30,83))

    def test_miss(self):
        r = self.warned()
        r.misses = 3
        r.fruits[0].y, r.fruits[0].vy = HEIGHT+100, 100
        r.advance(.02)
        self.assertEqual((r.misses,r.next_bonus,r.bonus_live),(3,40,False))

    def test_every_twenty_fruit(self):
        r = Run("Training")
        r.next_spawn = 100
        for milestone in (20, 40):
            for _ in range(19):
                r.fruits = [Fruit("Apple", 200, 200)]
                r.slice((100,200),(300,200))
                self.assertIsNone(r.warning_until)
            self.assertGreater(r.score, 50)
            r.fruits = [Fruit("Mango", 200, 200)]
            r.slice((100,200),(300,200))
            self.assertEqual(r.slices, milestone)
            self.assertIsNotNone(r.warning_until)
            r.advance(2)
            r.fruits[0].x, r.fruits[0].y = 200, 200
            r.slice((100,200),(300,200))
            self.assertEqual(r.slices, milestone)

    def test_multi_swipe_carry(self):
        r = Run("Training")
        r.slices = 18
        r.fruits = [Fruit("Apple",x,200) for x in (100,200,300)]
        r.slice((0,200),(400,200))
        self.assertEqual((r.slices,r.next_bonus),(21,40))
        r.fruits = [Fruit("Bomb",200,200),Fruit("Kiwi",300,200)]
        r.slice((0,200),(400,200))
        self.assertEqual((r.slices,r.next_bonus),(22,40))

    def test_shape(self):
        r = Run("Training")
        r.fruits = [Fruit("Eggplant",200,200,radius=33)]
        self.assertFalse(r.slice((166,180),(182,180)))
        self.assertTrue(r.slice((183,180),(230,180)))

    def test_settings(self):
        db = Store(":memory:")
        db.db.execute("INSERT INTO users(name) VALUES ('abc')")
        db.set_preferences("abc",12,"Mute","Mouse","Low","Off",50,"Off")
        self.assertEqual(db.sound_setting("abc"),"Off")
        self.assertEqual(db.preferences("abc")[-1],50)
        db.db.close()

    def test_sounds_and_visuals(self):
        pg.mixer.init()
        self.assertEqual(len(REGULAR),8)
        self.assertEqual(set(REGULAR),set(PALETTE)-{"Eggplant"})
        self.assertEqual(len({synthesise(k).get_raw() for k in REGULAR}),8)
        for key in REGULAR:
            r = Run("Training")
            r.fruits = [Fruit(key,200,200)]
            self.assertEqual(len(r.slice((100,200),(300,200))),1)
        for key in NOTES:
            self.assertGreater(synthesise(key).get_length(), .08)
        screen = pg.Surface((300,300))
        for key in PALETTE:
            self.assertTrue(sprite(key,26).get_at((52,52)).a)
            for age in (0,.2,.54):
                burst(screen,Fruit(key,150,150),age)
