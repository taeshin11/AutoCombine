"""Video editing engine — assembles timeline into final video."""

from pathlib import Path

import numpy as np
from moviepy import (
    VideoFileClip,
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
    vfx,
)

from core.matcher import EditTimeline, ClipPlacement
from config.defaults import TRANSITIONS, OUTPUT_FPS
from utils.logger import setup_logger

log = setup_logger(__name__)


def _apply_transition_in(clip, transition: str, duration: float = None):
    """Apply an incoming transition effect to a clip."""
    if transition == "fade_in":
        dur = duration or TRANSITIONS["fade_in"]
        return clip.with_effects([vfx.FadeIn(dur)])
    elif transition == "cross_dissolve":
        dur = duration or TRANSITIONS["cross_dissolve"]
        return clip.with_effects([vfx.FadeIn(dur)])
    elif transition == "cross_dissolve_long":
        dur = duration or TRANSITIONS["cross_dissolve_long"]
        return clip.with_effects([vfx.FadeIn(dur)])
    elif transition == "flash_white":
        dur = duration or TRANSITIONS["flash_white"]
        # Create a white flash: brief white frame fading into the clip
        try:
            w, h = clip.size
            white = ImageClip(np.full((h, w, 3), 255, dtype=np.uint8))
            white = white.with_duration(dur).with_effects([vfx.FadeOut(dur)])
            clip_with_flash = CompositeVideoClip([clip, white])
            clip_with_flash = clip_with_flash.with_duration(clip.duration)
            return clip_with_flash
        except Exception:
            # Fallback to simple fade-in if compositing fails
            return clip.with_effects([vfx.FadeIn(dur)])
    elif transition == "fade_out":
        dur = duration or TRANSITIONS["fade_out"]
        return clip.with_effects([vfx.FadeOut(dur)])
    # hard_cut — no transition
    return clip


def _apply_transition_out(clip, next_transition: str):
    """Apply outgoing transition effect."""
    if next_transition in ("cross_dissolve", "cross_dissolve_long"):
        dur = TRANSITIONS.get(next_transition, 0.5)
        return clip.with_effects([vfx.FadeOut(dur)])
    return clip


def _create_watermark(
    watermark_path: Path,
    video_size: tuple[int, int],
    position: str = "bottom_right",
    scale: float = 0.1,
    opacity: float = 0.7,
    margin: int = 20,
    duration: float = None,
) -> ImageClip:
    """Create a watermark overlay clip.

    Args:
        watermark_path: Path to watermark image (PNG recommended).
        video_size: (width, height) of the video.
        position: "top_left", "top_right", "bottom_left", "bottom_right", "center".
        scale: Size as fraction of video width (0.0 - 1.0).
        opacity: Transparency (0.0 - 1.0).
        margin: Pixel margin from edges.
        duration: Duration of watermark (None = whole video).
    """
    from PIL import Image
    wm = Image.open(str(watermark_path)).convert("RGBA")
    vw, vh = video_size

    # Scale watermark
    target_w = int(vw * scale)
    aspect = wm.height / wm.width
    target_h = int(target_w * aspect)
    wm = wm.resize((target_w, target_h), Image.LANCZOS)

    # Calculate position
    positions = {
        "top_left": (margin, margin),
        "top_right": (vw - target_w - margin, margin),
        "bottom_left": (margin, vh - target_h - margin),
        "bottom_right": (vw - target_w - margin, vh - target_h - margin),
        "center": ((vw - target_w) // 2, (vh - target_h) // 2),
    }
    pos = positions.get(position, positions["bottom_right"])

    # Convert to numpy for moviepy
    wm_array = np.array(wm)

    wm_clip = ImageClip(wm_array).with_position(pos)
    if opacity < 1.0:
        wm_clip = wm_clip.with_opacity(opacity)
    if duration:
        wm_clip = wm_clip.with_duration(duration)

    return wm_clip


def build_video(
    timeline: EditTimeline,
    video_files: list[Path],
    music_path: Path,
    output_path: Path,
    target_resolution: tuple[int, int] | None = None,
    watermark_path: Path | None = None,
    watermark_position: str = "bottom_right",
    watermark_scale: float = 0.1,
    watermark_opacity: float = 0.7,
    outro_video_path: Path | None = None,
    export_settings: dict | None = None,
    progress_callback=None,
) -> bool:
    """Build the final video from an edit timeline.

    Args:
        timeline: The edit timeline with all clip placements.
        video_files: Original (or muted) video file paths.
        music_path: Path to the music file.
        output_path: Where to save the final MP4.
        target_resolution: (width, height) or None for auto-detect.
        watermark_path: Path to watermark image (PNG). None = no watermark.
        watermark_position: Position string.
        watermark_scale: Watermark size as fraction of video width.
        watermark_opacity: Watermark transparency.
        outro_video_path: Path to outro/ending video clip to append.
        export_settings: Dict with codec, crf, preset, fps, audio_codec, audio_bitrate, etc.
        progress_callback: Called with (step, total_steps).

    Returns:
        True if successful.
    """
    # Merge export settings with defaults
    exp = {
        "fps": OUTPUT_FPS,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 18,
        "preset": "medium",
        "audio_bitrate": "192k",
        "profile": None,
    }
    if export_settings:
        exp.update({k: v for k, v in export_settings.items() if v is not None})
    if not timeline.placements:
        log.error("타임라인이 비어있습니다.")
        return False

    total_steps = len(timeline.placements) + 3  # clips + watermark + audio + render
    step = 0

    log.info("영상 편집 시작: %d개 클립 배치", len(timeline.placements))

    # Detect target resolution from first clip
    if target_resolution is None:
        probe_clip = VideoFileClip(str(video_files[0]))
        target_resolution = probe_clip.size
        probe_clip.close()

    target_w, target_h = target_resolution

    # Build clip segments
    clips = []
    clip_cache = {}  # Cache loaded video files

    for i, placement in enumerate(timeline.placements):
        try:
            # Load source clip (cache to avoid re-reading)
            src_path = str(video_files[placement.clip_index])
            if src_path not in clip_cache:
                clip_cache[src_path] = VideoFileClip(src_path)

            src = clip_cache[src_path]
            duration = placement.end_time - placement.start_time

            # Trim the clip
            clip_start = placement.clip_start
            clip_end = min(placement.clip_end, src.duration)
            if clip_end - clip_start < 0.1:
                clip_start = 0
                clip_end = min(duration, src.duration)

            sub = src.subclipped(clip_start, clip_end)

            # Resize if needed
            cw, ch = sub.size
            if (cw, ch) != (target_w, target_h):
                sub = sub.resized((target_w, target_h))

            # Remove any audio from clip
            sub = sub.without_audio()

            # Adjust duration to match timeline slot
            if abs(sub.duration - duration) > 0.05:
                if sub.duration > duration:
                    sub = sub.subclipped(0, duration)
                else:
                    # Loop or freeze last frame if clip is shorter
                    sub = sub.with_effects([vfx.Loop(duration=duration)])

            # Apply transition
            sub = _apply_transition_in(sub, placement.transition_in)

            # Apply outgoing transition if next clip has dissolve
            if i + 1 < len(timeline.placements):
                next_trans = timeline.placements[i + 1].transition_in
                sub = _apply_transition_out(sub, next_trans)

            clips.append(sub)

        except Exception as e:
            log.error("클립 %d 처리 실패: %s", i, e)
            continue

        step += 1
        if progress_callback:
            progress_callback(step, total_steps)

    if not clips:
        log.error("처리된 클립이 없습니다.")
        for c in clip_cache.values():
            c.close()
        return False

    # Apply fade out to last clip
    clips[-1] = clips[-1].with_effects([vfx.FadeOut(TRANSITIONS["fade_out"])])

    # Concatenate all clips
    log.info("클립 연결 중...")
    final_video = concatenate_videoclips(clips, method="compose")

    # ── Append outro video if provided ──
    if outro_video_path and outro_video_path.exists():
        log.info("엔딩 영상 추가: %s", outro_video_path.name)
        try:
            outro = VideoFileClip(str(outro_video_path))
            ow, oh = outro.size
            if (ow, oh) != (target_w, target_h):
                outro = outro.resized((target_w, target_h))
            # Fade in the outro
            outro = outro.with_effects([vfx.FadeIn(0.5)])
            final_video = concatenate_videoclips([final_video, outro], method="compose")
        except Exception as e:
            log.warning("엔딩 영상 추가 실패: %s", e)

    # ── Apply watermark overlay ──
    step += 1
    if progress_callback:
        progress_callback(step, total_steps)

    if watermark_path and watermark_path.exists():
        log.info("워터마크 적용: %s (위치: %s, 크기: %.0f%%)",
                 watermark_path.name, watermark_position, watermark_scale * 100)
        try:
            wm_clip = _create_watermark(
                watermark_path,
                video_size=(target_w, target_h),
                position=watermark_position,
                scale=watermark_scale,
                opacity=watermark_opacity,
                duration=final_video.duration,
            )
            final_video = CompositeVideoClip([final_video, wm_clip])
        except Exception as e:
            log.warning("워터마크 적용 실패: %s", e)

    # Load and attach music
    step += 1
    if progress_callback:
        progress_callback(step, total_steps)

    log.info("음악 오버레이 중...")
    music = AudioFileClip(str(music_path))

    # Trim music to video duration or video to music duration
    if final_video.duration > music.duration:
        # If we added an outro, the video may be longer than the music
        # Keep the music as-is (outro may have its own audio)
        if not (outro_video_path and outro_video_path.exists()):
            final_video = final_video.subclipped(0, music.duration)
    elif music.duration > final_video.duration:
        music = music.subclipped(0, final_video.duration)

    final_video = final_video.with_audio(music)

    # Render
    step += 1
    if progress_callback:
        progress_callback(step, total_steps)

    log.info("최종 렌더링 시작: %s", output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        write_kwargs = {
            "fps": exp["fps"],
            "codec": exp["codec"],
            "audio_codec": exp["audio_codec"],
            "threads": 4,
            "logger": None,
        }
        if exp.get("preset"):
            write_kwargs["preset"] = exp["preset"]
        if exp.get("audio_bitrate"):
            write_kwargs["audio_bitrate"] = exp["audio_bitrate"]

        # Build ffmpeg_params for CRF and profile
        ffmpeg_params = []
        if exp.get("crf") is not None:
            ffmpeg_params.extend(["-crf", str(exp["crf"])])
        if exp.get("profile"):
            ffmpeg_params.extend(["-profile:v", str(exp["profile"])])
        if ffmpeg_params:
            write_kwargs["ffmpeg_params"] = ffmpeg_params

        log.info(
            "Export: %s, fps=%s, crf=%s, preset=%s",
            exp["codec"], exp["fps"], exp.get("crf"), exp.get("preset"),
        )

        final_video.write_videofile(str(output_path), **write_kwargs)
        log.info("렌더링 완료: %s", output_path)
        success = True
    except Exception as e:
        log.error("렌더링 실패: %s", e)
        success = False
    finally:
        # Cleanup
        final_video.close()
        music.close()
        for c in clip_cache.values():
            c.close()

    return success
