"""Custom widgets for KidsClip AutoEditor."""

import customtkinter as ctk
from gui.styles import COLORS, FONT_BODY, FONT_SMALL, CORNER_RADIUS


class DropZone(ctk.CTkFrame):
    """Drag-and-drop area for folder selection."""

    def __init__(self, master, on_folder_selected=None, **kwargs):
        super().__init__(
            master,
            fg_color=COLORS["drop_zone_bg"],
            border_color=COLORS["drop_zone_border"],
            border_width=2,
            corner_radius=CORNER_RADIUS,
            **kwargs,
        )
        self._callback = on_folder_selected

        self._icon_label = ctk.CTkLabel(
            self,
            text="📁",
            font=("Segoe UI Emoji", 40),
            text_color=COLORS["accent_light"],
        )
        self._icon_label.pack(pady=(30, 5))

        self._text_label = ctk.CTkLabel(
            self,
            text="폴더를 여기에 드래그하세요",
            font=FONT_BODY,
            text_color=COLORS["text_secondary"],
        )
        self._text_label.pack(pady=(0, 5))

        self._or_label = ctk.CTkLabel(
            self,
            text="또는",
            font=FONT_SMALL,
            text_color=COLORS["text_muted"],
        )
        self._or_label.pack()

        self._browse_btn = ctk.CTkButton(
            self,
            text="폴더 선택",
            font=FONT_BODY,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            corner_radius=8,
            height=36,
            width=140,
            command=self._browse,
        )
        self._browse_btn.pack(pady=(8, 30))

    def _browse(self):
        from tkinter import filedialog
        folder = filedialog.askdirectory(title="영상과 음악이 있는 폴더를 선택하세요")
        if folder and self._callback:
            self._callback(folder)

    def set_folder(self, path: str):
        """Update display to show selected folder."""
        self._icon_label.configure(text="✅")
        self._text_label.configure(
            text=path,
            text_color=COLORS["success"],
        )
        self._browse_btn.configure(text="다른 폴더 선택")


class FileInfoPanel(ctk.CTkFrame):
    """Shows detected file counts and info."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color=COLORS["bg_card"],
            corner_radius=CORNER_RADIUS,
            **kwargs,
        )
        self._video_label = ctk.CTkLabel(
            self, text="", font=FONT_BODY, text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self._video_label.pack(fill="x", padx=15, pady=(12, 2))

        self._audio_label = ctk.CTkLabel(
            self, text="", font=FONT_BODY, text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self._audio_label.pack(fill="x", padx=15, pady=(2, 12))

        self.hide()

    def update_info(self, video_count: int, audio_name: str, audio_duration: float):
        minutes = int(audio_duration // 60)
        seconds = int(audio_duration % 60)
        self._video_label.configure(
            text=f"🎥  영상: {video_count}개 클립"
        )
        self._audio_label.configure(
            text=f"🎵  음악: {audio_name} ({minutes}:{seconds:02d})"
        )
        self.show()

    def show(self):
        self.pack(fill="x", padx=20, pady=(10, 0))

    def hide(self):
        self.pack_forget()


class ProgressPanel(ctk.CTkFrame):
    """Shows pipeline progress with step indicator and progress bar."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color=COLORS["bg_card"],
            corner_radius=CORNER_RADIUS,
            **kwargs,
        )
        self._step_label = ctk.CTkLabel(
            self, text="", font=FONT_BODY,
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self._step_label.pack(fill="x", padx=15, pady=(15, 5))

        self._progress_bar = ctk.CTkProgressBar(
            self,
            fg_color=COLORS["progress_bg"],
            progress_color=COLORS["accent"],
            corner_radius=6,
            height=12,
        )
        self._progress_bar.pack(fill="x", padx=15, pady=(0, 5))
        self._progress_bar.set(0)

        self._detail_label = ctk.CTkLabel(
            self, text="", font=FONT_SMALL,
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self._detail_label.pack(fill="x", padx=15, pady=(0, 15))

        self.hide()

    def update_progress(self, phase: int, total: int, name: str, overall: float):
        self._step_label.configure(text=f"단계 {phase}/{total}: {name}")
        self._progress_bar.set(overall)
        pct = int(overall * 100)
        self._detail_label.configure(text=f"{pct}% 완료")

    def show_complete(self, output_path: str):
        self._step_label.configure(
            text="✅ 완료!",
            text_color=COLORS["success"],
        )
        self._progress_bar.set(1.0)
        self._detail_label.configure(text=output_path)

    def show_error(self, message: str):
        self._step_label.configure(
            text="❌ 오류",
            text_color=COLORS["error"],
        )
        self._detail_label.configure(text=message)

    def show(self):
        self.pack(fill="x", padx=20, pady=(10, 0))

    def hide(self):
        self.pack_forget()

    def reset(self):
        self._step_label.configure(text="", text_color=COLORS["text_primary"])
        self._progress_bar.set(0)
        self._detail_label.configure(text="")
