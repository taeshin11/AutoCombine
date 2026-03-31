"""Video scene analysis module using OpenCV."""

from pathlib import Path
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed

import cv2
import numpy as np
from sklearn.cluster import KMeans

from config.defaults import ANALYSIS_SAMPLE_FRAMES, OPTICAL_FLOW_STEP, COLOR_CLUSTERS
from utils.logger import setup_logger

log = setup_logger(__name__)


@dataclass
class SceneAnalysis:
    """Analysis result for a single video clip."""
    file_path: Path
    index: int
    brightness: float = 0.0          # 0-255
    dominant_colors: list = field(default_factory=list)  # List of RGB tuples
    motion_score: float = 0.0        # 0-1 normalized
    scene_cuts: list = field(default_factory=list)  # Timestamps of internal cuts
    mood: str = "neutral"            # calm / neutral / energetic / dramatic
    energy: float = 0.5              # 0-1 composite energy score
    duration: float = 0.0


def _sample_frames(cap: cv2.VideoCapture, n_frames: int) -> list[np.ndarray]:
    """Sample evenly-spaced frames from a video capture."""
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        return []
    indices = np.linspace(0, total - 1, n_frames, dtype=int)
    frames = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret:
            frames.append(frame)
    return frames


def _calc_brightness(frames: list[np.ndarray]) -> float:
    """Calculate average brightness across sampled frames."""
    if not frames:
        return 128.0
    brightnesses = []
    for frame in frames:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        brightnesses.append(float(np.mean(gray)))
    return float(np.mean(brightnesses))


def _extract_colors(frames: list[np.ndarray], n_colors: int = COLOR_CLUSTERS) -> list[tuple]:
    """Extract dominant colors using KMeans clustering."""
    if not frames:
        return [(128, 128, 128)]

    # Sample pixels from all frames
    pixels = []
    for frame in frames:
        small = cv2.resize(frame, (64, 64))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        pixels.append(rgb.reshape(-1, 3))

    all_pixels = np.vstack(pixels).astype(np.float32)

    # Subsample if too many
    if len(all_pixels) > 5000:
        idx = np.random.choice(len(all_pixels), 5000, replace=False)
        all_pixels = all_pixels[idx]

    # Clamp clusters to number of unique colors to avoid convergence warnings
    unique_colors = len(np.unique(all_pixels, axis=0))
    n = min(n_colors, len(all_pixels), max(1, unique_colors))
    kmeans = KMeans(n_clusters=n, n_init=3, random_state=42)
    kmeans.fit(all_pixels)

    colors = [tuple(int(c) for c in center) for center in kmeans.cluster_centers_]
    return colors


def _calc_motion(cap: cv2.VideoCapture, step: int = OPTICAL_FLOW_STEP) -> float:
    """Calculate motion intensity using optical flow."""
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    ret, prev_frame = cap.read()
    if not ret:
        return 0.0

    prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
    prev_gray = cv2.resize(prev_gray, (160, 90))

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    motion_values = []

    for i in range(step, total_frames, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ret, frame = cap.read()
        if not ret:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (160, 90))

        flow = cv2.calcOpticalFlowFarneback(
            prev_gray, gray, None,
            pyr_scale=0.5, levels=3, winsize=15,
            iterations=3, poly_n=5, poly_sigma=1.2, flags=0,
        )
        magnitude = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
        motion_values.append(float(np.mean(magnitude)))
        prev_gray = gray

    if not motion_values:
        return 0.0
    return float(np.mean(motion_values))


def _detect_scene_cuts(cap: cv2.VideoCapture, threshold: float = 30.0) -> list[float]:
    """Detect internal scene cuts within a clip via histogram difference."""
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    cuts = []

    ret, prev_frame = cap.read()
    if not ret:
        return cuts

    prev_hist = cv2.calcHist(
        [cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)],
        [0], None, [64], [0, 256],
    )

    frame_idx = 1
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        hist = cv2.calcHist(
            [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)],
            [0], None, [64], [0, 256],
        )
        diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CHISQR)
        if diff > threshold:
            cuts.append(frame_idx / fps)
        prev_hist = hist
        frame_idx += 1

    return cuts


def _determine_mood(brightness: float, motion: float, max_motion: float) -> tuple[str, float]:
    """Determine mood tag and energy score from brightness and motion."""
    # Normalize motion to 0-1
    norm_motion = min(motion / max(max_motion, 1.0), 1.0)
    norm_brightness = brightness / 255.0

    energy = 0.4 * norm_motion + 0.3 * norm_brightness + 0.3 * (norm_motion * norm_brightness)

    if energy < 0.3:
        mood = "calm"
    elif energy < 0.55:
        mood = "neutral"
    elif energy < 0.75:
        mood = "energetic"
    else:
        mood = "dramatic"

    return mood, float(energy)


def analyze_clip(video_path: Path, index: int) -> SceneAnalysis:
    """Analyze a single video clip for visual properties."""
    result = SceneAnalysis(file_path=video_path, index=index)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        log.error("영상을 열 수 없습니다: %s", video_path.name)
        return result

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        result.duration = total_frames / fps

        frames = _sample_frames(cap, ANALYSIS_SAMPLE_FRAMES)
        result.brightness = _calc_brightness(frames)
        result.dominant_colors = _extract_colors(frames)

        result.motion_score = _calc_motion(cap)
        result.scene_cuts = _detect_scene_cuts(cap)

    finally:
        cap.release()

    return result


def analyze_all_clips(
    video_files: list[Path],
    max_workers: int = 4,
    progress_callback=None,
) -> list[SceneAnalysis]:
    """Analyze all video clips in parallel.

    Returns list of SceneAnalysis in same order as input.
    """
    total = len(video_files)
    results = [None] * total
    completed = 0

    log.info("장면 분석 시작: %d개 클립", total)

    # Gather raw results first for motion normalization
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_to_idx = {
            pool.submit(analyze_clip, vf, i): i
            for i, vf in enumerate(video_files)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                log.error("장면 분석 에러: %s - %s", video_files[idx].name, e)
                results[idx] = SceneAnalysis(file_path=video_files[idx], index=idx)

            completed += 1
            if progress_callback:
                progress_callback(completed, total)

    # Normalize motion and assign moods
    max_motion = max((r.motion_score for r in results if r), default=1.0)
    for r in results:
        if r:
            r.mood, r.energy = _determine_mood(r.brightness, r.motion_score, max_motion)

    log.info("장면 분석 완료: %d개 클립", total)
    return results
