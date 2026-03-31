"""Folder scanning and file classification module."""

from pathlib import Path
from dataclasses import dataclass, field

from utils.file_utils import classify_files, natural_sort_key
from utils.ffmpeg_utils import get_duration, check_ffmpeg
from utils.logger import setup_logger

log = setup_logger(__name__)


@dataclass
class ScanResult:
    """Result of scanning an input folder."""
    folder: Path
    video_files: list[Path] = field(default_factory=list)
    audio_files: list[Path] = field(default_factory=list)
    music_file: Path | None = None
    video_count: int = 0
    music_duration: float = 0.0
    errors: list[str] = field(default_factory=list)
    is_valid: bool = False


def scan_folder(folder_path: str | Path) -> ScanResult:
    """Scan a folder and classify its contents.

    Returns a ScanResult with validation status and any errors.
    """
    folder = Path(folder_path)
    result = ScanResult(folder=folder)

    # Check FFmpeg
    if not check_ffmpeg():
        result.errors.append(
            "FFmpeg가 설치되어 있지 않습니다. FFmpeg를 설치해주세요."
        )
        return result

    # Check folder exists
    if not folder.exists():
        result.errors.append(
            f"폴더를 찾을 수 없어요: {folder}"
        )
        return result

    if not folder.is_dir():
        result.errors.append(
            f"폴더가 아닙니다: {folder}"
        )
        return result

    # Classify files
    videos, audios = classify_files(folder)
    result.video_files = videos
    result.audio_files = audios
    result.video_count = len(videos)

    # Validate videos
    if not videos:
        result.errors.append(
            "영상 파일(.mp4, .webm, .mov)을 찾을 수 없어요. "
            "폴더 안에 영상 파일이 있는지 확인해주세요."
        )

    # Validate and select music
    if not audios:
        result.errors.append(
            "음악 파일(.mp3, .wav, .m4a)을 찾을 수 없어요. "
            "폴더 안에 음악 파일이 있는지 확인해주세요."
        )
    else:
        result.music_file = audios[0]
        if len(audios) > 1:
            log.warning(
                "여러 음악 파일 발견. '%s' 을(를) 사용합니다.",
                audios[0].name,
            )
        result.music_duration = get_duration(result.music_file)

    result.is_valid = len(result.errors) == 0

    log.info(
        "스캔 완료: 영상 %d개, 음악 %d개%s",
        result.video_count,
        len(audios),
        f" (선택: {result.music_file.name})" if result.music_file else "",
    )

    return result
