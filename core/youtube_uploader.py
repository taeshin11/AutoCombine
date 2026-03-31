"""YouTube upload module — uploads video as private/unlisted."""

import os
import json
import time
from pathlib import Path

from utils.logger import setup_logger

log = setup_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
API_SERVICE_NAME = "youtube"
API_VERSION = "v3"

# Credentials storage
_CREDS_DIR = Path.home() / ".kidsclip_autoeditor"
_TOKEN_FILE = _CREDS_DIR / "youtube_token.json"
_CLIENT_SECRET_FILE = _CREDS_DIR / "client_secret.json"


def has_client_secret() -> bool:
    """Check if YouTube OAuth client secret file exists."""
    return _CLIENT_SECRET_FILE.exists()


def get_client_secret_path() -> Path:
    return _CLIENT_SECRET_FILE


def save_client_secret(file_path: str | Path):
    """Copy client secret file to app config directory."""
    import shutil
    _CREDS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(file_path), str(_CLIENT_SECRET_FILE))
    log.info("YouTube client secret saved")


def _get_authenticated_service():
    """Get an authenticated YouTube service object."""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = None

    # Load existing token
    if _TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(_TOKEN_FILE), SCOPES)

    # Refresh or re-auth
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not _CLIENT_SECRET_FILE.exists():
                raise FileNotFoundError(
                    "YouTube client_secret.json 파일이 없습니다.\n"
                    "Google Cloud Console에서 OAuth 클라이언트를 생성하고\n"
                    f"client_secret.json 파일을 설정에서 등록해주세요."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(_CLIENT_SECRET_FILE), SCOPES
            )
            creds = flow.run_local_server(port=0)

        # Save token
        _CREDS_DIR.mkdir(parents=True, exist_ok=True)
        _TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return build(API_SERVICE_NAME, API_VERSION, credentials=creds)


def upload_video(
    video_path: str | Path,
    title: str = "",
    description: str = "",
    tags: list[str] | None = None,
    privacy: str = "private",
    category_id: str = "24",  # Entertainment
    progress_callback=None,
) -> tuple[bool, str]:
    """Upload a video to YouTube.

    Args:
        video_path: Path to the MP4 file.
        title: Video title.
        description: Video description.
        tags: List of tags.
        privacy: "private", "unlisted", or "public".
        category_id: YouTube category ID (24 = Entertainment).
        progress_callback: Called with (bytes_sent, total_bytes).

    Returns:
        (success, video_id_or_error_message)
    """
    from googleapiclient.http import MediaFileUpload

    video_path = Path(video_path)
    if not video_path.exists():
        return False, f"파일을 찾을 수 없습니다: {video_path}"

    if not title:
        title = video_path.stem

    body = {
        "snippet": {
            "title": title,
            "description": description or f"Created with KidsClip AutoEditor by SPINAI",
            "tags": tags or ["kids", "animation", "music video"],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": True,
        },
    }

    try:
        youtube = _get_authenticated_service()

        media = MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=10 * 1024 * 1024,  # 10MB chunks
        )

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        log.info("YouTube 업로드 시작: %s (%s)", title, privacy)

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status and progress_callback:
                progress_callback(
                    int(status.resumable_progress),
                    int(status.total_size or video_path.stat().st_size),
                )

        video_id = response.get("id", "")
        video_url = f"https://youtu.be/{video_id}"
        log.info("YouTube 업로드 완료: %s", video_url)
        return True, video_id

    except FileNotFoundError as e:
        return False, str(e)
    except Exception as e:
        error_msg = str(e)
        if "quotaExceeded" in error_msg:
            return False, "YouTube API 할당량이 초과되었습니다. 내일 다시 시도해주세요."
        elif "forbidden" in error_msg.lower():
            return False, "YouTube 업로드 권한이 없습니다. OAuth 인증을 다시 해주세요."
        log.error("YouTube 업로드 실패: %s", e)
        return False, f"업로드 실패: {error_msg[:200]}"


def check_auth_status() -> tuple[bool, str]:
    """Check if YouTube authentication is valid."""
    if not _CLIENT_SECRET_FILE.exists():
        return False, "client_secret.json 파일이 없습니다."

    if not _TOKEN_FILE.exists():
        return False, "YouTube 로그인이 필요합니다."

    try:
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file(str(_TOKEN_FILE), SCOPES)
        if creds.valid:
            return True, "YouTube 인증 완료"
        elif creds.expired and creds.refresh_token:
            return True, "YouTube 인증 완료 (갱신 가능)"
        return False, "YouTube 토큰이 만료되었습니다. 다시 로그인해주세요."
    except Exception as e:
        return False, f"인증 확인 실패: {str(e)[:100]}"
