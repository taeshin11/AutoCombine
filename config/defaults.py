"""Default configuration values for KidsClip AutoEditor."""

# App metadata
APP_NAME = "KidsClip AutoEditor"
APP_VERSION = "1.0.0"
BRAND = "SPINAI"
CONTACT_EMAIL = "spinaiceo@gmail.com"

# Supported file extensions
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".avi", ".mkv"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}

# Output settings
OUTPUT_DIR_NAME = "output"
OUTPUT_CODEC = "libx264"
OUTPUT_AUDIO_CODEC = "aac"
OUTPUT_FPS = 30
OUTPUT_PRESET = "medium"
OUTPUT_CRF = 18  # High quality

# Export presets
EXPORT_PRESETS = {
    "YouTube 1080p (권장)": {
        "resolution": "1080p",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 18,
        "preset": "medium",
        "ext": ".mp4",
        "audio_bitrate": "192k",
    },
    "YouTube 4K": {
        "resolution": "2160p",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 16,
        "preset": "slow",
        "ext": ".mp4",
        "audio_bitrate": "256k",
    },
    "YouTube 720p (경량)": {
        "resolution": "720p",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 22,
        "preset": "medium",
        "ext": ".mp4",
        "audio_bitrate": "128k",
    },
    "Instagram/TikTok 1080p": {
        "resolution": "1080p",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 20,
        "preset": "medium",
        "ext": ".mp4",
        "audio_bitrate": "192k",
    },
    "고화질 (최대 품질)": {
        "resolution": "original",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 12,
        "preset": "slow",
        "ext": ".mp4",
        "audio_bitrate": "320k",
    },
    "빠른 내보내기 (저용량)": {
        "resolution": "720p",
        "fps": 24,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 28,
        "preset": "ultrafast",
        "ext": ".mp4",
        "audio_bitrate": "128k",
    },
    "ProRes (편집용)": {
        "resolution": "original",
        "fps": 30,
        "codec": "prores_ks",
        "audio_codec": "pcm_s16le",
        "crf": None,
        "preset": None,
        "ext": ".mov",
        "audio_bitrate": None,
        "profile": "3",  # ProRes HQ
    },
    "사용자 지정": {
        "resolution": "custom",
        "fps": 30,
        "codec": "libx264",
        "audio_codec": "aac",
        "crf": 18,
        "preset": "medium",
        "ext": ".mp4",
        "audio_bitrate": "192k",
    },
}

RESOLUTION_MAP = {
    "original": None,
    "2160p": (3840, 2160),
    "1080p": (1920, 1080),
    "720p": (1280, 720),
    "480p": (854, 480),
}

# Video analysis
ANALYSIS_SAMPLE_FRAMES = 10  # Frames to sample per clip for analysis
OPTICAL_FLOW_STEP = 5        # Frame step for optical flow calculation
COLOR_CLUSTERS = 5           # Number of dominant colors to extract

# Audio analysis
HOP_LENGTH = 512
N_FFT = 2048

# Edit timing (in beats)
CUT_TIMING = {
    "intro": 8,      # beats per scene in intro
    "verse": 4,      # beats per scene in verse
    "chorus": 2,     # beats per scene in chorus
    "bridge": 4,     # beats per scene in bridge
    "outro": 8,      # beats per scene in outro
}

# Cut style multipliers
CUT_STYLE = {
    "fast": 0.5,
    "normal": 1.0,
    "slow": 2.0,
}

# Transition durations (seconds)
TRANSITIONS = {
    "fade_in": 1.0,
    "fade_out": 2.0,
    "cross_dissolve": 0.5,
    "cross_dissolve_long": 0.8,
    "flash_white": 0.3,
}

# Mood energy mapping
MOOD_ENERGY = {
    "calm": 0.2,
    "neutral": 0.5,
    "energetic": 0.8,
    "dramatic": 0.7,
}

# Segment-to-mood preference mapping
SEGMENT_MOOD_PREFERENCE = {
    "intro": ["calm", "neutral"],
    "verse": ["neutral", "calm"],
    "chorus": ["energetic", "dramatic"],
    "bridge": ["dramatic", "neutral"],
    "outro": ["calm", "neutral"],
}

# GUI
WINDOW_WIDTH = 700
WINDOW_HEIGHT = 850
THEME = "dark-blue"
