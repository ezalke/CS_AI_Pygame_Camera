"""Speed Slicer desktop development prototype for the OCR H446 NEA."""
import hashlib
import hmac
import math
import random
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
import tkinter as tk
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox, ttk

WIDTH, HEIGHT = 960, 540
CAPACITY = 12
CAPACITIES = (6, 9, CAPACITY, 15, 18, 21, 24)
TRACKS = {"Mute": None, "Electric Rock": "electric_rock.wav",
          "Indie": "indie.wav", "Synthwave": "synthwave.wav"}
COMBO_WINDOW = 1.0
TRIAL_SECONDS = 60
MODES = ("Endless Royal", "Time Trial", "Training", "Tutorial")
TYPES = {"Apple": "#fb7185", "Mango": "#fbbf24", "Kiwi": "#a3e635"}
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
                self.db.execute(f"ALTER TABLE runs ADD COLUMN capacity INTEGER NOT NULL DEFAULT {CAPACITY}")

    def preferences(self, name):
        row = self.db.execute("SELECT capacity, music FROM preferences WHERE name = ?", (name,)).fetchone()
        return row or (CAPACITY, "Mute")

    def set_preferences(self, name, capacity, music):
        if capacity not in CAPACITIES or music not in TRACKS:
            raise ValueError("Invalid game settings")
        with self.db:
            self.db.execute("""
                INSERT INTO preferences VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET capacity = excluded.capacity, music = excluded.music
            """, (name, capacity, music))

    def register(self, name, password):
        errors = []
        if not 3 <= len(name) <= 20:
            errors.append("Use 3–20 characters for your username.")
        if not all(c.isalnum() or c == "_" for c in name):
            errors.append("Use only letters, numbers or underscores.")
        if (len(password) < 8 or not any(c.isupper() for c in password)
                or not any(c.islower() for c in password)
                or not any(c.isdigit() for c in password)):
            errors.append("Use 8+ password characters with uppercase, lowercase and a number.")
        if errors:
            return "\n".join(errors)
        salt = secrets.token_bytes(16)
        try:
            with self.db:
                self.db.execute("INSERT INTO users VALUES (?, ?, ?)",
                                (name, salt, password_hash(password, salt)))
        except sqlite3.IntegrityError:
            return "That username is already taken."
        return None

    def login(self, name, password):
        row = self.db.execute("SELECT salt, hash FROM users WHERE name = ?", (name,)).fetchone()
        return bool(row and hmac.compare_digest(row[1], password_hash(password, row[0])))

    def save(self, name, run):
        with self.db:
            self.db.execute("INSERT INTO runs(name, mode, score, combo, duration, capacity) VALUES (?, ?, ?, ?, ?, ?)",
                            (name, run.mode, run.score, run.best_combo, run.elapsed, run.capacity))
            self.db.execute("DELETE FROM collections WHERE name = ? AND mode = ?", (name, run.mode))
            self.db.executemany("INSERT INTO collections VALUES (?, ?, ?, ?)",
                                [(name, run.mode, fruit, count)
                                 for fruit, count in run.items.items() if count])

    def collection(self, name, mode):
        return dict(self.db.execute("SELECT fruit, quantity FROM collections WHERE name = ? AND mode = ?",
                                    (name, mode)))

    def leaderboard(self, mode, capacity=CAPACITY):
        return self.db.execute("""SELECT name, MAX(score) AS best FROM runs
            WHERE mode = ? AND (mode != 'Endless Royal' OR capacity = ?)
            GROUP BY name ORDER BY best DESC, name ASC LIMIT 10""", (mode, capacity)).fetchall()

    def best(self, name, mode, capacity=CAPACITY):
        return self.db.execute("""SELECT COALESCE(MAX(score), 0) FROM runs
            WHERE name = ? AND mode = ? AND (mode != 'Endless Royal' OR capacity = ?)""",
                               (name, mode, capacity)).fetchone()[0]


class Music:
    """Loop bundled WAV files through the desktop's audio player."""
    def __init__(self, root):
        self.root = root
        self.current = "Mute"
        self.process = None
        self.job = None

    def stop(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        if self.current != "Mute" and sys.platform == "win32":
            import winsound
            winsound.PlaySound(None, 0)
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
            self.process.wait()
            self.process = None
        self.current = "Mute"

    def play(self, track):
        if track == self.current:
            return
        self.stop()
        if track == "Mute":
            return
        path = Path(__file__).resolve().parent / "music" / TRACKS[track]
        if not path.is_file():
            raise OSError("Extract the music folder next to Speed_Slicer.py.")
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC |
                               winsound.SND_LOOP | winsound.SND_NODEFAULT)
        else:
            if sys.platform == "darwin":
                command = ["/usr/bin/afplay", str(path)]
            elif shutil.which("ffplay"):
                command = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", str(path)]
            else:
                raise OSError("Install ffplay to enable music on Linux.")
            self.launch(command)
        self.current = track

    def launch(self, command):
        self.process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.job = self.root.after(150, lambda: self.check_player(command))

    def check_player(self, command):
        self.job = None
        status = self.process.poll()
        if status is None:
            self.job = self.root.after(150, lambda: self.check_player(command))
        elif status == 0:
            try:
                self.launch(command)
            except OSError:
                self.player_error()
        else:
            self.player_error()

    def player_error(self):
        self.stop()
        messagebox.showwarning("Music unavailable", "Check that your audio output is available.",
                               parent=self.root)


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
        self.capacity = CAPACITY if mode == "Tutorial" else capacity
        self.fruits = []
        self.items = Counter()
        self.score = self.misses = self.combo = self.best_combo = 0
        self.elapsed = 0.0
        self.next_spawn = 0.25
        self.last_slice = None
        self.reason = None
        self.lesson = 0
        if mode == "Tutorial":
            self.setup_lesson()

    def setup_lesson(self):
        self.fruits = [Fruit(kind, x, 275) for kind, x in (
            [("Apple", 480)] if self.lesson == 0 else
            [("Mango", 340), ("Mango", 480), ("Mango", 620)]
        )]

    def release(self):
        self.combo = 0
        self.last_slice = None

    def slice(self, start, end):
        if self.reason or start == end:
            return []
        hits = []
        for fruit in self.fruits:
            contact = hit_position(start, end, fruit.x, fruit.y, fruit.radius)
            if contact is not None:
                hits.append((contact, fruit))
        effects = []
        for _, fruit in sorted(hits, key=lambda hit: hit[0]):
            self.fruits.remove(fruit)
            if fruit.kind == "Bomb":
                if self.mode == "Endless Royal":
                    self.reason = "Bomb sliced"
                    break
                continue
            if self.last_slice is None or self.elapsed - self.last_slice > COMBO_WINDOW:
                self.combo = 0
            self.combo += 1
            self.last_slice = self.elapsed
            self.best_combo = max(self.best_combo, self.combo)
            self.score += self.combo
            effects.append((fruit, self.combo))
            if self.items.total() < self.capacity:
                self.items[fruit.kind] += 1
            if self.mode == "Endless Royal" and self.items.total() == self.capacity:
                self.reason = "Collection full"
                break
        if self.mode == "Tutorial" and not self.fruits:
            if self.lesson == 0:
                self.lesson = 1
                self.release()
                self.setup_lesson()
            elif self.lesson == 1 and self.combo >= 3:
                self.lesson = 2
            elif self.lesson == 1:
                self.items["Mango"] = 0
                self.release()
                self.setup_lesson()
        return effects

    def merge(self, fruit):
        if self.reason or self.items[fruit] < 3:
            return False
        self.items[fruit] -= 3
        self.items["Upgraded " + fruit] += 1
        if self.mode == "Tutorial" and self.lesson == 2 and fruit == "Mango":
            self.reason = "Tutorial complete"
        return True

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
        if self.elapsed >= self.next_spawn:
            bombs = self.mode in ("Endless Royal", "Training") and self.elapsed >= 7
            kind = "Bomb" if bombs and random.random() < 0.13 else random.choice(tuple(TYPES))
            self.fruits.append(Fruit(kind, random.uniform(85, WIDTH - 85), HEIGHT + 28,
                                     random.uniform(-95, 95), random.uniform(-755, -690)))
            self.next_spawn = self.elapsed + (1.0 if self.mode == "Training" else
                                              max(0.38, 0.92 - self.elapsed * 0.009))
        for fruit in self.fruits[:]:
            # Integrate constant gravity over the frame interval.
            fruit.x += fruit.vx * dt
            fruit.y += (fruit.vy + 390 * dt) * dt
            fruit.vy += 780 * dt
            if fruit.x < fruit.radius or fruit.x > WIDTH - fruit.radius:
                fruit.x = max(fruit.radius, min(WIDTH - fruit.radius, fruit.x))
                fruit.vx *= -1
            if fruit.y > HEIGHT + fruit.radius and fruit.vy > 0:
                self.fruits.remove(fruit)
                self.misses += fruit.kind != "Bomb"
                if self.mode == "Endless Royal" and self.misses == 5:
                    self.reason = "Five fruit missed"
                    break


class Game:
    def __init__(self, root, path=None):
        self.root = root
        self.store = Store(path or Path(__file__).with_name("scores.db"))
        self.user = None
        self.music = Music(root)
        self.capacity = CAPACITY
        self.music_preference = "Mute"
        self.run = None
        self.screen = self.menu
        self.job = None
        self.previous = None
        self.paused = False
        root.title("Speed Slicer")
        root.geometry("960x620")
        root.minsize(720, 485)
        root.configure(bg=BG)
        self.bar = tk.Frame(root, bg=PANEL)
        self.bar.pack(fill="x")
        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        root.bind("<Escape>", self.escape)
        for index, fruit in enumerate(TYPES, 1):
            root.bind(str(index), lambda event, fruit=fruit: self.merge(fruit))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.scale, self.left, self.top = 1, 0, 0
        self.menu()

    def resize(self, event):
        self.scale = min(event.width / WIDTH, event.height / HEIGHT)
        self.left = (event.width - WIDTH * self.scale) / 2
        self.top = (event.height - HEIGHT * self.scale) / 2
        if self.run and not self.run.reason:
            self.release()
            self.draw_run()
        elif self.screen == self.results:
            self.draw_results()
        elif self.screen == self.draw_board:
            self.draw_board()
        else:
            self.draw_menu()

    def transform(self, x, y):
        return self.left + x * self.scale, self.top + y * self.scale

    def point(self, event):
        return (event.x - self.left) / self.scale, (event.y - self.top) / self.scale

    def label(self, x, y, value, size=20, colour=INK, anchor="center", tag="dynamic"):
        self.canvas.create_text(*self.transform(x, y), text=value, fill=colour, anchor=anchor,
                                width=max(1, int(900 * self.scale)), tags=tag,
                                font=("Arial", max(8, round(size * self.scale)), "bold"))

    def shape(self, method, points, **options):
        coords = [value for x, y in points for value in self.transform(x, y)]
        return getattr(self.canvas, method)(*coords, **options)

    def box(self, x1, y1, x2, y2, colour, tag="dynamic"):
        self.shape("create_rectangle", [(x1, y1), (x2, y2)], fill=colour, outline="", tags=tag)

    def oval(self, x, y, radius, colour, tag="dynamic"):
        self.shape("create_oval", [(x-radius, y-radius), (x+radius, y+radius)],
                   fill=colour, outline="", tags=tag)

    def buttons(self, options):
        for child in self.bar.winfo_children():
            child.destroy()
        widgets = []
        for title, action in options:
            button = tk.Button(self.bar, text=title, command=action, bg=INK, fg=BG,
                               activebackground=ACCENT, activeforeground=BG, padx=8, pady=6,
                               font=("Arial", 11, "bold"), relief="flat")
            button.pack(side="left", padx=3, pady=8)
            widgets.append(button)
        return widgets

    def auth(self, register):
        dialog = tk.Toplevel(self.root, bg=PANEL)
        dialog.title("Create account" if register else "Log in")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.grab_set()
        name, password, error = tk.StringVar(), tk.StringVar(), tk.StringVar()
        if register:
            tk.Label(dialog, bg=PANEL, fg=MUTED, justify="left", padx=20, pady=12,
                     text="Username: 3–20 letters, numbers or underscores.\n"
                          "Password: 8+ characters, uppercase, lowercase and a number.").pack()
        for title, variable, mask in (("Username", name, ""), ("Password", password, "*")):
            tk.Label(dialog, text=title, bg=PANEL, fg=INK).pack(pady=(10, 2))
            entry = tk.Entry(dialog, textvariable=variable, show=mask, width=29, font=("Arial", 13))
            entry.pack(padx=28)
            if title == "Username":
                entry.focus_set()

        def submit(event=None):
            try:
                if register:
                    issue = self.store.register(name.get(), password.get())
                elif self.store.login(name.get(), password.get()):
                    issue = None
                else:
                    issue = "Incorrect username or password."
            except sqlite3.Error:
                issue = "The local database is unavailable. Try again."
            if issue:
                error.set(issue)
                return
            self.user = name.get()
            self.capacity, self.music_preference = self.store.preferences(self.user)
            dialog.destroy()
            self.apply_music()
            self.menu()

        tk.Label(dialog, textvariable=error, bg=PANEL, fg="#fda4af", wraplength=340,
                 pady=8).pack()
        tk.Button(dialog, text="Create account" if register else "Log in", command=submit,
                  padx=14, pady=5).pack(pady=(0, 14))
        dialog.bind("<Return>", submit)
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def stop_timer(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None

    def menu(self):
        self.stop_timer()
        self.run = None
        self.screen = self.menu
        if self.user:
            self.buttons([(mode, lambda mode=mode: self.start(mode)) for mode in MODES] +
                         [("Leaderboard", lambda: self.board(MODES[0])),
                          ("Settings", self.settings), ("Log out", self.logout)])
            self.personal_bests = [self.store.best(self.user, mode, self.capacity) for mode in MODES[:2]]
        else:
            self.buttons([("Log in", lambda: self.auth(False)), ("Register", lambda: self.auth(True))])
        self.draw_menu()

    def apply_music(self):
        try:
            self.music.play(self.music_preference)
        except (OSError, RuntimeError) as error:
            messagebox.showwarning("Music unavailable", str(error), parent=self.root)

    def settings(self):
        if self.run and not self.run.reason and not self.paused:
            self.pause()
        dialog = tk.Toplevel(self.root)
        dialog.title("Speed Slicer settings")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=22)
        panel.grid()
        capacity = tk.IntVar(dialog, value=self.capacity)
        track = tk.StringVar(dialog, value=self.music_preference)
        ttk.Label(panel, text="Storage capacity").grid(row=0, column=0, sticky="w")
        ttk.Combobox(panel, textvariable=capacity, values=CAPACITIES,
                     state="readonly", width=17).grid(row=0, column=1, padx=(12, 0))
        ttk.Label(panel, text="Capacity applies to the next run. Tutorial uses 12 slots.").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 18))
        ttk.Label(panel, text="Background music").grid(row=2, column=0, sticky="w")
        ttk.Combobox(panel, textvariable=track, values=tuple(TRACKS),
                     state="readonly", width=17).grid(row=2, column=1, padx=(12, 0))

        def save():
            try:
                self.store.set_preferences(self.user, capacity.get(), track.get())
            except sqlite3.Error:
                messagebox.showerror("Settings", "Could not save your settings.", parent=dialog)
                return
            self.capacity, self.music_preference = capacity.get(), track.get()
            dialog.destroy()
            self.apply_music()
            if self.run is None:
                self.menu()

        ttk.Button(panel, text="Cancel", command=dialog.destroy).grid(row=3, column=0, pady=(18, 0))
        ttk.Button(panel, text="Save", command=save).grid(row=3, column=1, pady=(18, 0))
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()

    def logout(self):
        self.music.stop()
        self.user = None
        self.menu()

    def draw_menu(self):
        self.canvas.delete("all")
        for x, y, kind in [(150, 137, "Kiwi"), (776, 113, "Mango"), (810, 206, "Apple")]:
            self.draw_fruit(Fruit(kind, x, y, radius=34))
        self.label(480, 139, "SPEED SLICER", 48)
        self.label(480, 202, "Drag to slice. Merge to make room.", 18, ACCENT)
        if not self.user:
            self.label(480, 310, "Log in or create a local player account to start.", 17, MUTED)
            return
        self.label(480, 256, "Welcome, " + self.user, 19)
        cards = [("Endless Royal", "Five misses, a bomb or full storage ends the run.",
                  f"Personal best  {self.personal_bests[0]}  ·  {self.capacity} slots"),
                 ("Time Trial", "Score as much as you can in 60 seconds.",
                  f"Personal best  {self.personal_bests[1]}"),
                 ("Training", "Practise at a steady pace without losing.", ""),
                 ("Tutorial", "Learn slicing, combos and merging.", "")]
        for index, (mode, detail, best) in enumerate(cards):
            x, y = 54 + index % 2 * 436, 292 + index // 2 * 110
            self.box(x, y, x + 416, y + 94, PANEL)
            self.label(x + 16, y + 20, mode, 17, ACCENT, "w")
            self.label(x + 16, y + 47, detail, 12, INK, "w")
            if best:
                self.label(x + 16, y + 72, best, 11, MUTED, "w")

    def board(self, mode):
        self.screen = self.draw_board
        self.board_mode = mode
        self.rows = self.store.leaderboard(mode, self.capacity)
        self.saved_collection = self.store.collection(self.user, mode)
        self.buttons([("Menu", self.menu)] +
                     [(name, lambda name=name: self.board(name)) for name in MODES[:2]])
        self.draw_board()

    def draw_board(self):
        self.canvas.delete("all")
        slots = f" · {self.capacity} slots" if self.board_mode == "Endless Royal" else ""
        self.label(480, 43, self.board_mode + " leaderboard" + slots, 27)
        if not self.rows:
            self.label(480, 139, "No completed runs yet.", 18, MUTED)
        for index, (name, score) in enumerate(self.rows, 1):
            y = 65 + index * 35
            self.box(126, y - 14, 834, y + 15, PANEL)
            self.label(146, y, f"{index:02d}   {name}", 15, ACCENT if name == self.user else INK, "w")
            self.label(810, y, str(score), 15, INK, "e")
        self.label(480, 467, "Your collection · last completed run", 16)
        contents = "   /   ".join(f"{kind}: {count}" for kind, count in self.saved_collection.items())
        self.label(480, 503, contents or "Empty", 13, MUTED)

    def start(self, mode):
        self.stop_timer()
        self.canvas.delete("all")
        self.run = Run(mode, self.capacity)
        self.paused = False
        self.previous = None
        self.trail = []
        self.effects = []
        self.merge_notice = None
        self.last_frame = time.monotonic()
        self.hud_state = None
        self.merge_buttons = self.buttons(
            [("Menu", self.leave), ("Pause", self.toggle_pause)] +
            [(f"{index}  Merge {fruit}", lambda fruit=fruit: self.merge(fruit))
             for index, fruit in enumerate(TYPES, 1)] + [("Settings", self.settings)]
        )
        self.frame()

    def frame(self):
        self.job = None
        if self.paused or self.run is None:
            return
        now = time.monotonic()
        dt = now - self.last_frame
        self.last_frame = now
        self.run.advance(dt)
        if self.run.reason:
            self.results()
            return
        self.draw_run()
        self.job = self.root.after(16, self.frame)

    def escape(self, event):
        if self.run and not self.run.reason:
            self.toggle_pause()
        elif self.user:
            self.menu()

    def pause(self):
        self.stop_timer()
        self.release()
        self.paused = True
        self.merge_buttons[1].configure(text="Resume")
        self.draw_run()

    def toggle_pause(self):
        if self.paused:
            self.paused = False
            self.merge_buttons[1].configure(text="Pause")
            self.last_frame = time.monotonic()
            self.frame()
        else:
            self.pause()

    def leave(self):
        self.confirm_leave(self.menu)

    def close(self):
        self.confirm_leave(self.destroy)

    def confirm_leave(self, action):
        if self.run and not self.run.reason:
            was_paused = self.paused
            self.pause()
            discard = messagebox.askyesno("Leave run?", "Leave this run and discard its progress?",
                                         parent=self.root)
            if not discard:
                if not was_paused:
                    self.toggle_pause()
                return
        action()

    def destroy(self):
        self.stop_timer()
        self.music.stop()
        self.store.db.close()
        self.root.destroy()

    def press(self, event):
        if self.run and not self.run.reason and not self.paused:
            self.previous = self.point(event)
            self.trail = [(self.run.elapsed, self.previous)]

    def release(self, event=None):
        self.previous = None
        if self.run:
            self.run.release()

    def drag(self, event):
        if self.previous is None or self.paused or self.run.reason:
            return
        point = self.point(event)
        if len(self.trail) >= 24:
            self.trail.pop(0)
        if not self.trail or self.trail[-1][0] < self.run.elapsed - 0.12:
            self.trail = [(self.run.elapsed, self.previous)]
        self.trail.append((self.run.elapsed, point))
        for fruit, points in self.run.slice(self.previous, point):
            self.effects.append((self.run.elapsed, fruit, points))
        self.previous = point
        if self.run.reason:
            self.results()

    def merge(self, fruit):
        if not self.run or self.paused or not self.run.merge(fruit):
            return
        self.merge_notice = (self.run.elapsed, f"Upgraded {fruit} · 2 slots freed")
        if self.run.reason:
            self.results()

    def draw_fruit(self, fruit):
        x, y, r = fruit.x, fruit.y, fruit.radius
        if fruit.kind == "Bomb":
            self.shape("create_polygon", [(x, y-r-6), (x+r+6, y), (x, y+r+6), (x-r-6, y)],
                       fill="#c53655", outline="#ff99a7", width=2, tags="dynamic")
            self.label(x, y, "!", 23)
            return
        self.oval(x + 3, y + 5, r, "#070e19")
        self.oval(x, y, r, TYPES[fruit.kind])
        self.oval(x - r * 0.38, y - r * 0.38, r * 0.18, "#ffefd0")
        self.shape("create_oval", [(x, y-r-6), (x+r*.7, y-r+5)], fill=ACCENT,
                   outline="", tags="dynamic")
        self.label(x, y + 3, fruit.kind[0], 14, BG)

    def draw_effects(self):
        now = self.run.elapsed
        self.trail = [(t, point) for t, point in self.trail if now - t < 0.13]
        points = [point for _, point in self.trail]
        if len(points) >= 2:
            for colour, width in (("#387c81", 8), (ACCENT, 3)):
                self.shape("create_line", points, fill=colour, width=max(1, width*self.scale),
                           capstyle="round", joinstyle="round", tags="dynamic")
        self.effects = [effect for effect in self.effects if now - effect[0] < 0.42]
        for started, fruit, points in self.effects:
            age = now - started
            x, y = fruit.x, fruit.y - 28 * age
            r = fruit.radius * (1 - age)
            gap = age * 84 + 3
            colour = TYPES[fruit.kind]
            for side, angle in ((-1, 90), (1, -90)):
                cx = x + side * gap
                self.shape("create_arc", [(cx-r, y-r), (cx+r, y+r)], start=angle, extent=180,
                           fill=colour, outline="", tags="dynamic")
            self.label(x, y - 35 - age * 44, f"+{points}", 16, INK)

    def draw_run(self):
        run = self.run
        self.canvas.delete("dynamic")
        for fruit in run.fruits:
            self.draw_fruit(fruit)
        self.draw_effects()
        self.box(12, 10, 948, 82, PANEL)
        combo = run.combo if run.last_slice is not None and run.elapsed-run.last_slice <= COMBO_WINDOW else 0
        status = (f"Time {math.ceil(TRIAL_SECONDS - run.elapsed)}s" if run.mode == "Time Trial"
                  else f"Misses {run.misses}" + ("/5" if run.mode == "Endless Royal" else ""))
        for x, name in [(33, run.mode), (261, f"Score {run.score}"),
                        (474, f"Combo ×{combo}"), (735, status)]:
            self.label(x, 30, name, 17, ACCENT if x == 474 else INK, "w")
        storage = "   ".join(f"{kind} {run.items[kind]} (+{run.items['Upgraded ' + kind]})" for kind in TYPES)
        self.label(33, 61, storage, 13, MUTED, "w")
        self.label(735, 61, f"Storage {run.items.total()}/{run.capacity}", 13,
                   "#fda4af" if run.items.total() >= run.capacity - 2 else MUTED, "w")
        if run.mode == "Tutorial":
            lesson = ["Hold the left mouse button and drag across the apple.",
                      "Cross all three mangoes in one quick drag for +1, +2 and +3.",
                      "Click Merge Mango or press 2 to free two storage slots."][run.lesson]
            self.label(480, 119, lesson, 17, ACCENT)
        if self.merge_notice and run.elapsed - self.merge_notice[0] < 1.2:
            self.label(480, 467, self.merge_notice[1], 17, ACCENT)
        state = tuple(not self.paused and run.items[fruit] >= 3 for fruit in TYPES)
        if state != self.hud_state:
            for button, enabled in zip(self.merge_buttons[2:5], state):
                button.configure(state=tk.NORMAL if enabled else tk.DISABLED)
            self.hud_state = state
        if self.paused:
            self.box(282, 196, 678, 346, PANEL)
            self.label(480, 244, "Paused", 34)
            self.label(480, 301, "Press Esc or select Resume", 16, MUTED)

    def results(self):
        self.stop_timer()
        self.screen = self.results
        self.previous = None
        self.saved = True
        self.best = None
        if self.run.mode in MODES[:2]:
            try:
                self.store.save(self.user, self.run)
            except sqlite3.Error:
                self.saved = False
            if self.saved:
                self.best = self.store.best(self.user, self.run.mode, self.run.capacity)
        options = [("Play again", lambda: self.start(self.run.mode)), ("Menu", self.menu)]
        if not self.saved:
            options.insert(0, ("Retry save", self.results))
        self.buttons(options)
        self.draw_results()

    def draw_results(self):
        self.canvas.delete("all")
        run = self.run
        self.label(480, 111, run.mode, 17, ACCENT)
        self.label(480, 170, run.reason, 39)
        self.box(190, 228, 770, 337, PANEL)
        self.label(298, 263, "SCORE", 12, MUTED)
        self.label(298, 302, str(run.score), 28)
        self.label(480, 263, "BEST COMBO", 12, MUTED)
        self.label(480, 302, f"×{run.best_combo}", 28, ACCENT)
        self.label(660, 263, "TIME PLAYED", 12, MUTED)
        self.label(660, 302, f"{run.elapsed:.1f}s", 28)
        if self.best is not None:
            self.label(480, 382, f"Personal best  {self.best}", 18)
        elif not self.saved:
            self.label(480, 382, "Could not save this run. Select Retry save.", 17, "#fda4af")


if __name__ == "__main__":
    root = tk.Tk()
    Game(root)
    root.mainloop()
