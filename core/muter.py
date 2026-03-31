"""Video audio stripping (muting) module."""

import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from utils.ffmpeg_utils import strip_audio
from utils.logger import setup_logger

log = setup_logger(__name__)


class Muter:
    """Strips audio from video clips, producing muted copies."""

    def __init__(self, temp_dir: str | Path | None = None):
        self._temp_dir = Path(temp_dir) if temp_dir else None
        self._managed_temp = None

    def __enter__(self):
        if self._temp_dir is None:
            self._managed_temp = tempfile.TemporaryDirectory(prefix="kidsclip_")
            self._temp_dir = Path(self._managed_temp.name)
        else:
            self._temp_dir.mkdir(parents=True, exist_ok=True)
        return self

    def __exit__(self, *exc):
        if self._managed_temp:
            self._managed_temp.cleanup()

    @property
    def temp_dir(self) -> Path:
        return self._temp_dir

    def mute_clip(self, video_path: Path) -> Path | None:
        """Remove audio from a single clip. Returns path to muted file."""
        out_path = self._temp_dir / f"muted_{video_path.name}"
        if strip_audio(video_path, out_path):
            return out_path
        return None

    def mute_all(
        self,
        video_files: list[Path],
        max_workers: int = 4,
        progress_callback=None,
    ) -> list[Path]:
        """Mute all video files in parallel.

        Args:
            video_files: List of video file paths.
            max_workers: Thread pool size.
            progress_callback: Called with (completed_count, total) after each clip.

        Returns:
            List of muted file paths in the same order as input.
        """
        total = len(video_files)
        results = [None] * total
        completed = 0

        log.info("영상 무음 처리 시작: %d개 클립", total)

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_to_idx = {
                pool.submit(self.mute_clip, vf): i
                for i, vf in enumerate(video_files)
            }

            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    result = future.result()
                    results[idx] = result
                    if result is None:
                        log.warning(
                            "무음 처리 실패: %s", video_files[idx].name
                        )
                except Exception as e:
                    log.error(
                        "무음 처리 에러: %s - %s", video_files[idx].name, e
                    )

                completed += 1
                if progress_callback:
                    progress_callback(completed, total)

        # Filter out failures
        muted = [r for r in results if r is not None]
        log.info("무음 처리 완료: %d/%d 성공", len(muted), total)
        return muted
