"""Unit tests for virtual_cam.py (mock DLL), install_camera.py (dry-run),
and build_softcam.py (dry-run).
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build_softcam  # noqa: E402
import install_camera  # noqa: E402
import virtual_cam  # noqa: E402


def _load_globals_module():
    spec = importlib.util.spec_from_file_location(
        "dlc_globals", ROOT / "modules" / "globals.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _MockFunc:
    def __init__(self, impl):
        self._impl = impl
        self.argtypes = None
        self.restype = None

    def __call__(self, *args, **kwargs):
        return self._impl(*args, **kwargs)


class _MockSoftcamDLL:
    def __init__(self, return_null: bool = False):
        self.created_args = []
        self.sent_frames = 0
        self.deleted_handles = []
        self.return_null = return_null

        self.scCreateCamera = _MockFunc(self._create)
        self.scSendFrame = _MockFunc(self._send)
        self.scDeleteCamera = _MockFunc(self._delete)
        self.scIsConnected = _MockFunc(lambda _h: True)

    def _create(self, width, height, framerate):
        self.created_args.append((width, height, framerate.value))
        return None if self.return_null else 0x12345678

    def _send(self, _handle, _ptr):
        self.sent_frames += 1

    def _delete(self, handle):
        self.deleted_handles.append(handle)


class VirtualCamTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.fake_dll_path = Path(self._tmp.name) / "softcam.dll"
        self.fake_dll_path.write_bytes(b"MZ_FAKE_DLL")

    def test_missing_dll_returns_false_with_clear_error(self):
        missing = Path(self._tmp.name) / "missing_softcam.dll"
        cam = virtual_cam.VirtualCamera(dll_path=missing)
        self.assertFalse(cam.start(1280, 720, 30))
        self.assertFalse(cam.is_running)
        self.assertIsNotNone(cam.last_error)
        self.assertIn("tidak ditemukan", cam.last_error)

    def test_null_handle_returns_false_without_crash(self):
        mock_dll = _MockSoftcamDLL(return_null=True)
        cam = virtual_cam.VirtualCamera(
            dll_path=self.fake_dll_path,
            dll_loader=lambda _p: mock_dll,
        )
        self.assertFalse(cam.start(1280, 720, 30))
        self.assertFalse(cam.is_running)
        self.assertIn("NULL", cam.last_error or "")

    def test_start_send_resize_and_stop_with_mock_dll(self):
        mock_dll = _MockSoftcamDLL()
        cam = virtual_cam.VirtualCamera(
            dll_path=self.fake_dll_path,
            dll_loader=lambda _p: mock_dll,
        )
        self.assertTrue(cam.start(1280, 720, 30))
        self.assertTrue(cam.is_running)
        self.assertEqual(mock_dll.created_args, [(1280, 720, 0.0)])

        # Invalid frame should be rejected gracefully
        self.assertFalse(cam.send_frame(np.zeros((10, 10), dtype=np.uint8)))

        # Mismatched resolution (640x480) should resize & deliver cleanly
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        t0 = time.perf_counter()
        for _ in range(20):
            self.assertTrue(cam.send_frame(frame))
            time.sleep(0.005)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms / 20.0, 25.0)

        # Allow sender thread to flush at least one frame
        deadline = time.time() + 1.0
        while mock_dll.sent_frames == 0 and time.time() < deadline:
            time.sleep(0.01)

        self.assertGreaterEqual(mock_dll.sent_frames, 1)
        cam.stop()
        self.assertFalse(cam.is_running)
        self.assertEqual(mock_dll.deleted_handles, [0x12345678])

    def test_globals_default_virtual_camera_off(self):
        globals_mod = _load_globals_module()
        self.assertFalse(globals_mod.virtual_camera)
        self.assertEqual(globals_mod.virtual_camera_resolution, (1280, 720))
        self.assertEqual(globals_mod.virtual_camera_fps, 30)


class InstallerDryRunTests(unittest.TestCase):
    def test_install_dry_run_succeeds(self):
        rc = install_camera.main(["--dry-run", "--no-gui"])
        self.assertEqual(rc, 0)

    def test_uninstall_dry_run_succeeds(self):
        rc = install_camera.main(["--uninstall", "--dry-run", "--no-gui"])
        self.assertEqual(rc, 0)

    def test_install_dry_run_with_explicit_dll(self):
        with tempfile.TemporaryDirectory() as tmp:
            dll = Path(tmp) / "softcam.dll"
            dll.write_bytes(b"MZ")
            ok, msg = install_camera.install_camera(
                app_dir=Path(tmp),
                dll_source=str(dll),
                dry_run=True,
                gui=False,
            )
            self.assertTrue(ok)
            self.assertIn("regsvr32", msg)

    def test_build_softcam_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "build_softcam.py"), "--dry-run"],
            capture_output=True,
            text=True,
            env={**os.environ},
        )
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
