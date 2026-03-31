"""Gemini API-powered scene analysis for enhanced mood/content matching."""

import base64
import time
from pathlib import Path
from dataclasses import dataclass

import cv2
import numpy as np

from utils.logger import setup_logger

log = setup_logger(__name__)

# Lazy-loaded client
_client = None
_model = None


def _get_model(api_key: str):
    """Initialize Gemini client lazily."""
    global _client, _model
    if _model is None:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        _model = genai.GenerativeModel("gemini-2.0-flash")
    return _model


def reset_client():
    """Reset the cached client (e.g., when API key changes)."""
    global _client, _model
    _client = None
    _model = None


@dataclass
class GeminiSceneResult:
    """Enhanced scene analysis from Gemini."""
    description: str = ""          # What's happening in the scene
    mood: str = "neutral"          # calm / neutral / energetic / dramatic
    energy: float = 0.5            # 0-1
    keywords: list[str] = None     # Content keywords
    suggested_segment: str = ""    # Best music segment: intro/verse/chorus/bridge/outro
    color_mood: str = ""           # warm / cool / vibrant / muted
    child_appeal: float = 0.5     # 0-1 how appealing to kids

    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []


def _extract_frame_as_base64(video_path: Path, time_sec: float = None) -> str:
    """Extract a frame from video and return as base64 JPEG."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return ""

    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

        if time_sec is not None:
            frame_idx = int(time_sec * fps)
        else:
            frame_idx = total_frames // 2  # Middle frame

        cap.set(cv2.CAP_PROP_POS_FRAMES, min(frame_idx, total_frames - 1))
        ret, frame = cap.read()
        if not ret:
            return ""

        # Resize for API efficiency
        h, w = frame.shape[:2]
        max_dim = 512
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)))

        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return base64.b64encode(buffer).decode("utf-8")
    finally:
        cap.release()


def _extract_frames_as_images(video_path: Path, n_frames: int = 3) -> list:
    """Extract multiple frames as PIL-compatible image data for Gemini."""
    import PIL.Image
    import io

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []

    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            return []

        indices = np.linspace(0, total_frames - 1, n_frames, dtype=int)
        images = []

        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if not ret:
                continue

            # Resize
            h, w = frame.shape[:2]
            max_dim = 512
            if max(h, w) > max_dim:
                scale = max_dim / max(h, w)
                frame = cv2.resize(frame, (int(w * scale), int(h * scale)))

            # Convert BGR to RGB
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = PIL.Image.fromarray(rgb)
            images.append(img)

        return images
    finally:
        cap.release()


SCENE_ANALYSIS_PROMPT = """이 키즈 유튜브 영상 클립의 프레임들을 분석해주세요.

다음 형식으로 정확하게 답변해주세요 (다른 텍스트 없이):

description: (한국어로 장면 설명, 1줄)
mood: (calm / neutral / energetic / dramatic 중 하나)
energy: (0.0~1.0 숫자)
keywords: (쉼표로 구분된 키워드 3~5개, 한국어)
suggested_segment: (intro / verse / chorus / bridge / outro 중 가장 어울리는 것)
color_mood: (warm / cool / vibrant / muted 중 하나)
child_appeal: (0.0~1.0 아이들에게 얼마나 매력적인지)

기준:
- calm: 느린 움직임, 부드러운 색감, 평화로운 장면
- energetic: 빠른 움직임, 밝은 색, 활동적인 장면
- dramatic: 강한 대비, 전환, 감정적 장면
- neutral: 위 카테고리에 해당하지 않는 일반적인 장면
"""


def _parse_response(text: str) -> GeminiSceneResult:
    """Parse Gemini's structured response into GeminiSceneResult."""
    result = GeminiSceneResult()

    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue

        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()

        if key == "description":
            result.description = value
        elif key == "mood":
            value = value.lower().strip()
            if value in ("calm", "neutral", "energetic", "dramatic"):
                result.mood = value
        elif key == "energy":
            try:
                result.energy = max(0.0, min(1.0, float(value)))
            except ValueError:
                pass
        elif key == "keywords":
            result.keywords = [k.strip() for k in value.split(",") if k.strip()]
        elif key == "suggested_segment":
            value = value.lower().strip()
            if value in ("intro", "verse", "chorus", "bridge", "outro"):
                result.suggested_segment = value
        elif key == "color_mood":
            value = value.lower().strip()
            if value in ("warm", "cool", "vibrant", "muted"):
                result.color_mood = value
        elif key == "child_appeal":
            try:
                result.child_appeal = max(0.0, min(1.0, float(value)))
            except ValueError:
                pass

    return result


def analyze_clip_with_gemini(
    video_path: Path,
    api_key: str,
    retry_count: int = 2,
) -> GeminiSceneResult | None:
    """Analyze a single clip using Gemini Vision API.

    Returns None if the API call fails.
    """
    model = _get_model(api_key)
    images = _extract_frames_as_images(video_path, n_frames=3)

    if not images:
        log.warning("Gemini: 프레임 추출 실패 - %s", video_path.name)
        return None

    for attempt in range(retry_count + 1):
        try:
            content = [SCENE_ANALYSIS_PROMPT] + images
            response = model.generate_content(content)

            if response and response.text:
                result = _parse_response(response.text)
                result.description = result.description or video_path.stem
                log.debug(
                    "Gemini 분석: %s -> mood=%s, energy=%.2f, segment=%s",
                    video_path.name, result.mood, result.energy, result.suggested_segment,
                )
                return result

        except Exception as e:
            if attempt < retry_count:
                log.warning("Gemini API 재시도 (%d/%d): %s", attempt + 1, retry_count, e)
                time.sleep(1.5 * (attempt + 1))
            else:
                log.error("Gemini API 실패: %s - %s", video_path.name, e)

    return None


def analyze_all_clips_with_gemini(
    video_files: list[Path],
    api_key: str,
    progress_callback=None,
) -> list[GeminiSceneResult | None]:
    """Analyze all clips with Gemini API (sequential to respect rate limits).

    Returns list of results in same order. None entries indicate failures.
    """
    total = len(video_files)
    results = []

    log.info("Gemini AI 장면 분석 시작: %d개 클립", total)

    for i, vf in enumerate(video_files):
        result = analyze_clip_with_gemini(vf, api_key)
        results.append(result)

        if progress_callback:
            progress_callback(i + 1, total)

        # Rate limiting: small delay between requests
        if i < total - 1:
            time.sleep(0.5)

    success_count = sum(1 for r in results if r is not None)
    log.info("Gemini 분석 완료: %d/%d 성공", success_count, total)
    return results


def validate_api_key(api_key: str) -> tuple[bool, str]:
    """Validate a Gemini API key by making a minimal test call.

    Returns (is_valid, message).
    """
    if not api_key or not api_key.strip():
        return False, "API 키가 비어있습니다."

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key.strip())
        model = genai.GenerativeModel("gemini-2.0-flash")
        response = model.generate_content("Say OK")
        if response and response.text:
            reset_client()  # Reset so it uses fresh config next time
            return True, "API 키가 유효합니다!"
        return False, "API 응답이 없습니다."
    except Exception as e:
        reset_client()
        err = str(e)
        if "API_KEY_INVALID" in err or "401" in err:
            return False, "API 키가 유효하지 않습니다."
        elif "429" in err or "quota" in err.lower():
            return True, "API 키 유효 (할당량 제한 주의)"
        return False, f"확인 실패: {err[:100]}"
