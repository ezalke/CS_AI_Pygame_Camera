"""Speed Slicer • desktop edition"""

from functools import lru_cache
from pathlib import Path
import math
import sqlite3
import time
import pygame as pg
from game import (
    Store,
    Run,
    WIDTH,
    HEIGHT,
    CAPACITIES,
    TRACKS,
    MODES,
    TYPES,
    PANEL,
    BG,
    ACCENT,
    INK,
    MUTED,
    TRIAL_SECONDS,
    WARNING_SECONDS,
    BONUS_INTERVAL,
    COMBO_WINDOW,
)
from camera import Tracker, camera_indices
from fruit_fx import sprite, burst
from sounds import NOTES, synthesise

ROOT = Path(__file__).resolve().parent
PINK = "#ff8298"
GOLD = "#ffd273"
SIZE = WIDTH, HEIGHT
FRUIT = tuple(TYPES)
TIP_RADIUS = 9


@lru_cache(None)
def font(size):
    return pg.font.Font(None, size)


def label(value, x, y, size=26, color=INK, align="center"):
    surface = font(size).render(str(value), True, color)
    canvas.blit(surface, surface.get_rect(**{align: (x, y)}))


def box(rect, color=PANEL, radius=12, width=0):
    pg.draw.rect(canvas, color, rect, width, border_radius=radius)


def fruit(kind, x, y, r):
    x, y = round(x), round(y)

    if kind == "Bomb":
        pg.draw.circle(canvas,"#354361",(x,y),r)
        pg.draw.circle(canvas,"#101727",(x,y),round(.86*r))
        label("!", x, y, r * 2, PINK)
        return
    if kind == "Eggplant":
        pg.draw.circle(canvas, GOLD, (x,y), round(r*1.6), 2)
    img = sprite(kind,r)
    canvas.blit(img,img.get_rect(center=(x,y)))


class Game:
    selected_camera = None
    saved_camera = None

    def __init__(self):
        self.store = Store(ROOT / "scores.db")
        self.page = "auth"
        self.fields = ["", ""]
        self.field = 0
        self.register = False
        self.message = ""
        self.buttons = []
        self.live = True
        self.camera = None
        self.run = None
        self.previous = None
        self.trail = []
        self.effects = []
        self.sounds = {}
        self.sfx = "On"
        self.board_mode = MODES[0]
        self.user = None

    def button(self, text, rect, action, active=False, enabled=True):
        area = pg.Rect(rect)
        hover = area.collidepoint(pg.mouse.get_pos()) and enabled
        color = ACCENT if active else "#2e4660" if hover else PANEL
        box(area, color)
        if hover:
            box(area, INK, 12, 2)
        label(text, *area.center, 24, BG if active else INK if enabled else "#8696ab")
        if enabled:
            self.buttons.append((area, action))

    def go(self, page):
        if self.camera:
            self.camera.close()
            self.camera = None
        self.end_stroke()
        self.message = ""
        self.page = page
        self.quitting = False
        self.buttons.clear()
        if page == "home":
            self.run = None
            self.category = self.controls
            self.best = [self.store.best(self.user, mode, self.controls) for mode in MODES[:2]]
        if page == "settings":
            self.draft = [self.capacity, self.music, self.controls, self.reach, self.smoothing, self.volume, self.sfx]
        if page == "check":
            indices = camera_indices()
            default = str(indices[0]) if len(indices) == 1 else "Auto"
            self.selected_camera = self.saved_camera or default
            self.camera = Tracker(self.selected_camera)
        if page == "board":
            self.rows = self.store.leaderboard(self.board_mode, self.category)

    def authenticate(self):
        name, password = self.fields
        try:
            if self.register:
                issue = self.store.register(name, password)
            else:
                issue = (
                    None
                    if self.store.login(name, password)
                    else "Check your username and password."
                )
            if issue:
                self.message = issue.splitlines()[0]
                return
            self.capacity, self.music, self.controls, self.reach, self.smoothing, self.volume = self.store.preferences(name)
            self.sfx = self.store.sound_setting(name)
            self.saved_camera = self.store.camera_choice(name)
        except sqlite3.Error:
            self.message = "Cannot open the local account. Check folder permissions."
            return
        self.user = name
        self.fields = ["", ""]
        self.go("home")
        self.audio()

    def audio(self):
        try:
            if pg.mixer.get_init():
                pg.mixer.music.stop()
            if getattr(self, "sfx", "Off") == "On" and self.volume:
                if not pg.mixer.get_init():
                    pg.mixer.init()
                if not self.sounds:
                    self.sounds = {key: synthesise(key) for key in NOTES}
                for sound in self.sounds.values():
                    sound.set_volume(self.volume / 100)
            if self.music != "Mute":
                if not pg.mixer.get_init():
                    pg.mixer.init()
                pg.mixer.music.load(str(ROOT / "music" / TRACKS[self.music]))
                pg.mixer.music.set_volume(self.volume / 100)
                pg.mixer.music.play(-1)
        except (pg.error, OSError):
            self.message = "Audio unavailable. Check your sound output and music folder."

    def cue(self, key):
        if self.sfx == "On" and self.volume and key in self.sounds and pg.mixer.get_init():
            self.sounds[key].play()

    def logout(self):
        self.sfx = "Off"
        self.music = "Mute"
        self.audio()
        self.user = None
        self.field = 0
        self.register = False
        self.go("auth")

    def auth(self):
        fruit("Apple", 117, 185, 51)
        fruit("Kiwi", 797, 350, 64)
        fruit("Mango", 839, 156, 33)
        label("SPEED SLICER", 480, 85, 77, ACCENT)
        for i, title in enumerate(("Username", "Password")):
            y = 177 + i * 86
            label(title, 300, y - 34, 22, MUTED, "midleft")
            area = pg.Rect(296, y - 22, 368, 48)
            box(area)
            if self.field == i:
                box(area, ACCENT, 12, 2)
            value = "*" * len(self.fields[i]) if i else self.fields[i]
            label(value[-22:] + ("|" if self.field == i else ""), 310, y + 2, 25, INK, "midleft")
            self.buttons.append((area, lambda i=i: setattr(self, "field", i)))
        self.button(
            "Create player" if self.register else "Log in",
            (296, 320, 368, 48),
            self.authenticate,
            True,
        )
        self.button(
            "Back to login" if self.register else "Create local account",
            (296, 380, 368, 44),
            self.switch_auth,
        )
        label(
            (
                "Use 8+ characters with uppercase, lowercase and a number."
                if self.register
                else "Accounts and scores stay on this computer."
            ),
            480,
            455,
            21,
            MUTED,
        )

    def switch_auth(self):
        self.register = not self.register
        self.message = ""
        self.fields[1] = ""
        self.field = 0

    def home(self):
        label("SPEED SLICER", 47, 61, 59, ACCENT, "midleft")
        label(f"{self.user}   /   {self.controls}", 49, 109, 25, MUTED, "midleft")
        self.button("Leaderboard", (467, 40, 165, 44), lambda: self.go("board"))
        self.button("Settings", (645, 40, 124, 44), lambda: self.go("settings"))
        self.button("Log out", (782, 40, 126, 44), self.logout)
        hints = [
            "Avoid bombs and five missed fruit.",
            "Score as much as you can in 60 seconds.",
            "Unlimited practice at a steady pace.",
            "Learn swipes and combos.",
        ]
        for i, mode in enumerate(MODES):
            x, y = 48 + i % 2 * 440, 137 + i // 2 * 161
            rect = pg.Rect(x, y, 422, 151)
            box(rect, "#223952" if rect.collidepoint(pg.mouse.get_pos()) else PANEL, 18)
            label(mode, x + 21, y + 36, 36, INK, "midleft")
            label(hints[i], x + 21, y + 78, 22, MUTED, "midleft")
            label(
                f"Best   {self.best[i]}" if i < 2 else "Start   >",
                x + 21,
                y + 117,
                23,
                ACCENT,
                "midleft",
            )
            fruit(FRUIT[i % 3], x + 368, y + 39, 21)
            self.buttons.append((rect, lambda mode=mode: self.start(mode)))

        self.button("Strategy    /    Slice and merge fruit before storage fills", (48, 468, 862, 43),
                    lambda: self.start("Strategy"))

    def board(self):
        label("Leaderboard", 180, 49, 42)
        self.button("Menu", (785, 25, 125, 44), lambda: self.go("home"))
        for i, mode in enumerate(MODES[:2]):
            self.button(
                mode,
                (70 + i * 226, 90, 210, 42),
                lambda mode=mode: self.show_board(mode),
                self.board_mode == mode,
            )
        for i, category in enumerate(("Mouse", "Webcam", "Mixed", "Legacy")):
            self.button(category, (515 + i*103, 90, 99, 42),
                        lambda category=category: self.filter_scores(category), self.category == category)
        if not self.rows:
            label("Finish a run to add your first score.", 480, 292, 28, MUTED)
        for i, (name, score) in enumerate(self.rows):
            y = 166 + i * 35
            label(i + 1, 103, y, 25, MUTED)
            label(name, 158, y, 26, INK, "midleft")
            label(score, 867, y, 27, ACCENT, "midright")

    def filter_scores(self, category):
        self.category = category
        self.go("board")

    def show_board(self, mode):
        self.board_mode = mode
        self.go("board")

    def settings(self):
        label("Settings", 480, 40, 45)
        rows = [
            ("Controls", 2, ("Mouse", "Webcam")),
            ("Camera sensitivity", 3, ("Low", "Standard", "High")),
            ("Smoothing", 4, ("Off", "Balanced", "Steady")),
            ("Strategy slots", 0, CAPACITIES),
            ("Music", 1, tuple(TRACKS)),
            ("Volume", 5, (0, 25, 50, 75, 100)),
            ("Sound effects", 6, ("On", "Off")),
        ]
        for i, (title, index, values) in enumerate(rows):
            y = 64 + i * 49
            label(title, 72, y + 22, 28, INK, "midleft")
            w = 620 // len(values)
            for j, value in enumerate(values):
                self.button(
                    f"{value}%" if index == 5 else value,
                    (266 + j * w, y, w - 7, 46),
                    lambda k=index, v=value: self.draft.__setitem__(k, v),
                    self.draft[index] == value,
                )
        label("Higher sensitivity needs less hand movement. Steady reduces jitter.", 480, 417, 21, MUTED)
        self.button("Cancel", (220, 438, 248, 50), self.back)
        self.button("Save", (488, 438, 248, 50), self.save_settings, True)

    def save_settings(self):
        try:
            self.store.set_preferences(self.user, *self.draft)
        except sqlite3.Error:
            self.message = "Could not save settings. Please retry."
            return
        self.capacity, self.music, self.controls, self.reach, self.smoothing, self.volume, self.sfx = self.draft
        self.mouse_override = False
        self.back()
        self.audio()

    def start(self, mode):
        self.run = Run(mode, self.capacity)
        self.effects.clear()
        self.mouse_override = False
        self.resume()

    def resume(self):
        if self.controls == "Webcam" and not self.mouse_override:
            self.go("check")
        else:
            self.use_mouse()

    def record_control(self, control):
        if self.run.controls is None or self.run.elapsed == 0:
            self.run.controls = control
        elif self.run.controls != control:
            self.run.controls = "Mixed"

    def end_stroke(self):
        self.previous = None
        self.trail.clear()
        if self.run:
            self.run.release()

    def swipe(self, point):
        if self.previous is not None:
            if self.camera and math.dist(self.previous, point) < 2:
                self.run.remember_positions()
                return
            warning = self.run.warning_until
            radius = TIP_RADIUS if self.camera else 0
            for item, score in self.run.slice(self.previous, point, radius):
                self.effects.append((self.run.elapsed, item, score))
                self.cue(item.kind)
            if warning is None and self.run.warning_until is not None:
                self.cue("Warning")
        self.run.remember_positions()
        self.previous = point
        self.trail.append((self.run.elapsed, point))

    def camera_point(self, sample):
        if self.camera.error or not sample or time.monotonic() - sample[0] > 0.3 or sample[2] is None:
            return None
        return self.map_tip(sample[2])

    def map_tip(self, tip):
        x, y = tip
        margin = {"Low": 0, "Standard": 0.1, "High": 0.22}[self.reach]
        def map_axis(value, size):
            fraction = (value - margin) / (1 - 2 * margin)
            return round(max(0, min(1, fraction)) * (size - 1))
        return map_axis(x, WIDTH), map_axis(y, HEIGHT)

    def tracking_status(self, sample):
        if not sample:
            return "Waiting for camera"
        age = max(0, time.monotonic() - sample[0])
        if age > .3:
            return "Camera delayed"
        state = "Hand lost" if sample[2] is None else "Fist" if sample[4] else "Pointing"
        return f"{state}   /   Frame age {round(age*1000)} ms"

    def switch_camera(self, choice):
        self.camera.close()
        self.selected_camera = choice
        self.message = ""
        self.buttons.clear()
        self.camera = Tracker(choice)

    def check(self):
        label("Check your aim", 70, 32, 39, INK, "midleft")
        label("Camera", 70, 79, 26, MUTED, "midleft")
        for i, choice in enumerate(("Auto", "0", "1", "2", "3", "4", "5")):
            self.button(choice, (168 + i * 104, 59, 98, 40),
                        lambda value=choice: self.switch_camera(value),
                        self.selected_camera == choice)
        sample = self.camera.sample
        label(self.tracking_status(sample), 890, 32, 23, MUTED, "midright")
        point = self.camera_point(sample)
        box((70, 112, 336, 256))
        if sample and not self.camera.error:
            canvas.blit(pg.image.frombytes(sample[3], (320, 240), "RGB"), (78, 120))
            if point:
                x, y = sample[2]
                pg.draw.circle(canvas, ACCENT, (78 + round(x * 320), 120 + round(y * 240)), 9, 3)
        else:
            label(
                "Camera unavailable" if self.camera.error else "Starting camera...",
                238,
                240,
                26,
                MUTED,
            )
        box((438, 112, 452, 256))
        if point:
            pg.draw.circle(
                canvas,
                ACCENT,
                (446 + round(point[0] * 436 / WIDTH), 120 + round(point[1] * 240 / HEIGHT)),
                9,
            )
        else:
            label("Show one hand", 664, 240, 27, MUTED)
        label(
            self.camera.error or "Point to aim. Hold a fist to pause. Hold your hand open to resume.",
            480,
            397,
            23,
            PINK if self.camera.error else MUTED,
        )
        self.button("Back", (70, 436, 142, 48), self.back)
        self.button("Use mouse", (224, 436, 214, 48), self.use_mouse)
        self.button("Retry", (450, 436, 136, 48), lambda: self.switch_camera(self.selected_camera))
        self.button("Start", (598, 436, 292, 48), self.begin_tracking, True, bool(point and not sample[4]))

    def use_mouse(self):
        self.record_control("Mouse")
        self.mouse_override = True
        self.go("play")

    def begin_tracking(self):
        sample = self.camera.sample
        if self.camera_point(sample) and not sample[4]:
            if self.selected_camera != self.saved_camera:
                try:
                    self.store.save_camera(self.user, self.selected_camera)
                    self.saved_camera = self.selected_camera
                except sqlite3.Error:
                    self.message = "Camera preference could not be saved. Continuing for this session."
            self.camera.preview_enabled = False
            self.record_control("Webcam")
            self.gesture_pause = False
            self.hold_time = 0
            self.hold_kind = None
            self.hold_id = None
            self.page = "play"
            self.buttons.clear()
            self.last_sample = None

    def track_path(self, sample, point):
        timestamp, stroke = sample[:2]
        if (self.last_sample is None or self.stroke != stroke
                or timestamp - self.last_sample > 0.25):
            self.end_stroke()
        elif len(sample) > 5:
            # Replay only fresh, unseen turns from this continuous stroke.
            for frame_time, tip in sample[5]:
                if self.last_sample < frame_time < timestamp and timestamp-frame_time <= .10:
                    self.follow_tip(self.map_tip(tip))
        self.stroke, self.last_sample = stroke, timestamp
        self.follow_tip(point)

    def follow_tip(self, point):
        if self.previous is not None:
            # Filter small shakes but let a fast swipe reach its target immediately.
            distance = math.dist(self.previous, point)
            base = {"Off": 1, "Balanced": .72, "Steady": .5}[self.smoothing]
            weight = base + (1-base) * min(1, distance / 30)
            point = tuple(round(a + weight*(b-a)) for a,b in zip(self.previous, point))
        self.swipe(point)

    def update(self, dt):
        if self.page != "play":
            return
        if self.camera:
            sample = self.camera.sample
            point = self.camera_point(sample)
            if self.camera.error:
                error = self.camera.error
                self.go("pause")
                self.message = error
                return
            kind = "lost" if point is None else "fist" if sample[4] else "point"
            hold_id = (kind, sample[1] if point is not None else None)
            if hold_id != self.hold_id:
                self.hold_id = hold_id
                self.hold_kind = kind
                self.hold_time = 0
            self.hold_time += dt
            if self.gesture_pause:
                if kind == "point" and self.hold_time >= 1:
                    self.gesture_pause = False
                    self.last_sample = None
                return
            if kind != "point":
                self.end_stroke()
                self.last_sample = None
                threshold = 0.55 if kind == "fist" else 2
                if self.hold_time >= threshold:
                    self.gesture_pause = True
                    return
            elif sample[0] != self.last_sample:
                self.track_path(sample, point)
        self.run.advance(dt)
        if self.run.reason:
            self.finish()

    def finish(self):
        self.go("results")
        self.saved = True
        self.personal_best = None
        if self.run.mode in MODES[:2]:
            try:
                self.store.save(self.user, self.run)
            except sqlite3.Error:
                self.saved = False
                self.message = "Score could not be saved. Retry before leaving."

            else:
                self.personal_best = self.store.best(self.user, self.run.mode, self.run.controls)

    def play(self):
        run = self.run
        for item in run.fruits:
            fruit(item.kind, item.x, item.y, item.radius)
        self.effects = [effect for effect in self.effects if run.elapsed - effect[0] < 0.55]
        for start, item, score in self.effects:
            age = run.elapsed - start
            burst(canvas, item, age)
            text = f"+{score}"
            if item.kind == "Eggplant":
                text += "   COMBO x10!"
            label(text, max(135,min(825,item.x)), max(96,item.y-42-80*age), 34, GOLD)
        self.trail = [(t, p) for t, p in self.trail if run.elapsed - t < 0.15]
        for (t, a), (_, b) in zip(self.trail, self.trail[1:]):
            pg.draw.line(canvas, ACCENT, a, b, max(1, round(9 - 52 * (run.elapsed - t))))
        if self.previous:
            pg.draw.circle(canvas, INK, self.previous, TIP_RADIUS, 3)
        box((14, 12, 932, 60))
        label(run.mode, 35, 42, 29, INK, "midleft")
        label(f"Score   {run.score}", 304, 42, 28, ACCENT)
        combo = (
            run.combo
            if run.last_slice is not None and run.elapsed - run.last_slice <= COMBO_WINDOW
            else 0
        )
        label(f"Combo   x{combo}", 470, 42, 25, GOLD)
        status = (
            f"{math.ceil(TRIAL_SECONDS-run.elapsed)}s"
            if run.mode == "Time Trial"
            else f"Misses   {run.misses}"
        )
        if run.mode == "Endless Royal":
            status += " / 5"
        if run.mode in ("Endless Royal", "Time Trial", "Training"):
            label(status, 646, 32, 24)
            progress = run.slices % BONUS_INTERVAL
            title = "Next bonus" if run.warning_until or run.bonus_live else "Eggplant"
            label(f"{title}   {progress}/{BONUS_INTERVAL}", 646, 54, 20, "#dfb7ff")
        else:
            label(status, 646, 42, 25)
        self.button("Pause", (748, 19, 86, 46), lambda: self.go("pause"))
        self.button("Settings", (837, 19, 103, 46), lambda: self.go("settings"))
        if run.warning_until is not None:
            box((286,82,388,73), "#432477", 16)
            fruit("Eggplant", 324, 119, 19)
            label("EGGPLANT INCOMING!", 506, 106, 29, GOLD)
            label("Score x1.5   /   Combo x10   /   Reset misses", 506, 132, 18)
            width = round(330 * (run.warning_until-run.elapsed) / WARNING_SECONDS)
            pg.draw.line(canvas, GOLD, (315,151),(315+width,151),3)
        if run.mode == "Tutorial":
            tips = [
                (
                    "Swipe your index finger across the apple."
                    if self.camera
                    else "Hold left click and drag through the apple."
                ),
                "Slice all three mangoes in one quick swipe.",
            ]
            label(tips[run.lesson], 480, 112, 27, ACCENT)
        if self.camera and self.gesture_pause:
            box((174, 197, 612, 145))
            label("Paused", 480, 238, 47, ACCENT)
            label("Hold your hand open for one second to resume", 480, 296, 26)
            return
        if self.camera and self.previous is None:
            hint = "Keep your fist closed to pause" if self.hold_kind == "fist" else "Show your hand to continue"
            if self.hold_kind == "lost" and self.camera.sample and time.monotonic() - self.camera.sample[0] > .3:
                hint = "Camera delayed"
            label(hint, 480, 172, 24, GOLD)
        if run.mode != "Strategy":
            return
        label("Press 1, 2 or 3 to merge three matching fruit", 480, 459, 21, MUTED)
        for i, kind in enumerate(FRUIT):
            count = run.items[kind]
            upgrades = run.items["Upgraded " + kind]
            self.button(
                f"{i+1}   {kind}   {count}   (+{upgrades})",
                (16 + i * 219, 481, 211, 45),
                lambda kind=kind: run.merge(kind),
                count >= 3,
                count >= 3,
            )
        used = run.items.total()
        box((680, 481, 264, 45))
        label(
            f"Storage   {used} / {run.capacity}",
            812,
            503,
            24,
            PINK if used >= run.capacity - 2 else INK,
        )

    def pause(self):
        label("Paused", 480, 104, 61, ACCENT)
        label(self.run.mode, 480, 162, 28, MUTED)
        self.button("Resume", (305, 207, 350, 51), self.resume, True)
        self.button("Settings", (305, 270, 350, 51), lambda: self.go("settings"))
        self.button("Leave run", (305, 333, 350, 51), lambda: self.go("confirm"))

    def confirm(self):
        label("Discard this run?", 480, 192, 46)
        self.button("Keep playing", (224, 280, 248, 53), self.resume, True)
        self.button("Discard", (488, 280, 248, 53), self.discard)

    def discard(self):
        if self.quitting:
            self.live = False
        else:
            self.go("home")

    def results(self):
        label(self.run.mode, 480, 96, 28, MUTED)
        label(self.run.reason, 480, 162, 55, ACCENT)
        box((125, 224, 710, 105))
        for i, (title, value) in enumerate(
            [
                ("Score", self.run.score),
                ("Best combo", self.run.best_combo),
                ("Time", f"{self.run.elapsed:.1f}s"),
            ]
        ):
            label(title, 250 + i * 230, 255, 24, MUTED)
            label(value, 250 + i * 230, 297, 37)
        if self.personal_best is not None:
            label(f"Personal best   {self.personal_best}", 480, 351, 24, ACCENT)
        if self.saved:
            self.button("Play again", (224, 378, 248, 53), lambda: self.start(self.run.mode), True)
        else:
            self.button("Retry save", (224, 378, 248, 53), self.finish, True)
        self.button("Menu", (488, 378, 248, 53), lambda: self.go("home"))

    def back(self):
        if self.page == "pause":
            self.resume()
        elif self.page in ("play", "confirm", "check") or (self.page == "settings" and self.run):
            self.go("pause")
        elif self.page == "auth":
            if self.register:
                self.switch_auth()
            self.fields = ["", ""]
        elif self.page != "home":
            self.go("home")

    def event(self, event):
        if event.type == pg.QUIT:
            if self.run and not self.run.reason:
                self.go("confirm")
                self.quitting = True
            else:
                self.live = False
        elif event.type == pg.WINDOWFOCUSLOST and self.page == "play":
            self.go("pause")
        elif event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE:
                self.back()
            elif self.page == "auth":
                if event.key == pg.K_TAB:
                    self.field = 1 - self.field
                elif event.key == pg.K_BACKSPACE:
                    self.fields[self.field] = self.fields[self.field][:-1]
                elif event.key == pg.K_RETURN:
                    self.authenticate()
            elif self.page == "play" and self.run.mode == "Strategy" and not (self.camera and self.gesture_pause) and event.unicode in ("1", "2", "3"):
                self.run.merge(FRUIT[int(event.unicode) - 1])
        elif event.type == pg.TEXTINPUT and self.page == "auth":
            self.fields[self.field] += event.text
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            for area, action in self.buttons:
                if area.collidepoint(event.pos):
                    action()
                    return
            if self.page == "play" and not self.camera:
                self.end_stroke()
                self.swipe(event.pos)
        elif self.page == "play" and not self.camera:
            if event.type == pg.MOUSEMOTION and self.previous is not None:
                self.swipe(event.pos)
            elif event.type == pg.MOUSEBUTTONUP and event.button == 1:
                if self.previous is not None:
                    self.swipe(event.pos)
                self.end_stroke()

    def render(self):
        canvas.blit(background, (0, 0))
        self.buttons.clear()
        getattr(self, self.page)()
        if self.message:
            label(self.message, 480, 508, 22, PINK)
        pg.display.flip()


def main():
    global canvas, background
    pg.init()
    pg.display.set_caption("Speed Slicer")
    canvas = pg.display.set_mode(SIZE, pg.SCALED | pg.RESIZABLE)
    background = pg.Surface(SIZE)
    for y in range(HEIGHT):
        shade = pg.Color("#162944").lerp(pg.Color("#080f1e"), y / HEIGHT)
        pg.draw.line(background, shade, (0, y), (WIDTH, y))
    clock = pg.time.Clock()
    game = Game()
    try:
        while game.live:
            dt = clock.tick(60) / 1000
            for event in pg.event.get():
                game.event(event)
                if game.page == "play" and game.run.reason:
                    game.finish()
            game.update(dt)
            game.render()
    finally:
        if game.camera:
            game.camera.close()
        game.store.db.close()
        pg.quit()


if __name__ == "__main__":
    main()
