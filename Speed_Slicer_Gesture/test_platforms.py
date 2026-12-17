"""Check platform defaults and camera fallback without using real hardware."""
import os
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, call, patch

import camera
import Speed_Slicer as launcher


@patch.dict(os.environ, {"SPEED_SLICER_CAMERA": ""})
class PlatformTests(TestCase):
    def test_native_interpreter(self):
        relative = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        self.assertEqual(launcher.PYTHON, launcher.ENV / relative)

    def test_preferences(self):
        with patch.object(camera.sys, "platform", "darwin"):
            self.assertEqual(camera.camera_indices(), (1, 0))
        with patch.object(camera.sys, "platform", "win32"):
            self.assertEqual(camera.camera_indices(), (0, 1))
        os.environ["SPEED_SLICER_CAMERA"] = "2"
        self.assertEqual(camera.camera_indices(), (2,))

    def test_no_frames(self):
        cv = Mock(error=RuntimeError)
        first, second = Mock(), Mock()
        first.read.return_value = False, None
        second.read.return_value = True, Mock(size=10)
        cv.VideoCapture.side_effect = [first, second]
        with patch.object(camera.sys, "platform", "win32"):
            self.assertIs(camera.open_camera(cv, Event()), second)
        self.assertEqual(cv.VideoCapture.call_args_list, [call(0), call(1)])
        first.release.assert_called_once()
        second.release.assert_not_called()

    def test_no_device(self):
        cv = Mock(error=RuntimeError)
        cv.VideoCapture.return_value.isOpened.return_value = False
        with self.assertRaisesRegex(OSError, "Camera unavailable"):
            camera.open_camera(cv, Event())
        self.assertEqual(cv.VideoCapture.return_value.release.call_count, 2)
