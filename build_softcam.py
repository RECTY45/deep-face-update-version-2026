"""Automated build script for tshino/softcam (MIT License).

Clones https://github.com/tshino/softcam.git into _softcam_src/ (if absent)
and builds Release|x64 using MSBuild from Visual Studio 2019/2022 or Build Tools,
then copies softcam.dll into the application root directory.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

SOFTCAM_REPO = "https://github.com/tshino/softcam.git"
APP_DIR = Path(__file__).resolve().parent


def find_msbuild() -> Optional[Path]:
    """Locate MSBuild.exe via PATH or vswhere.exe."""
    on_path = shutil.which("msbuild")
    if on_path:
        return Path(on_path)

    vswhere_candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Microsoft Visual Studio"
        / "Installer"
        / "vswhere.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Microsoft Visual Studio"
        / "Installer"
        / "vswhere.exe",
    ]
    for vswhere in vswhere_candidates:
        if not vswhere.is_file():
            continue
        try:
            out = subprocess.check_output(
                [
                    str(vswhere),
                    "-latest",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.Component.MSBuild",
                    "-find",
                    r"MSBuild\**\Bin\MSBuild.exe",
                ],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            for line in out.splitlines():
                candidate = Path(line.strip())
                if candidate.is_file():
                    return candidate
        except (subprocess.SubprocessError, OSError):
            pass

    for year in ("2022", "2019"):
        for edition in ("BuildTools", "Community", "Professional", "Enterprise"):
            for pf in (
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                os.environ.get("ProgramFiles", r"C:\Program Files"),
            ):
                candidate = (
                    Path(pf)
                    / "Microsoft Visual Studio"
                    / year
                    / edition
                    / "MSBuild"
                    / "Current"
                    / "Bin"
                    / "MSBuild.exe"
                )
                if candidate.is_file():
                    return candidate
    return None


def find_git() -> Optional[str]:
    """Locate git executable in PATH or standard Windows install path."""
    git_bin = shutil.which("git")
    if git_bin:
        return git_bin
    for candidate in (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd" / "git.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Git" / "cmd" / "git.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def ensure_git() -> str:
    """Ensure git is installed; install via winget if missing."""
    git_bin = find_git()
    if git_bin:
        return git_bin
    winget = shutil.which("winget")
    if not winget:
        raise RuntimeError("git tidak ditemukan dan winget tidak tersedia.")
    print("[build_softcam] git belum terinstal. Menginstal Git.Git via winget...")
    subprocess.run(
        [
            winget,
            "install",
            "--id",
            "Git.Git",
            "--exact",
            "--source",
            "winget",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ],
        check=True,
    )
    git_bin = find_git()
    if not git_bin:
        raise RuntimeError("git selesai diinstal, tetapi belum ditemukan di PATH. Buka ulang terminal lalu coba lagi.")
    return git_bin


def clone_softcam(src_dir: Path) -> None:
    """Clone tshino/softcam if not already present."""
    if (src_dir / "softcam.sln").is_file():
        print(f"[build_softcam] Using existing source at {src_dir}")
        return
    git_bin = ensure_git()
    print(f"[build_softcam] Cloning {SOFTCAM_REPO} into {src_dir}...")
    subprocess.run(
        [git_bin, "clone", "--depth", "1", SOFTCAM_REPO, str(src_dir)],
        check=True,
    )


def install_build_tools() -> None:
    """Install Visual Studio 2022 Build Tools with C++ workload via winget."""
    winget = shutil.which("winget")
    if not winget:
        raise RuntimeError("winget tidak ditemukan. Unduh Visual Studio Build Tools secara manual dari visualstudio.microsoft.com.")
    print("[build_softcam] Menginstal Visual Studio 2022 Build Tools (C++ + Windows SDK) via winget...")
    subprocess.run(
        [
            winget,
            "install",
            "--id",
            "Microsoft.VisualStudio.2022.BuildTools",
            "--exact",
            "--source",
            "winget",
            "--accept-package-agreements",
            "--accept-source-agreements",
            "--override",
            "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended",
        ],
        check=True,
    )


def build_softcam(
    app_dir: Path = APP_DIR,
    platform: str = "x64",
    configuration: str = "Release",
    dry_run: bool = False,
    auto_install_buildtools: bool = False,
) -> Path:
    """Build softcam.dll and copy it to app_dir/softcam.dll."""
    src_dir = app_dir / "_softcam_src"
    target_dll = app_dir / "softcam.dll"
    sln_path = src_dir / "softcam.sln"
    built_dll = src_dir / "dist" / "bin" / platform / "softcam.dll"

    msbuild = find_msbuild()
    if msbuild is None and auto_install_buildtools and not dry_run:
        install_build_tools()
        msbuild = find_msbuild()

    if msbuild is None:
        msg = (
            "MSBuild.exe not found.\n"
            "Solusi cepat (via winget), jalankan:\n"
            "  build_softcam.bat --install-buildtools\n"
            "Atau instal manual Visual Studio 2022 / Build Tools dengan workload:\n"
            "  - 'Desktop development with C++'\n"
            "  - 'Windows 10/11 SDK'\n"
            "Lalu jalankan build_softcam.bat lagi, atau taruh softcam.dll (x64) "
            f"di: {target_dll}"
        )
        if dry_run:
            print(f"[DRY-RUN] {msg}")
            return target_dll
        raise RuntimeError(msg)

    if dry_run:
        print(f"[DRY-RUN] Would clone {SOFTCAM_REPO} -> {src_dir}")
        print(
            f"[DRY-RUN] Would run: \"{msbuild}\" /m /p:Configuration={configuration} "
            f"/p:Platform={platform} \"{sln_path}\""
        )
        print(f"[DRY-RUN] Would copy {built_dll} -> {target_dll}")
        return target_dll

    clone_softcam(src_dir)
    if not sln_path.is_file():
        sln_path = src_dir / "softcam_vs2019.sln"
    if not sln_path.is_file():
        raise FileNotFoundError(f"Solution file not found in {src_dir}")

    print(f"[build_softcam] Building {sln_path.name} (target=softcam, {configuration}|{platform})...")
    subprocess.run(
        [
            str(msbuild),
            "/m",
            "/t:softcam",
            f"/p:Configuration={configuration}",
            f"/p:Platform={platform}",
            str(sln_path),
        ],
        cwd=str(src_dir),
        check=True,
    )

    if not built_dll.is_file():
        raise FileNotFoundError(f"Build succeeded but {built_dll} was not found.")

    shutil.copy2(built_dll, target_dll)
    print(f"[build_softcam] Copied {built_dll} -> {target_dll}")
    return target_dll


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build softcam.dll from tshino/softcam")
    parser.add_argument("--platform", default="x64", choices=["x64", "Win32"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--install-buildtools",
        action="store_true",
        help="Otomatis instal Visual Studio 2022 Build Tools (C++) via winget jika MSBuild belum ada",
    )
    args = parser.parse_args(argv)

    try:
        build_softcam(
            platform=args.platform,
            dry_run=args.dry_run,
            auto_install_buildtools=args.install_buildtools,
        )
        return 0
    except Exception as exc:
        print(f"[build_softcam] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
