"""Pipeline orchestrator — runs the full edit pipeline from folder to final video."""

from pathlib import Path
from dataclasses import dataclass

from core.scanner import scan_folder, ScanResult
from core.muter import Muter
from core.video_analyzer import analyze_all_clips
from core.audio_analyzer import analyze_music
from core.matcher import match_scenes_to_music
from core.editor import build_video
from utils.file_utils import ensure_output_dir, generate_output_filename
from utils.logger import setup_logger

log = setup_logger(__name__)


@dataclass
class PipelineProgress:
    """Tracks overall pipeline progress."""
    phase: int = 0
    total_phases: int = 5
    phase_name: str = ""
    sub_progress: float = 0.0   # 0-1 within current phase
    overall: float = 0.0        # 0-1 overall


class RenderPipeline:
    """Orchestrates the full video editing pipeline."""

    def __init__(
        self,
        folder_path: str | Path,
        cut_style: str = "normal",
        transition_mode: str = "auto",
        scene_order: str = "ai",
        gemini_api_key: str = "",
        watermark_path: str | Path | None = None,
        watermark_position: str = "bottom_right",
        watermark_scale: float = 0.1,
        watermark_opacity: float = 0.7,
        outro_video_path: str | Path | None = None,
        export_settings: dict | None = None,
    ):
        self.folder_path = Path(folder_path)
        self.cut_style = cut_style
        self.transition_mode = transition_mode
        self.scene_order = scene_order
        self.gemini_api_key = gemini_api_key.strip() if gemini_api_key else ""
        self.watermark_path = Path(watermark_path) if watermark_path else None
        self.watermark_position = watermark_position
        self.watermark_scale = watermark_scale
        self.watermark_opacity = watermark_opacity
        self.outro_video_path = Path(outro_video_path) if outro_video_path else None
        self.export_settings = export_settings or {}
        self._cancelled = False
        self._progress = PipelineProgress()
        self._progress_callback = None

        # Add extra phase if Gemini is enabled
        if self.gemini_api_key:
            self._progress.total_phases = 6

    @property
    def progress(self) -> PipelineProgress:
        return self._progress

    def set_progress_callback(self, callback):
        """Set a callback: callback(PipelineProgress)"""
        self._progress_callback = callback

    def cancel(self):
        """Request cancellation (checked between phases)."""
        self._cancelled = True

    def _update_progress(self, phase: int, name: str, sub: float = 0.0):
        self._progress.phase = phase
        self._progress.phase_name = name
        self._progress.sub_progress = sub
        self._progress.overall = (phase - 1 + sub) / self._progress.total_phases
        if self._progress_callback:
            self._progress_callback(self._progress)

    def run(self) -> tuple[bool, str]:
        """Run the full pipeline.

        Returns:
            (success, message) — message is output path on success, error on failure.
        """
        use_gemini = bool(self.gemini_api_key)
        total = self._progress.total_phases

        # Phase 1: Scan
        self._update_progress(1, "파일 스캔 및 분류")
        scan = scan_folder(self.folder_path)
        if not scan.is_valid:
            return False, "\n".join(scan.errors)

        if self._cancelled:
            return False, "취소됨"

        # Phase 2: Mute
        self._update_progress(2, "영상 무음 처리 중")
        with Muter() as muter:
            def mute_cb(done, total_count):
                self._update_progress(2, "영상 무음 처리 중", done / total_count)

            muted_files = muter.mute_all(
                scan.video_files,
                progress_callback=mute_cb,
            )

            if not muted_files:
                return False, "영상 무음 처리에 실패했습니다."

            if self._cancelled:
                return False, "취소됨"

            # Phase 3: Analyze scenes (local OpenCV)
            self._update_progress(3, "장면 분석 중")

            def scene_cb(done, total_count):
                self._update_progress(3, f"장면 분석 중 ({done}/{total_count})", done / total_count)

            scenes = analyze_all_clips(
                muted_files,
                progress_callback=scene_cb,
            )

            if self._cancelled:
                return False, "취소됨"

            # Phase 3.5 (optional): Gemini AI enhanced analysis
            gemini_results = None
            if use_gemini:
                phase_gemini = 4
                self._update_progress(phase_gemini, "AI 장면 분석 중 (Gemini)")

                try:
                    from core.gemini_analyzer import analyze_all_clips_with_gemini

                    def gemini_cb(done, total_count):
                        self._update_progress(
                            phase_gemini,
                            f"AI 장면 분석 중 ({done}/{total_count})",
                            done / total_count,
                        )

                    gemini_results = analyze_all_clips_with_gemini(
                        muted_files,
                        self.gemini_api_key,
                        progress_callback=gemini_cb,
                    )

                    success_count = sum(1 for r in gemini_results if r is not None)
                    if success_count == 0:
                        log.warning("Gemini 분석 전부 실패, 로컬 분석만 사용")
                        gemini_results = None

                except Exception as e:
                    log.error("Gemini 분석 오류: %s. 로컬 분석만 사용합니다.", e)
                    gemini_results = None

                if self._cancelled:
                    return False, "취소됨"

            # Phase 4/5: Analyze music + match
            phase_music = 5 if use_gemini else 4
            self._update_progress(phase_music, "음악 분석 및 장면 매칭")

            def music_cb(step, total_count):
                self._update_progress(phase_music, "음악 분석 중", step / total_count * 0.5)

            music = analyze_music(scan.music_file, progress_callback=music_cb)

            if not music.segments:
                return False, "음악 분석에 실패했습니다."

            self._update_progress(phase_music, "장면 매칭 중", 0.5)

            def match_cb(step, total_count):
                self._update_progress(phase_music, "장면 매칭 중", 0.5 + 0.5 * step / total_count)

            timeline = match_scenes_to_music(
                scenes, music,
                cut_style=self.cut_style,
                transition_mode=self.transition_mode,
                scene_order=self.scene_order,
                gemini_results=gemini_results,
                progress_callback=match_cb,
            )

            if not timeline.placements:
                return False, "장면 매칭에 실패했습니다."

            if self._cancelled:
                return False, "취소됨"

            # Phase 5/6: Render
            phase_render = 6 if use_gemini else 5
            self._update_progress(phase_render, "최종 렌더링 중")
            output_dir = ensure_output_dir(self.folder_path)

            # Determine output extension from export settings
            ext = self.export_settings.get("ext", ".mp4")
            output_name = generate_output_filename(self.folder_path, ext=ext)
            output_path = output_dir / output_name

            # Determine target resolution from export settings
            from config.defaults import RESOLUTION_MAP
            res_key = self.export_settings.get("resolution", "original")
            target_res = RESOLUTION_MAP.get(res_key)

            def render_cb(step, total_count):
                self._update_progress(phase_render, "최종 렌더링 중", step / total_count)

            success = build_video(
                timeline=timeline,
                video_files=muted_files,
                music_path=scan.music_file,
                output_path=output_path,
                target_resolution=target_res,
                watermark_path=self.watermark_path,
                watermark_position=self.watermark_position,
                watermark_scale=self.watermark_scale,
                watermark_opacity=self.watermark_opacity,
                outro_video_path=self.outro_video_path,
                export_settings=self.export_settings,
                progress_callback=render_cb,
            )

        if success:
            self._update_progress(phase_render, "완료!", 1.0)
            return True, str(output_path)
        else:
            return False, "렌더링에 실패했습니다."
