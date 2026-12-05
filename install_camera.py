"""One-click installer/uninstaller for Softcam DirectShow Virtual Camera.

Features:
    - Automatic UAC elevation on Windows when not running as Administrator.
    - Locates or builds softcam.dll, copies it into the application folder,
      and registers it via regsvr32.
    - Verifies DirectShow CLSID registration in the Windows Registry.
    - Supports --uninstall and --dry-run (for safe automated testing).
"""

from __future__ import annotations

import argparse
import ctypes
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

SOFTCAM_CLSID = "{AEF3B972-5FA5-4647-9571-358EB472BC9E}"
APP_DIR = Path(__file__).resolve().parent


def is_admin() -> bool:
    """Return True if the current process has Administrator privileges."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate_self(argv: List[str]) -> int:
    """Re-launch this script with UAC Administrator elevation."""
    if sys.platform != "win32":
        print("[install_camera] UAC elevation is only supported on Windows.")
        return 1

    script = str(Path(__file__).resolve())
    args_str = subprocess.list2cmdline([script, *argv, "--elevated"])
    rc = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        sys.executable,
        args_str,
        str(APP_DIR),
        1,
    )
    # ShellExecuteW returns > 32 on success.
    if rc <= 32:
        print(f"[install_camera] Gagal meminta hak Administrator (UAC dibatalkan, kode={rc}).")
        return 1
    return 0


def _show_message(title: str, text: str, error: bool = False, gui: bool = True) -> None:
    print(f"[{title}] {text}")
    if gui and sys.platform == "win32":
        flags = 0x10 if error else 0x40  # MB_ICONERROR : MB_ICONINFORMATION
        try:
            ctypes.windll.user32.MessageBoxW(None, text, title, flags)
        except Exception:
            pass


def find_source_dll(app_dir: Path, explicit_dll: Optional[str] = None) -> Optional[Path]:
    """Locate softcam.dll in explicit path, app_dir, or build output."""
    candidates: List[Path] = []
    if explicit_dll:
        candidates.append(Path(explicit_dll))
    candidates.extend(
        [
            app_dir / "softcam.dll",
            app_dir / "bin" / "softcam.dll",
            app_dir / "_softcam_src" / "dist" / "bin" / "x64" / "softcam.dll",
        ]
    )
    for path in candidates:
        if path.is_file():
            return path
    return None


def verify_registration(clsid: str = SOFTCAM_CLSID) -> Tuple[bool, str]:
    """Verify that the Softcam CLSID exists in Windows Registry."""
    if sys.platform != "win32":
        return False, "Verifikasi registry hanya didukung di Windows."
    try:
        import winreg

        subkeys = [
            rf"CLSID\{clsid}\InprocServer32",
            rf"SOFTWARE\Classes\CLSID\{clsid}\InprocServer32",
        ]
        for root in (winreg.HKEY_CLASSES_ROOT, winreg.HKEY_LOCAL_MACHINE):
            for subkey in subkeys:
                try:
                    with winreg.OpenKey(root, subkey) as key:
                        val, _ = winreg.QueryValueEx(key, None)
                        return True, f"Terdaftar di registry ({subkey} -> {val})"
                except OSError:
                    continue
    except Exception as exc:
        return False, f"Gagal membaca registry: {exc}"
    return False, f"CLSID {clsid} tidak ditemukan di registry."


def install_camera(
    app_dir: Path = APP_DIR,
    dll_source: Optional[str] = None,
    dry_run: bool = False,
    gui: bool = True,
) -> Tuple[bool, str]:
    """Copy softcam.dll to app_dir, register via regsvr32, and verify."""
    target_dll = app_dir / "softcam.dll"
    src_dll = find_source_dll(app_dir, dll_source)

    if src_dll is None:
        if dry_run:
            return (
                True,
                f"[DRY-RUN] softcam.dll belum ada; akan mencari/build ke '{target_dll}', "
                f"menjalankan 'regsvr32 /s \"{target_dll}\"', lalu memverifikasi CLSID {SOFTCAM_CLSID}.",
            )
        # Attempt automated check + install of missing build tools + build
        build_script = app_dir / "build_softcam.py"
        if build_script.is_file():
            print("[install_camera] softcam.dll belum ada, mengecek & menginstal paket pendukung yang belum terpasang...")
            try:
                from build_softcam import build_softcam

                src_dll = build_softcam(app_dir=app_dir, auto_install_buildtools=True)
            except Exception as exc:
                return (
                    False,
                    f"softcam.dll tidak ditemukan dan build otomatis gagal:\n{exc}",
                )
        else:
            return (
                False,
                f"softcam.dll tidak ditemukan di '{app_dir}'. "
                "Jalankan build_softcam.bat atau salin softcam.dll (x64) ke folder aplikasi.",
            )

    if dry_run:
        lines = [
            f"[DRY-RUN] Sumber DLL : {src_dll}",
            f"[DRY-RUN] Target DLL : {target_dll}",
            f"[DRY-RUN] Perintah   : regsvr32 /s \"{target_dll}\"",
            f"[DRY-RUN] Verifikasi : Cek registry CLSID {SOFTCAM_CLSID}",
        ]
        return True, "\n".join(lines)

    if src_dll.resolve() != target_dll.resolve():
        shutil.copy2(src_dll, target_dll)

    proc = subprocess.run(
        ["regsvr32", "/s", str(target_dll)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return (
            False,
            f"regsvr32 gagal dengan kode {proc.returncode}. "
            "Pastikan dijalankan sebagai Administrator dan softcam.dll adalah versi x64.",
        )

    ok, reg_msg = verify_registration()
    if not ok:
        return False, f"regsvr32 selesai, tetapi verifikasi gagal: {reg_msg}"

    return (
        True,
        "Virtual Camera berhasil diinstal dan diverifikasi!\n"
        f"Lokasi DLL: {target_dll}\n"
        f"{reg_msg}\n"
        "Nama kamera di aplikasi video call: 'DirectShow Softcam'.",
    )


def uninstall_camera(
    app_dir: Path = APP_DIR,
    dry_run: bool = False,
) -> Tuple[bool, str]:
    """Unregister softcam.dll via regsvr32 /u and verify removal."""
    target_dll = app_dir / "softcam.dll"

    if dry_run:
        lines = [
            f"[DRY-RUN] Target DLL : {target_dll}",
            f"[DRY-RUN] Perintah   : regsvr32 /u /s \"{target_dll}\"",
            f"[DRY-RUN] Verifikasi : Pastikan CLSID {SOFTCAM_CLSID} terhapus dari registry",
        ]
        return True, "\n".join(lines)

    if not target_dll.is_file():
        return (
            False,
            f"softcam.dll tidak ditemukan di '{target_dll}'. Tidak ada yang perlu di-uninstall.",
        )

    proc = subprocess.run(
        ["regsvr32", "/u", "/s", str(target_dll)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return (
            False,
            f"regsvr32 /u gagal dengan kode {proc.returncode}. "
            "Pastikan dijalankan sebagai Administrator.",
        )

    still_registered, _ = verify_registration()
    if still_registered:
        return False, "Unregister selesai, tetapi entri CLSID masih ada di registry."

    return True, "Virtual Camera berhasil di-uninstall dari sistem Windows."


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        description="Installer Virtual Camera (tshino/softcam) untuk Deep-Live-Cam"
    )
    parser.add_argument("--uninstall", action="store_true", help="Hapus registrasi Virtual Camera")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi tanpa mengubah sistem")
    parser.add_argument("--dll", default=None, help="Path manual ke softcam.dll")
    parser.add_argument("--no-gui", action="store_true", help="Jangan tampilkan popup MessageBox")
    parser.add_argument("--elevated", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(raw_argv)

    if not args.dry_run and sys.platform == "win32" and not is_admin():
        if args.elevated:
            _show_message(
                "Virtual Camera Installer",
                "Gagal mendapatkan hak Administrator.",
                error=True,
                gui=not args.no_gui,
            )
            return 1
        return elevate_self(raw_argv)

    gui = (not args.no_gui) and (not args.dry_run)
    if args.uninstall:
        ok, msg = uninstall_camera(app_dir=APP_DIR, dry_run=args.dry_run)
    else:
        ok, msg = install_camera(
            app_dir=APP_DIR,
            dll_source=args.dll,
            dry_run=args.dry_run,
            gui=gui,
        )

    _show_message(
        "Virtual Camera Installer",
        msg,
        error=not ok,
        gui=gui,
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
