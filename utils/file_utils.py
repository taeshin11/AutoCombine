"""File utility functions."""

import re
from pathlib import Path

from config.defaults import VIDEO_EXTENSIONS, AUDIO_EXTENSIONS


def natural_sort_key(path: Path) -> list:
    """Generate a natural sort key for a file path.

    Handles filenames like scene_1, scene_2, ..., scene_10, scene_28
    so they sort numerically rather than lexicographically.
    """
    parts = re.split(r'(\d+)', path.stem)
    return [int(p) if p.isdigit() else p.lower() for p in parts]


def classify_files(folder: Path) -> tuple[list[Path], list[Path]]:
    """Classify files in a folder into video and audio lists.

    Returns:
        (video_files, audio_files) both sorted naturally by filename.
    """
    videos = []
    audios = []

    for f in folder.iterdir():
        if not f.is_file():
            continue
        ext = f.suffix.lower()
        if ext in VIDEO_EXTENSIONS:
            videos.append(f)
        elif ext in AUDIO_EXTENSIONS:
            audios.append(f)

    videos.sort(key=natural_sort_key)
    audios.sort(key=natural_sort_key)
    return videos, audios


def ensure_output_dir(folder: Path, subdir: str = "output") -> Path:
    """Create and return the output directory inside the given folder."""
    out = folder / subdir
    out.mkdir(parents=True, exist_ok=True)
    return out


def generate_output_filename(folder: Path, ext: str = ".mp4") -> str:
    """Generate output filename: [foldername]_final_[timestamp].ext"""
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{folder.name}_final_{timestamp}{ext}"
