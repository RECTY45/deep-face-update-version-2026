"""ctypes wrapper for tshino/softcam (DirectShow Virtual Camera on Windows).

Public API:
    VirtualCamera(dll_path=None, require_registered=False)
        .start(width=1280, height=720, fps=30) -> bool
        .send_frame(frame_bgr) -> bool
        .stop() -> None
        .is_running -> bool
        .last_error -> Optional[str]
        .stats -> dict

Module-level convenience functions (manage a default VirtualCamera instance):
    start(width=1280, height=720, fps=30) -> bool
    send_frame(frame_bgr) -> bool
    stop() -> None
    is_driver_registered() -> bool
    is_available(dll_path=None) -> tuple[bool, str]
"""

from __future__ import annotations

import ctypes
import os
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover - cv2 is optional in minimal test envs
    cv2 = None  # type: ignore[assignment]

SOFTCAM_CLSID = "{AEF3B972-5FA5-4647-9571-358EB472BC9E}"
SOFTCAM_DEVICE_NAME = "DirectShow Softcam"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30

APP_DIR = Path(__file__).resolve().parent


def _align_multiple_of_4(value: int) -> int:
    """Softcam requires positive dimensions that are multiples of 4."""
    v = max(4, int(value))
    return v - (v % 4)


def default_dll_path() -> Path:
    env_path = os.environ.get("SOFTCAM_DLL_PATH")
    if env_path:
        return Path(env_path)
    return APP_DIR / "softcam.dll"


def is_driver_registered() -> bool:
    """Check Windows Registry to see if Softcam DirectShow filter is registered."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        subkeys = [
            rf"CLSID\{SOFTCAM_CLSID}\InprocServer32",
            rf"SOFTWARE\Classes\CLSID\{SOFTCAM_CLSID}\InprocServer32",
        ]
        for root in (winreg.HKEY_CLASSES_ROOT, winreg.HKEY_LOCAL_MACHINE):
            for subkey in subkeys:
                try:
                    with winreg.OpenKey(root, subkey):
                        return True
                except OSError:
                    continue
    except Exception:
        return False
    return False


def is_available(dll_path: Optional[Path | str] = None) -> Tuple[bool, str]:
    """Return (ready, message) indicating whether Softcam DLL and driver are ready."""
    path = Path(dll_path) if dll_path else default_dll_path()
    if not path.is_file():
        return (
            False,
            f"softcam.dll tidak ditemukan di '{path}'. "
            "Jalankan build_softcam.bat atau tempatkan softcam.dll di folder aplikasi.",
        )
    if sys.platform == "win32" and not is_driver_registered():
        return (
            False,
            "Driver Softcam belum terdaftar di Windows. "
            "Klik tombol 'Install Virtual Camera' atau jalankan install_camera.bat.",
        )
    return True, "Softcam siap digunakan."


class VirtualCamera:
    """Non-blocking ctypes wrapper around Softcam's C Sender API."""

    def __init__(
        self,
        dll_path: Optional[Path | str] = None,
        dll_loader: Optional[Callable[[str], Any]] = None,
        require_registered: bool = False,
    ) -> None:
        self._dll_path = Path(dll_path) if dll_path else default_dll_path()
        self._dll_loader = dll_loader or ctypes.CDLL
        self._require_registered = require_registered

        self._dll: Any = None
        self._handle: Optional[int] = None
        self._width: int = DEFAULT_WIDTH
        self._height: int = DEFAULT_HEIGHT
        self._fps: int = DEFAULT_FPS
        self._running: bool = False
        self._last_error: Optional[str] = None

        self._lock = threading.Lock()
        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=1)
        self._stop_event = threading.Event()
        self._sender_thread: Optional[threading.Thread] = None

        self._frames_sent: int = 0
        self._frames_dropped: int = 0
        self._last_send_ms: float = 0.0
        self._total_send_ms: float = 0.0

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def fps(self) -> int:
        return self._fps

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    @property
    def stats(self) -> Dict[str, Any]:
        avg_ms = (
            self._total_send_ms / self._frames_sent if self._frames_sent > 0 else 0.0
        )
        return {
            "running": self._running,
            "width": self._width,
            "height": self._height,
            "fps": self._fps,
            "frames_sent": self._frames_sent,
            "frames_dropped": self._frames_dropped,
            "last_send_ms": round(self._last_send_ms, 3),
            "avg_send_ms": round(avg_ms, 3),
            "last_error": self._last_error,
        }

    def _load_dll(self) -> bool:
        if self._dll is not None:
            return True
        if not self._dll_path.is_file():
            self._last_error = (
                f"DLL Softcam tidak ditemukan: '{self._dll_path}'. "
                "Jalankan install_camera.bat atau build_softcam.bat terlebih dahulu."
            )
            return False

        if self._require_registered and sys.platform == "win32" and not is_driver_registered():
            self._last_error = (
                "Driver Virtual Camera (DirectShow Softcam) belum terdaftar. "
                "Klik 'Install Virtual Camera' atau jalankan install_camera.bat."
            )
            return False

        try:
            dll = self._dll_loader(str(self._dll_path))
        except OSError as exc:
            self._last_error = (
                f"Gagal memuat '{self._dll_path}': {exc}. "
                "Pastikan menggunakan softcam.dll 64-bit (x64) untuk Python 64-bit."
            )
            return False

        try:
            dll.scCreateCamera.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float]
            dll.scCreateCamera.restype = ctypes.c_void_p

            dll.scDeleteCamera.argtypes = [ctypes.c_void_p]
            dll.scDeleteCamera.restype = None

            dll.scSendFrame.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            dll.scSendFrame.restype = None

            if hasattr(dll, "scIsConnected"):
                dll.scIsConnected.argtypes = [ctypes.c_void_p]
                dll.scIsConnected.restype = ctypes.c_bool
        except AttributeError as exc:
            self._last_error = (
                f"API Softcam tidak lengkap di '{self._dll_path}': {exc}"
            )
            return False

        self._dll = dll
        return True

    def start(
        self,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        fps: int = DEFAULT_FPS,
    ) -> bool:
        """Start the virtual camera stream. Never raises; returns False on error."""
        with self._lock:
            if self._running:
                return True

            self._last_error = None
            if not self._load_dll():
                return False

            if sys.platform == "win32" and not is_driver_registered():
                # Warn clearly, but still allow scCreateCamera if DLL is present
                # unless require_registered=True was requested.
                print(
                    "[virtual_cam] PERINGATAN: Driver Softcam belum terdaftar di registry. "
                    "Aplikasi video call mungkin tidak mendeteksi kamera sampai "
                    "install_camera.bat dijalankan.",
                    flush=True,
                )

            w = _align_multiple_of_4(width)
            h = _align_multiple_of_4(height)
            target_fps = max(1, int(fps))

            try:
                # Pass framerate=0.0 so scSendFrame does not sleep internally;
                # our sender thread paces/delivers frames without blocking the caller.
                handle = self._dll.scCreateCamera(w, h, ctypes.c_float(0.0))
            except Exception as exc:
                self._last_error = f"Gagal memanggil scCreateCamera: {exc}"
                return False

            if not handle:
                self._last_error = (
                    "scCreateCamera mengembalikan NULL. Kemungkinan ada instance "
                    "Virtual Camera lain yang masih aktif atau dimensi tidak valid."
                )
                return False

            self._handle = handle
            self._width = w
            self._height = h
            self._fps = target_fps
            self._frames_sent = 0
            self._frames_dropped = 0
            self._last_send_ms = 0.0
            self._total_send_ms = 0.0

            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break

            self._stop_event.clear()
            self._running = True
            self._sender_thread = threading.Thread(
                target=self._sender_loop,
                name="SoftcamSenderThread",
                daemon=True,
            )
            self._sender_thread.start()
            return True

    def _prepare_frame(self, frame_bgr: np.ndarray) -> Optional[np.ndarray]:
        if frame_bgr is None or not isinstance(frame_bgr, np.ndarray):
            return None
        if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
            return None

        h, w = frame_bgr.shape[:2]
        out = frame_bgr
        if w != self._width or h != self._height:
            if cv2 is not None:
                interp = (
                    cv2.INTER_AREA
                    if (w > self._width and h > self._height)
                    else cv2.INTER_LINEAR
                )
                out = cv2.resize(out, (self._width, self._height), interpolation=interp)
            else:
                # Pure-numpy nearest-neighbor fallback when cv2 is absent
                y_idx = (np.arange(self._height) * h // self._height).astype(int)
                x_idx = (np.arange(self._width) * w // self._width).astype(int)
                out = out[y_idx[:, None], x_idx[None, :]]

        if out.dtype != np.uint8:
            out = np.clip(out, 0, 255).astype(np.uint8)
        if not out.flags["C_CONTIGUOUS"]:
            out = np.ascontiguousarray(out)
        return out

    def _sender_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                frame = self._queue.get(timeout=0.05)
            except queue.Empty:
                continue

            if self._stop_event.is_set() or not self._handle or self._dll is None:
                break

            t0 = time.perf_counter()
            prepared = self._prepare_frame(frame)
            if prepared is None:
                continue
            try:
                ptr = prepared.ctypes.data_as(ctypes.c_void_p)
                self._dll.scSendFrame(self._handle, ptr)
                dt_ms = (time.perf_counter() - t0) * 1000.0
                self._frames_sent += 1
                self._last_send_ms = dt_ms
                self._total_send_ms += dt_ms
            except Exception as exc:
                self._last_error = f"Gagal mengirim frame ke Softcam: {exc}"

    def send_frame(self, frame_bgr: np.ndarray) -> bool:
        """Queue a BGR uint8 frame for non-blocking delivery to Softcam."""
        if not self._running or not self._handle:
            return False
        if frame_bgr is None or not isinstance(frame_bgr, np.ndarray):
            return False
        if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
            self._last_error = (
                f"Format frame tidak valid: diharapkan (H, W, 3) BGR, dapat {frame_bgr.shape}"
            )
            return False

        # Drop-oldest queue semantics so the main webcam loop never stalls.
        try:
            self._queue.put_nowait(frame_bgr)
        except queue.Full:
            try:
                self._queue.get_nowait()
                self._frames_dropped += 1
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(frame_bgr)
            except queue.Full:
                return False
        return True

    def stop(self) -> None:
        """Stop the sender thread and release the Softcam handle cleanly."""
        with self._lock:
            self._running = False
            self._stop_event.set()
            thread = self._sender_thread
            self._sender_thread = None

        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)

        with self._lock:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
            handle = self._handle
            self._handle = None
            if handle and self._dll is not None:
                try:
                    self._dll.scDeleteCamera(handle)
                except Exception:
                    pass


_DEFAULT_CAMERA: Optional[VirtualCamera] = None
_DEFAULT_LOCK = threading.Lock()


def start(
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = DEFAULT_FPS,
) -> bool:
    """Start the shared default VirtualCamera instance."""
    global _DEFAULT_CAMERA
    with _DEFAULT_LOCK:
        if _DEFAULT_CAMERA is None:
            _DEFAULT_CAMERA = VirtualCamera()
        return _DEFAULT_CAMERA.start(width=width, height=height, fps=fps)


def send_frame(frame_bgr: np.ndarray) -> bool:
    """Send a BGR frame to the shared default VirtualCamera instance."""
    cam = _DEFAULT_CAMERA
    if cam is None:
        return False
    return cam.send_frame(frame_bgr)


def stop() -> None:
    """Stop the shared default VirtualCamera instance."""
    global _DEFAULT_CAMERA
    with _DEFAULT_LOCK:
        cam = _DEFAULT_CAMERA
        _DEFAULT_CAMERA = None
    if cam is not None:
        cam.stop()


def get_last_error() -> Optional[str]:
    cam = _DEFAULT_CAMERA
    return cam.last_error if cam is not None else None
