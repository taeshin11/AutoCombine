"""Build script for KidsClip AutoEditor — creates standalone .exe"""

import os
import subprocess
import sys
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def find_ffmpeg() -> Path | None:
    """Find FFmpeg executable path."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return Path(ffmpeg).parent
    return None


def build_exe():
    """Build the .exe using PyInstaller."""
    print("=== KidsClip AutoEditor Build ===")

    # Find FFmpeg to bundle
    ffmpeg_dir = find_ffmpeg()
    if ffmpeg_dir:
        print(f"FFmpeg found at: {ffmpeg_dir}")
    else:
        print("WARNING: FFmpeg not found. The exe will require FFmpeg on PATH.")

    # Build PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "KidsClipAutoEditor",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        # Icon
        "--icon", "assets/icon.ico",
        # Add all source packages
        f"--add-data=config{os.sep}*;config",
        f"--add-data=gui{os.sep}*;gui",
        f"--add-data=core{os.sep}*;core",
        f"--add-data=utils{os.sep}*;utils",
        # Hidden imports that PyInstaller may miss
        "--hidden-import", "customtkinter",
        "--hidden-import", "librosa",
        "--hidden-import", "sklearn",
        "--hidden-import", "sklearn.cluster",
        "--hidden-import", "sklearn.utils._cython_blas",
        "--hidden-import", "sklearn.neighbors.typedefs",
        "--hidden-import", "sklearn.neighbors._partition_nodes",
        "--hidden-import", "sklearn.tree._utils",
        "--hidden-import", "scipy.ndimage",
        "--hidden-import", "scipy.spatial.distance",
        "--hidden-import", "soundfile",
        "--hidden-import", "moviepy",
        "--hidden-import", "moviepy.video.fx",
        "--hidden-import", "cv2",
        "--hidden-import", "PIL",
        "--hidden-import", "numpy",
        "--hidden-import", "ffmpeg",
        # Collect all files for these packages
        "--collect-all", "customtkinter",
        "--collect-all", "librosa",
        "--collect-all", "soundfile",
        "--collect-all", "moviepy",
        # Exclude packages we don't need (reduce size)
        "--exclude-module", "matplotlib",
        "--exclude-module", "PyQt5",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PySide2",
        "--exclude-module", "PySide6",
        "--exclude-module", "torch",
        "--exclude-module", "tensorflow",
        "--exclude-module", "pandas",
        "--exclude-module", "jupyter",
        "--exclude-module", "notebook",
        "--exclude-module", "IPython",
        "--exclude-module", "sphinx",
        "--exclude-module", "docutils",
        "--exclude-module", "pytest",
        "--exclude-module", "sqlalchemy",
        "--exclude-module", "flask",
        "--exclude-module", "django",
        "--exclude-module", "lxml",
        "--exclude-module", "paramiko",
        "--exclude-module", "cryptography",
        # Entry point
        "main.py",
    ]

    # Bundle FFmpeg binaries
    if ffmpeg_dir:
        for exe_name in ["ffmpeg.exe", "ffprobe.exe"]:
            exe_path = ffmpeg_dir / exe_name
            if exe_path.exists():
                cmd.extend(["--add-binary", f"{exe_path};."])
                print(f"Bundling: {exe_name}")

    print("\nRunning PyInstaller...")
    result = subprocess.run(cmd, cwd=str(ROOT))

    if result.returncode == 0:
        exe_path = DIST / "KidsClipAutoEditor" / "KidsClipAutoEditor.exe"
        print(f"\nBuild successful!")
        print(f"   Executable: {exe_path}")
        print(f"   Folder: {DIST / 'KidsClipAutoEditor'}")
        return True
    else:
        print(f"\nBuild failed with code {result.returncode}")
        return False


if __name__ == "__main__":
    os.chdir(str(ROOT))
    build_exe()
