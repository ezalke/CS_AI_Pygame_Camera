# Speed Slicer launchers

Clone or extract the whole repository into a writable folder. Keep this directory next to Speed_Slicer_Gesture. These small launchers run the checked-out game using Python 3.12. The first run needs internet to set up the local environment and can take a few minutes.

- Windows x64 users can double-click SpeedSlicer.exe. It opens Play_Windows.cmd, which needs Python on PATH. WindowsLauncher.c contains the launcher source.
- Apple silicon Mac users can open SpeedSlicer.app. It runs Speed_Slicer.py. If macOS blocks the unsigned app, run python3.12 Speed_Slicer.py in the Speed_Slicer_Gesture folder instead.

Choose Settings → Webcam → Save, then Tutorial to check the camera. Allow camera access when prompted. Try camera 1 if a Surface shows the rear camera. Mouse mode also works without a camera.

These launchers use the repository's existing scores.db. Standalone distributions have separate saves.
