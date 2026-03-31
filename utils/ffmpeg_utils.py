"""FFmpeg wrapper utilities."""

import subprocess
import shutil
from pathlib import Path

from utils.logger import setup_logger

log = setup_logger(__name__)


def check_ffmpeg() -> bool:
    """Check if FFmpeg is available on the system."""
    return shutil.which("ffmpeg") is not None


def get_video_info(video_path: Path) -> dict:
    """Get video metadata using ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_format", "-show_streams",
        str(video_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        import json
        return json.loads(result.stdout)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        log.error("ffprobe failed for %s: %s", video_path, e)
        return {}


def strip_audio(input_path: Path, output_path: Path) -> bool:
    """Remove audio stream from a video file."""
    cmd = [
        "ffmpeg", "-y", "-i", str(input_path),
        "-an", "-c:v", "copy",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True)
        return True
    except subprocess.CalledProcessError as e:
        log.error("strip_audio failed for %s: %s", input_path, e.stderr)
        return False


def get_duration(file_path: Path) -> float:
    """Get duration of a media file in seconds."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(result.stdout.strip())
    except (subprocess.CalledProcessError, ValueError):
        return 0.0
