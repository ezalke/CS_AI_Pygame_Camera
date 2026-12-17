"""Local fingertip tracking. Keep camera access and inference off the game loop."""

from collections import deque
from pathlib import Path
from threading import Thread, Event
import os
import sys
import time


def closed_fist(hand):
    """A folded fingertip sits closer to the wrist than its middle joint."""
    def distance(index):
        return (hand[index].x - hand[0].x)**2 + (hand[index].y - hand[0].y)**2

    # A straight index pointing towards the lens can look folded in 2D.
    # Compare its two segments in 3D before interpreting a closed hand.
    def segment(a, b):
        return tuple(getattr(hand[b], axis, 0) - getattr(hand[a], axis, 0)
                     for axis in ("x", "y", "z"))

    upper, lower = segment(5, 6), segment(6, 8)
    dot = sum(a*b for a, b in zip(upper, lower))
    lengths_squared = sum(a*a for a in upper) * sum(b*b for b in lower)
    if dot > 0 and dot*dot > 0.5 * lengths_squared:
        return False

    return all(distance(tip) < distance(tip - 2) for tip in (8, 12, 16, 20))


def gesture(hands):
    """Allow a clipped outer palm while keeping the fingertip in view."""
    if not hands:
        return None, False
    hand = hands[0]
    def visible(i):
        return 0 <= hand[i].x <= 1 and 0 <= hand[i].y <= 1

    # The other fingers can leave view even when the index is fully visible.
    if not visible(8) or not (visible(5) or visible(6)):
        return None, False
    return (hand[8].x, hand[8].y), closed_fist(hand)


def camera_indices(selection=None):
    if selection == "Auto":
        return (1, 0) if sys.platform == "darwin" else (0, 1)
    if selection is not None:
        return (int(selection),)
    override = os.environ.get("SPEED_SLICER_CAMERA", "").strip()
    if override.isdecimal() and len(override) <= 3:
        return (int(override),)
    return (1, 0) if sys.platform == "darwin" else (0, 1)


def open_camera(cv2, stop, selection=None):
    for index in camera_indices(selection):
        if stop.is_set():
            return None
        device = None
        ready = False
        try:
            device = cv2.VideoCapture(index)
            if not device.isOpened():
                continue
            device.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            device.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            device.set(cv2.CAP_PROP_FPS, 30)
            device.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            for _ in range(3):
                if stop.is_set():
                    return None
                ok, frame = device.read()
                if ok and frame is not None and frame.size:
                    ready = True
                    return device
        except cv2.error as error:
            print(error)
        finally:
            if device is not None and not ready:
                device.release()
    raise OSError("Camera unavailable. Check permissions and close other camera apps.")


class Tracker:
    def __init__(self, selection=None):
        self.selection = selection
        self.stop = Event()
        self.preview_enabled = True
        self.sample = None
        self.error = None
        self.worker = Thread(target=self.capture, daemon=True)
        self.worker.start()

    def close(self):
        self.stop.set()
        self.worker.join(timeout=0.35)
        self.sample = None

    def capture(self):
        camera = None
        try:
            import cv2
            import mediapipe as mp

            vision = mp.tasks.vision
            model = Path(__file__).with_name("hand_landmarker.task")
            options = vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_buffer=model.read_bytes()),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=1,
            )
            if self.stop.is_set():
                return
            with vision.HandLandmarker.create_from_options(options) as detector:
                if self.stop.is_set():
                    return
                camera = open_camera(cv2, self.stop, self.selection)
                if camera is None:
                    return
                timestamp = 0
                stroke = 0
                previous_kind = None
                path = deque(maxlen=4)
                while not self.stop.is_set():
                    ok, frame = camera.read()
                    if not ok:
                        raise OSError("Camera disconnected. Reconnect it and retry.")
                    now = time.monotonic()
                    h, w = frame.shape[:2]
                    if w > 480:
                        frame = cv2.resize(frame, (480, round(h * 480 / w)))
                    rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    timestamp = max(timestamp + 1, int(now * 1000))
                    result = detector.detect_for_video(image, timestamp)
                    point, fist = gesture(result.hand_landmarks)
                    kind = "lost" if point is None else "fist" if fist else "point"
                    # Keep transitions even if the game skips a camera frame.
                    if kind != previous_kind:
                        stroke += 1
                        previous_kind = kind
                        path.clear()
                    if kind == "point" and not self.preview_enabled:
                        # Keep turns between render frames, never camera images.
                        path.append((now, point))
                    preview = None
                    if self.preview_enabled:
                        preview = cv2.resize(rgb, (320, 240)).tobytes()
                    self.sample = (now, stroke, point, preview, fist, tuple(path))
        except ImportError as error:
            print(error)
            self.error = "Install the camera packages from requirements.txt and restart."
        except OSError as error:
            self.error = ("Check the bundled hand model." if isinstance(error, FileNotFoundError)
                          else str(error))
        except Exception as error:
            print(error)
            self.error = "Tracking failed. Check the model file and camera permissions."
        finally:
            if camera is not None:
                camera.release()
