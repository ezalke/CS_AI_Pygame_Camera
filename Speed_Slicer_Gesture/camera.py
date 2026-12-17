"""Local fingertip tracking. Keep camera access and inference off the game loop."""

from pathlib import Path
from threading import Thread, Event
import time


def closed_fist(hand):
    """A folded fingertip sits closer to the wrist than its middle joint."""
    def distance(index):
        return (hand[index].x - hand[0].x)**2 + (hand[index].y - hand[0].y)**2

    return all(distance(tip) < distance(tip - 2) for tip in (8, 12, 16, 20))


class Tracker:
    def __init__(self):
        self.stop = Event()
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
                camera = cv2.VideoCapture(1)
                if not camera.isOpened():
                    raise OSError(
                        "Camera unavailable. Check permissions and close other camera apps."
                    )
                camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                timestamp = 0
                stroke = 0
                while not self.stop.is_set():
                    ok, frame = camera.read()
                    if not ok:
                        raise OSError("Camera disconnected. Reconnect it and retry.")
                    now = time.monotonic()
                    rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    timestamp = max(timestamp + 1, int(now * 1000))
                    result = detector.detect_for_video(image, timestamp)
                    point = None
                    fist = False
                    if result.hand_landmarks:
                        fist = closed_fist(result.hand_landmarks[0])
                        tip = result.hand_landmarks[0][8]
                        point = (tip.x, tip.y)
                    else:
                        # Preserve gaps even when the renderer skips a frame.
                        stroke += 1
                    preview = cv2.resize(rgb, (320, 240)).tobytes()
                    self.sample = (now, stroke, point, preview, fist)
        except ImportError as error:
            print(error)
            self.error = "Install the camera packages from requirements.txt and restart."
        except OSError as error:
            self.error = (
                str(error)
                if camera is not None
                else "Check the bundled hand model and camera packages."
            )
        except Exception as error:
            print(error)
            self.error = "Tracking failed. Check the model file and camera permissions."
        finally:
            if camera is not None:
                camera.release()
