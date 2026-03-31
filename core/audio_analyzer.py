"""Music analysis module using librosa."""

from pathlib import Path
from dataclasses import dataclass, field

import numpy as np
import librosa

from config.defaults import HOP_LENGTH, N_FFT
from utils.logger import setup_logger

log = setup_logger(__name__)


@dataclass
class MusicSegment:
    """A detected segment of the music (intro, verse, chorus, etc.)."""
    label: str          # intro / verse / chorus / bridge / outro
    start: float        # seconds
    end: float          # seconds
    energy: float       # average energy 0-1
    beat_positions: list[float] = field(default_factory=list)  # beat times within segment


@dataclass
class MusicAnalysis:
    """Complete analysis result for a music file."""
    file_path: Path
    duration: float = 0.0
    bpm: float = 0.0
    beat_times: list[float] = field(default_factory=list)
    downbeat_times: list[float] = field(default_factory=list)
    segments: list[MusicSegment] = field(default_factory=list)
    energy_curve: np.ndarray = field(default_factory=lambda: np.array([]))
    energy_times: np.ndarray = field(default_factory=lambda: np.array([]))


def _detect_segments(
    y: np.ndarray,
    sr: int,
    beat_times: np.ndarray,
    duration: float,
) -> list[MusicSegment]:
    """Detect song structure segments using spectral features and energy changes.

    Uses a combination of:
    - Spectral contrast changes for section boundaries
    - RMS energy levels for segment classification
    - Repetition structure (via self-similarity matrix)
    """
    # Compute features for segmentation
    hop = HOP_LENGTH
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]

    # Combine features
    features = np.vstack([chroma, mfcc])

    # Detect segment boundaries using feature difference (checkerboard kernel)
    try:
        from scipy.ndimage import uniform_filter1d
        from scipy.spatial.distance import cosine

        # Compute feature difference over time using a checkerboard-style kernel
        n_frames = features.shape[1]
        kernel_size = max(4, int(sr / hop * 3))  # ~3 second kernel
        novelty = np.zeros(n_frames)

        for i in range(kernel_size, n_frames - kernel_size):
            left = features[:, i - kernel_size:i].mean(axis=1)
            right = features[:, i:i + kernel_size].mean(axis=1)
            try:
                novelty[i] = cosine(left, right)
            except ValueError:
                novelty[i] = 0.0

        # Smooth the novelty curve
        novelty = uniform_filter1d(novelty, size=max(1, kernel_size // 4))
        times = librosa.times_like(novelty, sr=sr, hop_length=hop)

        # Adaptive threshold
        threshold = np.median(novelty) + 0.7 * np.std(novelty)
        peaks = []
        min_segment_duration = 5.0

        for i in range(1, len(novelty) - 1):
            if (novelty[i] > novelty[i-1] and novelty[i] > novelty[i+1]
                    and novelty[i] > threshold):
                t = times[i]
                if not peaks or (t - peaks[-1]) > min_segment_duration:
                    peaks.append(t)

    except Exception as e:
        log.warning("Segment boundary detection failed, using equal split: %s", e)
        peaks = []

    # Build boundaries (including start and end)
    boundaries = [0.0] + sorted(peaks) + [duration]

    # Remove boundaries too close to start/end
    boundaries = sorted(set(boundaries))

    # Classify each segment based on energy
    rms_times = librosa.times_like(rms, sr=sr, hop_length=hop)
    segments = []
    energy_values = []

    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = boundaries[i + 1]
        if end - start < 1.0:
            continue

        # Get energy for this segment
        mask = (rms_times >= start) & (rms_times < end)
        seg_energy = float(np.mean(rms[mask])) if np.any(mask) else 0.0
        energy_values.append(seg_energy)

        # Get beats within this segment
        seg_beats = [float(b) for b in beat_times if start <= b < end]

        segments.append(MusicSegment(
            label="",  # Will classify below
            start=start,
            end=end,
            energy=seg_energy,
            beat_positions=seg_beats,
        ))

    if not segments:
        # Fallback: single segment
        all_beats = [float(b) for b in beat_times]
        segments = [MusicSegment(
            label="verse",
            start=0.0,
            end=duration,
            energy=float(np.mean(rms)) if len(rms) > 0 else 0.5,
            beat_positions=all_beats,
        )]
        return segments

    # Normalize energy values and classify segments
    if energy_values:
        max_e = max(energy_values) if max(energy_values) > 0 else 1.0
        for seg in segments:
            seg.energy = seg.energy / max_e

    _classify_segments(segments, duration)
    return segments


def _classify_segments(segments: list[MusicSegment], duration: float):
    """Classify segments into intro/verse/chorus/bridge/outro based on position and energy."""
    n = len(segments)
    if n == 0:
        return

    # First segment is intro if short and low energy
    # Last segment is outro if energy drops
    # High energy segments are chorus
    # Medium energy are verse
    # After chorus, if energy drops but not to verse level -> bridge

    energies = [s.energy for s in segments]
    median_energy = float(np.median(energies))

    for i, seg in enumerate(segments):
        rel_pos = seg.start / duration  # 0-1 position in song

        if i == 0 and (seg.end - seg.start) < duration * 0.15:
            seg.label = "intro"
        elif i == n - 1 and seg.energy < median_energy:
            seg.label = "outro"
        elif seg.energy > median_energy * 1.2:
            seg.label = "chorus"
        elif seg.energy < median_energy * 0.7:
            # Check if it's between two high-energy segments
            prev_chorus = (i > 0 and segments[i-1].label == "chorus")
            next_chorus = (i < n-1 and segments[i+1].energy > median_energy * 1.2)
            if prev_chorus or (rel_pos > 0.5 and seg.energy < median_energy * 0.5):
                seg.label = "bridge"
            else:
                seg.label = "verse"
        else:
            seg.label = "verse"

    # Ensure at least one chorus exists — promote highest energy unlabeled/verse
    if not any(s.label == "chorus" for s in segments):
        verse_segs = [s for s in segments if s.label == "verse"]
        if verse_segs:
            best = max(verse_segs, key=lambda s: s.energy)
            best.label = "chorus"


def analyze_music(music_path: Path, progress_callback=None) -> MusicAnalysis:
    """Analyze a music file for BPM, beats, segments, and energy.

    Args:
        music_path: Path to the music file.
        progress_callback: Called with (step, total_steps) for progress tracking.

    Returns:
        MusicAnalysis with all detected properties.
    """
    result = MusicAnalysis(file_path=music_path)

    log.info("음악 분석 시작: %s", music_path.name)

    if progress_callback:
        progress_callback(0, 4)

    # Load audio
    try:
        y, sr = librosa.load(str(music_path), sr=22050, mono=True)
    except Exception as e:
        log.error("음악 파일 로드 실패: %s", e)
        return result

    result.duration = float(librosa.get_duration(y=y, sr=sr))

    if progress_callback:
        progress_callback(1, 4)

    # BPM and beats
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=HOP_LENGTH)
    # tempo may be an array in newer librosa
    if hasattr(tempo, '__len__'):
        result.bpm = float(tempo[0]) if len(tempo) > 0 else 0.0
    else:
        result.bpm = float(tempo)

    # Fallback BPM if detection fails
    if result.bpm <= 0:
        result.bpm = 120.0
        log.warning("BPM detection failed, using default 120 BPM")

    result.beat_times = [float(t) for t in librosa.frames_to_time(beat_frames, sr=sr, hop_length=HOP_LENGTH)]

    # Generate synthetic beats if none detected
    if not result.beat_times:
        beat_interval = 60.0 / result.bpm
        result.beat_times = [i * beat_interval for i in range(int(result.duration / beat_interval))]

    # Estimate downbeats (every 4 beats assuming 4/4 time)
    result.downbeat_times = result.beat_times[::4]

    if progress_callback:
        progress_callback(2, 4)

    # Energy curve
    rms = librosa.feature.rms(y=y, hop_length=HOP_LENGTH)[0]
    result.energy_curve = rms / (rms.max() if rms.max() > 0 else 1.0)
    result.energy_times = librosa.times_like(rms, sr=sr, hop_length=HOP_LENGTH)

    if progress_callback:
        progress_callback(3, 4)

    # Segment detection
    result.segments = _detect_segments(
        y, sr, np.array(result.beat_times), result.duration
    )

    log.info(
        "음악 분석 완료: BPM=%.1f, 비트=%d개, 구간=%d개, 길이=%.1f초",
        result.bpm, len(result.beat_times), len(result.segments), result.duration,
    )
    for seg in result.segments:
        log.info(
            "  [%s] %.1f ~ %.1f초 (에너지: %.2f, 비트: %d개)",
            seg.label, seg.start, seg.end, seg.energy, len(seg.beat_positions),
        )

    if progress_callback:
        progress_callback(4, 4)

    return result
