"""KidsClip AutoEditor — Entry point.

One-click automatic video editor for kids YouTube content.
Built by SPINAI.
"""

import sys
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from utils.logger import setup_logger
from utils.ffmpeg_utils import check_ffmpeg


def main():
    log = setup_logger("kidsclip")

    # Pre-flight check
    if not check_ffmpeg():
        log.error("FFmpeg가 설치되어 있지 않습니다!")
        try:
            import tkinter.messagebox as mb
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            mb.showerror(
                "FFmpeg 필요",
                "FFmpeg가 설치되어 있지 않습니다.\n\n"
                "https://ffmpeg.org/download.html 에서 다운로드하거나\n"
                "설치 프로그램에 포함된 FFmpeg를 PATH에 추가해주세요.",
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)

    log.info("KidsClip AutoEditor v1.0 시작")

    # Launch GUI
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")

    from gui.app import KidsClipApp
    app = KidsClipApp()
    app.mainloop()


if __name__ == "__main__":
    main()
