"""Scene-music matching algorithm."""

from dataclasses import dataclass, field

import numpy as np

from core.video_analyzer import SceneAnalysis
from core.audio_analyzer import MusicAnalysis, MusicSegment
from core.gemini_analyzer import GeminiSceneResult
from config.defaults import CUT_TIMING, CUT_STYLE, SEGMENT_MOOD_PREFERENCE
from utils.logger import setup_logger

log = setup_logger(__name__)


@dataclass
class ClipPlacement:
    """A single clip placement on the timeline."""
    clip_index: int           # Index into original video files list
    scene: SceneAnalysis      # Reference to scene analysis
    start_time: float         # Start time on the final timeline (seconds)
    end_time: float           # End time on the final timeline (seconds)
    clip_start: float = 0.0   # Start trim point within the source clip
    clip_end: float = 0.0     # End trim point within the source clip
    segment_label: str = ""   # Which music segment this belongs to
    transition_in: str = "hard_cut"  # Transition type entering this clip


@dataclass
class EditTimeline:
    """Complete edit timeline mapping clips to music."""
    placements: list[ClipPlacement] = field(default_factory=list)
    total_duration: float = 0.0
    music_duration: float = 0.0


def _color_distance(colors_a: list[tuple], colors_b: list[tuple]) -> float:
    """Calculate average color distance between two color palettes."""
    if not colors_a or not colors_b:
        return 999.0
    min_dists = []
    for ca in colors_a:
        dists = [np.sqrt(sum((a - b) ** 2 for a, b in zip(ca, cb))) for cb in colors_b]
        min_dists.append(min(dists))
    return float(np.mean(min_dists))


def _score_clip_for_segment(
    scene: SceneAnalysis,
    segment: MusicSegment,
    gemini: GeminiSceneResult | None = None,
) -> float:
    """Score how well a clip matches a music segment.

    Higher score = better match. Uses Gemini results when available.
    """
    preferred_moods = SEGMENT_MOOD_PREFERENCE.get(segment.label, ["neutral"])

    if gemini is not None:
        # ── Gemini-enhanced scoring ──
        # Direct segment suggestion match (strongest signal)
        segment_match = 1.0 if gemini.suggested_segment == segment.label else 0.3

        # Mood match from Gemini
        mood_score = 1.0 if gemini.mood in preferred_moods else 0.3

        # Energy proximity from Gemini
        energy_diff = abs(gemini.energy - segment.energy)
        energy_score = 1.0 - energy_diff

        # Child appeal bonus for chorus
        child_score = gemini.child_appeal if segment.label == "chorus" else 0.5

        return (
            0.30 * segment_match
            + 0.25 * mood_score
            + 0.25 * energy_score
            + 0.20 * child_score
        )
    else:
        # ── Local-only scoring (original) ──
        mood_score = 1.0 if scene.mood in preferred_moods else 0.3

        energy_diff = abs(scene.energy - segment.energy)
        energy_score = 1.0 - energy_diff

        brightness_score = 0.5
        if segment.label == "chorus" and scene.brightness > 150:
            brightness_score = 1.0
        elif segment.label in ("intro", "outro") and scene.brightness < 150:
            brightness_score = 0.8

        return 0.4 * mood_score + 0.35 * energy_score + 0.25 * brightness_score


def match_scenes_to_music(
    scenes: list[SceneAnalysis],
    music: MusicAnalysis,
    cut_style: str = "normal",
    transition_mode: str = "auto",
    scene_order: str = "ai",
    gemini_results: list[GeminiSceneResult | None] | None = None,
    progress_callback=None,
) -> EditTimeline:
    """Match analyzed scenes to music segments and build an edit timeline.

    Args:
        scenes: List of analyzed video clips.
        music: Analyzed music data.
        cut_style: "fast", "normal", or "slow" — affects cuts per beat.
        transition_mode: "auto", "cuts_only", or "dissolve_only".
        scene_order: "ai" for intelligent matching, "filename" for sequential.
        gemini_results: Optional Gemini analysis results (same length as scenes).
        progress_callback: Called with (step, total_steps).

    Returns:
        EditTimeline with all clip placements.
    """
    timeline = EditTimeline(music_duration=music.duration)
    style_mult = CUT_STYLE.get(cut_style, 1.0)

    if not scenes or not music.segments:
        log.error("매칭 불가: 장면 %d개, 구간 %d개", len(scenes), len(music.segments))
        return timeline

    # Prepare Gemini lookup
    gem = gemini_results or [None] * len(scenes)
    has_gemini = any(g is not None for g in gem)
    if has_gemini:
        log.info("Gemini AI 향상 매칭 활성화")

    total_segments = len(music.segments)
    if progress_callback:
        progress_callback(0, total_segments)

    # Track which clips have been used (allow reuse for chorus repeats)
    usage_count = {i: 0 for i in range(len(scenes))}

    for seg_idx, segment in enumerate(music.segments):
        seg_duration = segment.end - segment.start
        beats_per_cut = CUT_TIMING.get(segment.label, 4) * style_mult
        beat_interval = 60.0 / music.bpm if music.bpm > 0 else 0.5
        cut_interval = beats_per_cut * beat_interval

        # How many clips we need for this segment
        n_clips_needed = max(1, int(np.ceil(seg_duration / cut_interval)))

        # Score and rank all clips for this segment
        if scene_order == "ai":
            scored = [
                (i, _score_clip_for_segment(s, segment, gem[i]))
                for i, s in enumerate(scenes)
            ]
            # Prefer less-used clips (penalty for reuse)
            scored = [
                (i, score - 0.1 * usage_count[i])
                for i, score in scored
            ]
            scored.sort(key=lambda x: -x[1])
            selected_indices = [s[0] for s in scored[:n_clips_needed]]
        else:
            # Sequential: cycle through clips in file order
            start_idx = sum(
                max(1, int(np.ceil(
                    (music.segments[j].end - music.segments[j].start) / cut_interval
                )))
                for j in range(seg_idx)
            ) % len(scenes)
            selected_indices = [
                (start_idx + k) % len(scenes)
                for k in range(n_clips_needed)
            ]

        # Optimize color continuity within selected clips
        if scene_order == "ai" and len(selected_indices) > 2:
            selected_indices = _optimize_color_order(selected_indices, scenes)

        # Place clips on timeline
        current_time = segment.start
        for k, clip_idx in enumerate(selected_indices):
            scene = scenes[clip_idx]
            clip_end_time = min(current_time + cut_interval, segment.end)
            actual_duration = clip_end_time - current_time

            if actual_duration < 0.1:
                break

            # Determine clip trim (use best portion of the source clip)
            source_duration = scene.duration if scene.duration > 0 else 8.0
            if actual_duration >= source_duration:
                clip_start = 0.0
                clip_end = source_duration
            else:
                # Center the trim in the clip
                center = source_duration / 2
                clip_start = max(0, center - actual_duration / 2)
                clip_end = min(source_duration, clip_start + actual_duration)

            # Determine transition type
            from config.transitions import WITHIN_SEGMENT_TRANSITIONS, SEGMENT_TRANSITIONS, TRANSITION_MODES
            override = TRANSITION_MODES.get(transition_mode)
            if override is not None:
                # User forced a specific transition mode
                transition = override
            elif k == 0:
                prev_label = music.segments[seg_idx - 1].label if seg_idx > 0 else None
                trans_key = (prev_label, segment.label)
                transition = SEGMENT_TRANSITIONS.get(trans_key, "cross_dissolve")
            else:
                transition = WITHIN_SEGMENT_TRANSITIONS.get(segment.label, "hard_cut")

            placement = ClipPlacement(
                clip_index=clip_idx,
                scene=scene,
                start_time=current_time,
                end_time=clip_end_time,
                clip_start=clip_start,
                clip_end=clip_end,
                segment_label=segment.label,
                transition_in=transition,
            )
            timeline.placements.append(placement)
            usage_count[clip_idx] += 1
            current_time = clip_end_time

        if progress_callback:
            progress_callback(seg_idx + 1, total_segments)

    timeline.total_duration = music.duration
    log.info(
        "매칭 완료: %d개 배치, 총 %.1f초",
        len(timeline.placements), timeline.total_duration,
    )
    return timeline


def _optimize_color_order(indices: list[int], scenes: list[SceneAnalysis]) -> list[int]:
    """Reorder clip indices to minimize color distance between adjacent clips.

    Simple greedy nearest-neighbor approach.
    """
    if len(indices) <= 2:
        return indices

    remaining = list(indices[1:])
    ordered = [indices[0]]

    while remaining:
        last = ordered[-1]
        best_idx = min(
            remaining,
            key=lambda i: _color_distance(
                scenes[last].dominant_colors,
                scenes[i].dominant_colors,
            ),
        )
        ordered.append(best_idx)
        remaining.remove(best_idx)

    return ordered
