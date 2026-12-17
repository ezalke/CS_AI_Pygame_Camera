"""Speed Slicer desktop development prototype for the OCR H446 NEA."""

import hashlib
import hmac
import math
import random
import secrets
import sqlite3
from collections import Counter
from dataclasses import dataclass

WIDTH, HEIGHT = 960, 540
CAPACITY = 12
CAPACITIES = (6, 9, CAPACITY, 15, 18, 21, 24)
TRACKS = {
    "Mute": None,
    "Electric Rock": "electric_rock.wav",
    "Indie": "indie.wav",
    "Synthwave": "synthwave.wav",
}
COMBO_WINDOW = 1.0
TRIAL_SECONDS = 60
MODES = ("Endless Royal", "Time Trial", "Training", "Tutorial")
TYPES = {"Apple": "#fb7185", "Mango": "#fbbf24", "Kiwi": "#a3e635"}
# Silhouettes are unions of discs in hundredths of the nominal radius.
# Both the renderer and swept collision test use these same outlines.
SHAPES = {
    "Apple": ((-38,-29,63),(38,-29,63),(-28,18,65),(28,18,65),
              (-23,45,50),(23,45,50),(0,0,72)),
    "Mango": ((-14,-39,74),(-12,-18,84),(0,6,84),(18,29,77),
              (36,48,64),(58,62,48),(78,64,33),(96,63,19)),
    "Kiwi": ((0,-21,82),(0,21,82),(0,0,84)),
    "Strawberry": ((-32,-24,62),(32,-24,62),(0,-18,79),
                   (0,6,76),(0,31,63),(0,58,46),(0,80,30)),
    "Eggplant": ((-37,53,73),(-19,41,73),(5,24,64),(23,1,55),
                 (34,-24,47),(38,-52,41),(38,-73,36)),
    "Orange": ((0,0,95),),
    "Pear": ((0,39,83),(0,7,69),(0,-30,53),(0,-65,44)),
    "Watermelon": ((-34,0,81),(34,0,81),(0,0,86)),
    "Pineapple": ((0,46,79),(0,8,82),(0,-26,73)),
    "Bomb": ((0,0,100),),
}
REGULAR = (*TYPES, "Strawberry", "Orange", "Pear", "Watermelon", "Pineapple")
BONUS_INTERVAL = 20
WARNING_SECONDS = 2.0
BG, PANEL, INK, MUTED, ACCENT = "#0b1423", "#18283c", "#f5f8ff", "#bacbe2", "#71f0cf"


def hit_position(start, end, x, y, radius):
    """Return the first contact as a fraction along the mouse movement."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    ox, oy = start[0] - x, start[1] - y
    c = ox * ox + oy * oy - radius * radius
    if c <= 0:
        return 0.0
    a = dx * dx + dy * dy
    b = ox * dx + oy * dy
    discriminant = b * b - a * c
    if a == 0 or discriminant < 0:
        return None
    position = (-b - math.sqrt(discriminant)) / a
    return position if 0 <= position <= 1 else None


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, hash BLOB);
            CREATE TABLE IF NOT EXISTS runs(
                id INTEGER PRIMARY KEY, name TEXT REFERENCES users(name),
                mode TEXT, score INTEGER, combo INTEGER, duration REAL
            );
            CREATE TABLE IF NOT EXISTS collections(
                name TEXT REFERENCES users(name), mode TEXT, fruit TEXT,
                quantity INTEGER CHECK(quantity > 0), PRIMARY KEY(name, mode, fruit)
            );
            CREATE TABLE IF NOT EXISTS preferences(
                name TEXT PRIMARY KEY REFERENCES users(name),
                capacity INTEGER NOT NULL, music TEXT NOT NULL
            );
            UPDATE runs SET mode = 'Endless Royal' WHERE mode = 'Main';
        """)

        with self.db:
            columns = {row[1] for row in self.db.execute("PRAGMA table_info(runs)")}
            if "capacity" not in columns:
                self.db.execute(
                    f"ALTER TABLE runs ADD COLUMN capacity INTEGER NOT NULL DEFAULT {CAPACITY}"
                )

            if "controls" not in columns:
                self.db.execute("ALTER TABLE runs ADD COLUMN controls TEXT NOT NULL DEFAULT 'Legacy'")
            fields = {row[1] for row in self.db.execute("PRAGMA table_info(preferences)")}
            if "sfx" not in fields:
                self.db.execute("ALTER TABLE preferences ADD COLUMN sfx TEXT NOT NULL DEFAULT 'On'")
            if "volume" not in fields:
                self.db.execute("ALTER TABLE preferences ADD COLUMN volume INTEGER NOT NULL DEFAULT 100")
            if "controls" not in fields:
                self.db.execute(
                    "ALTER TABLE preferences ADD COLUMN controls TEXT NOT NULL DEFAULT 'Mouse'"
                )

            for key, default in (("reach", "Standard"), ("smoothing", "Balanced")):
                if key not in fields:
                    self.db.execute(f"ALTER TABLE preferences ADD COLUMN {key} TEXT NOT NULL DEFAULT '{default}'")

        self.db.execute("CREATE TABLE IF NOT EXISTS cameras (name TEXT PRIMARY KEY, device TEXT NOT NULL)")

    def camera_choice(self, name):
        row = self.db.execute("SELECT device FROM cameras WHERE name=?", (name,)).fetchone()
        return row[0] if row else None

    def save_camera(self, name, device):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO cameras VALUES (?, ?)", (name, device))

    def preferences(self, name):
        row = self.db.execute(
            "SELECT capacity, music, controls, reach, smoothing, volume FROM preferences WHERE name = ?", (name,)
        ).fetchone()
        return row or (CAPACITY, "Mute", "Mouse", "Standard", "Balanced", 100)

    def sound_setting(self, name):
        row = self.db.execute("SELECT sfx FROM preferences WHERE name = ?", (name,)).fetchone()
        return row[0] if row else "On"

    def set_preferences(self, name, capacity, music, controls, reach, smoothing, volume=100, sfx="On"):
        if sfx not in ("On", "Off"):
            raise ValueError("Invalid sound setting")
        if volume not in (0, 25, 50, 75, 100):
            raise ValueError("Invalid volume")
        if capacity not in CAPACITIES or music not in TRACKS or controls not in ("Mouse", "Webcam"):
            raise ValueError("Invalid game settings")
        with self.db:
            self.db.execute(
                """
                INSERT INTO preferences (name, capacity, music, controls, reach, smoothing, volume, sfx) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET capacity = excluded.capacity, music = excluded.music, controls = excluded.controls,
                reach = excluded.reach, smoothing = excluded.smoothing, volume = excluded.volume, sfx = excluded.sfx
            """,
                (name, capacity, music, controls, reach, smoothing, volume, sfx),
            )

    def register(self, name, password):
        errors = []
        if not 3 <= len(name) <= 20:
            errors.append("Use 3–20 characters for your username.")
        if not all(c.isalnum() or c == "_" for c in name):
            errors.append("Use only letters, numbers or underscores.")
        if (
            len(password) < 8
            or not any(c.isupper() for c in password)
            or not any(c.islower() for c in password)
            or not any(c.isdigit() for c in password)
        ):
            errors.append("Use 8+ password characters with uppercase, lowercase and a number.")
        if errors:
            return "\n".join(errors)
        salt = secrets.token_bytes(16)
        try:
            with self.db:
                self.db.execute(
                    "INSERT INTO users VALUES (?, ?, ?)",
                    (name, salt, password_hash(password, salt)),
                )
        except sqlite3.IntegrityError:
            return "That username is already taken."
        return None

    def login(self, name, password):
        row = self.db.execute("SELECT salt, hash FROM users WHERE name = ?", (name,)).fetchone()
        return bool(row and hmac.compare_digest(row[1], password_hash(password, row[0])))

    def save(self, name, run):
        with self.db:
            self.db.execute(
                "INSERT INTO runs(name, mode, score, combo, duration, capacity, controls) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name, run.mode, run.score, run.best_combo, run.elapsed, run.capacity, run.controls),
            )
            if run.mode != "Strategy":
                return
            self.db.execute("DELETE FROM collections WHERE name = ? AND mode = ?", (name, run.mode))
            self.db.executemany(
                "INSERT INTO collections VALUES (?, ?, ?, ?)",
                [(name, run.mode, fruit, count) for fruit, count in run.items.items() if count],
            )

    def collection(self, name, mode):
        return dict(
            self.db.execute(
                "SELECT fruit, quantity FROM collections WHERE name = ? AND mode = ?", (name, mode)
            )
        )

    def leaderboard(self, mode, controls):
        return self.db.execute(
            """SELECT name, MAX(score) AS best FROM runs
            WHERE mode = ? AND controls = ?
            GROUP BY name ORDER BY best DESC, name ASC LIMIT 10""",
            (mode, controls),
        ).fetchall()

    def best(self, name, mode, controls):
        return self.db.execute(
            """SELECT COALESCE(MAX(score), 0) FROM runs
            WHERE name = ? AND mode = ? AND controls = ?""",
            (name, mode, controls),
        ).fetchone()[0]


@dataclass(eq=False)
class Fruit:
    kind: str
    x: float
    y: float
    vx: float = 0
    vy: float = 0
    radius: int = 26


class Run:
    """Gameplay state with no Tkinter or database dependencies."""

    def __init__(self, mode, capacity=CAPACITY):
        self.mode = mode
        self.capacity = capacity if mode == "Strategy" else 0
        self.controls = None
        self.pace = 0
        self.fruits = []
        self.items = Counter()
        self.score = self.misses = self.combo = self.best_combo = 0
        self.elapsed = 0.0
        self.next_spawn = 0.25
        self.last_slice = None
        self.reason = None
        self.positions = {}
        self.slices = 0
        self.next_bonus = BONUS_INTERVAL
        self.warning_until = None
        self.bonus_live = False
        self.boost_until = 0
        self.lesson = 0
        if mode == "Tutorial":
            self.setup_lesson()

    def setup_lesson(self):
        self.fruits = [
            Fruit(kind, x, 275)
            for kind, x in (
                [("Apple", 480)]
                if self.lesson == 0
                else [("Mango", 340), ("Mango", 480), ("Mango", 620)]
            )
        ]

    def remember_positions(self):
        self.positions = {f: (f.x, f.y) for f in self.fruits}

    def release(self):
        self.positions.clear()
        # Allow a fresh mouse stroke to use the reward.
        if self.elapsed < self.boost_until:
            return
        self.combo = 0
        self.last_slice = None

    def slice(self, start, end, blade_radius=0):
        if self.reason or start == end:
            return []
        hits = []
        for fruit in self.fruits:
            # In the fruit's frame of reference both endpoints move.
            x, y = self.positions.get(fruit, (fruit.x, fruit.y))
            scale = fruit.radius / 100
            padding = 0 if fruit.kind == "Bomb" else blade_radius
            contacts = (
                hit_position((start[0]-x, start[1]-y),
                             (end[0]-fruit.x, end[1]-fruit.y),
                             cx*scale, cy*scale, radius*scale + padding)
                for cx, cy, radius in SHAPES[fruit.kind]
            )
            contact = min((t for t in contacts if t is not None), default=None)
            if contact is not None:
                hits.append((contact, fruit))
        effects = []
        for _, fruit in sorted(hits, key=lambda hit: hit[0]):
            self.fruits.remove(fruit)
            if fruit.kind == "Bomb":
                if self.mode in ("Endless Royal", "Strategy"):
                    self.reason = "Bomb sliced"
                    break
                continue
            if self.last_slice is None or self.elapsed - self.last_slice > COMBO_WINDOW:
                self.combo = 0
            if fruit.kind == "Eggplant":
                self.misses = 0
                self.combo = max(1, self.combo) * 10
                points = (self.score + 1) // 2
                self.boost_until = self.elapsed + COMBO_WINDOW
            else:
                self.combo += 1
                points = self.combo
                self.pace = min(12, self.pace + 1)
            self.last_slice = self.elapsed
            self.best_combo = max(self.best_combo, self.combo)
            self.score += points
            effects.append((fruit, points))
            if fruit.kind == "Eggplant":
                self.bonus_live = False
                continue
            self.slices += 1
            self.check_bonus()
            if self.items.total() < self.capacity:
                self.items[fruit.kind] += 1
            if self.mode == "Strategy" and self.items.total() == self.capacity:
                self.reason = "Collection full"
                break
        if self.mode == "Tutorial" and not self.fruits:
            if self.lesson == 0:
                self.lesson = 1
                self.release()
                self.setup_lesson()
            elif self.lesson == 1 and self.combo >= 3:
                self.reason = "Tutorial complete"
            elif self.lesson == 1:
                self.release()
                self.setup_lesson()
        return effects

    def merge(self, fruit):
        if self.reason or self.items[fruit] < 3:
            return False
        self.items[fruit] -= 3
        self.items["Upgraded " + fruit] += 1
        return True

    def check_bonus(self):
        # Keep counting during the warning and flight, including multi-fruit swipes.
        if (self.mode not in ("Strategy", "Tutorial")
                and self.slices >= self.next_bonus
                and not self.bonus_live and self.warning_until is None):
            self.next_bonus += BONUS_INTERVAL
            self.warning_until = self.elapsed + WARNING_SECONDS

    def advance(self, dt):
        if self.reason:
            return
        self.elapsed += dt
        if self.mode == "Tutorial":
            return
        if self.mode == "Time Trial" and self.elapsed >= TRIAL_SECONDS:
            self.elapsed = TRIAL_SECONDS
            self.reason = "Time up"
            return
        self.check_bonus()
        moving = self.fruits[:]  # Newly launched fruit start moving next frame.
        if self.warning_until is not None and self.elapsed >= self.warning_until:
            self.warning_until = None
            self.bonus_live = True
            self.fruits.append(Fruit("Eggplant", random.uniform(230, 730),
                                     HEIGHT+44, random.uniform(-55, 55), -760, 33))
            self.next_spawn = self.elapsed + 0.6
        elif self.elapsed >= self.next_spawn:
            bombs = self.mode in ("Endless Royal", "Training", "Strategy") and self.elapsed >= 7
            kind = "Bomb" if bombs and random.random() < 0.13 else random.choice(tuple(TYPES) if self.mode == "Strategy" else REGULAR)
            self.fruits.append(
                Fruit(
                    kind,
                    random.uniform(85, WIDTH - 85),
                    HEIGHT + 28,
                    random.uniform(-95, 95),
                    random.uniform(-755, -690),
                )
            )
            self.next_spawn = self.elapsed + (
                1.0 if self.mode == "Training" else max(0.38, 0.96 - self.elapsed * 0.004 - self.pace * 0.027)
            )
        for fruit in moving:
            # Integrate constant gravity over the frame interval.
            fruit.x += fruit.vx * dt
            fruit.y += (fruit.vy + 390 * dt) * dt
            fruit.vy += 780 * dt
            if fruit.x < fruit.radius or fruit.x > WIDTH - fruit.radius:
                fruit.x = max(fruit.radius, min(WIDTH - fruit.radius, fruit.x))
                fruit.vx *= -1
            if fruit.y > HEIGHT + fruit.radius and fruit.vy > 0:
                self.fruits.remove(fruit)
                if fruit.kind == "Eggplant":
                    self.bonus_live = False
                elif fruit.kind != "Bomb":
                    self.misses += 1
                    self.pace = max(0, self.pace - 3)
                if self.mode in ("Endless Royal", "Strategy") and self.misses == 5:
                    self.reason = "Five fruit missed"
                    break
