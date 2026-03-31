"""Main application window for KidsClip AutoEditor."""

import sys
import threading
from pathlib import Path

import customtkinter as ctk

from gui.styles import (
    COLORS, FONT_TITLE, FONT_SUBTITLE, FONT_BODY, FONT_BUTTON,
    FONT_SMALL, CORNER_RADIUS, BUTTON_HEIGHT, PADDING,
)
from gui.widgets import DropZone, FileInfoPanel, ProgressPanel
from core.scanner import scan_folder
from core.renderer import RenderPipeline, PipelineProgress
from config.defaults import (
    APP_NAME, APP_VERSION, BRAND, CONTACT_EMAIL, WINDOW_WIDTH, WINDOW_HEIGHT,
)
from utils.logger import setup_logger
from utils.settings import get_setting, set_setting

log = setup_logger(__name__)


class KidsClipApp(ctk.CTk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        # Window setup
        self.title(f"{APP_NAME} — {BRAND}")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(600, 700)
        self.configure(fg_color=COLORS["bg_primary"])

        # State
        self._folder_path: str | None = None
        self._pipeline: RenderPipeline | None = None
        self._running = False
        self._saved_gemini_key = get_setting("gemini_api_key", "")

        self._build_ui()
        self._setup_dnd()

        # Show Gemini section if key was previously saved
        if self._gemini_toggle_var.get():
            self._on_gemini_toggle()

    def _build_ui(self):
        """Build the full UI layout."""
        # ── Header (fixed at top) ──
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=PADDING, pady=(PADDING, 5))

        ctk.CTkLabel(
            header,
            text=f"🎬 {APP_NAME}",
            font=FONT_TITLE,
            text_color=COLORS["text_primary"],
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text=BRAND,
            font=FONT_SUBTITLE,
            text_color=COLORS["accent_light"],
        ).pack(side="right")

        # ── Footer (fixed at bottom — pack before scrollable area) ──
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=PADDING, pady=(5, 10))

        ctk.CTkLabel(
            footer,
            text=f"{BRAND} \u00a9 2026  |  {CONTACT_EMAIL}  |  v{APP_VERSION}",
            font=FONT_SMALL,
            text_color=COLORS["text_muted"],
        ).pack()

        # ── Scrollable content area ──
        self._scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            scrollbar_button_color=COLORS["bg_card"],
            scrollbar_button_hover_color=COLORS["accent"],
        )
        self._scroll.pack(fill="both", expand=True, padx=5, pady=(0, 0))

        # ── Drop Zone ──
        self._drop_zone = DropZone(
            self._scroll,
            on_folder_selected=self._on_folder_selected,
            height=160,
        )
        self._drop_zone.pack(fill="x", padx=PADDING, pady=(5, 0))

        # ── File Info ──
        self._file_info = FileInfoPanel(self._scroll)

        # ── Options Panel ──
        self._options_frame = ctk.CTkFrame(
            self._scroll, fg_color=COLORS["bg_card"], corner_radius=CORNER_RADIUS,
        )

        options_title = ctk.CTkLabel(
            self._options_frame,
            text="편집 옵션",
            font=FONT_SUBTITLE,
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        options_title.pack(fill="x", padx=15, pady=(15, 10))

        # Cut style
        row1 = ctk.CTkFrame(self._options_frame, fg_color="transparent")
        row1.pack(fill="x", padx=15, pady=(0, 8))

        ctk.CTkLabel(
            row1, text="컷 스타일", font=FONT_BODY,
            text_color=COLORS["text_secondary"], width=100, anchor="w",
        ).pack(side="left")

        self._cut_style_var = ctk.StringVar(value="normal")
        self._cut_style = ctk.CTkSegmentedButton(
            row1,
            values=["fast", "normal", "slow"],
            variable=self._cut_style_var,
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_secondary"],
        )
        self._cut_style.pack(side="left", fill="x", expand=True, padx=(10, 0))

        # Transition mode
        row2 = ctk.CTkFrame(self._options_frame, fg_color="transparent")
        row2.pack(fill="x", padx=15, pady=(0, 8))

        ctk.CTkLabel(
            row2, text="전환 효과", font=FONT_BODY,
            text_color=COLORS["text_secondary"], width=100, anchor="w",
        ).pack(side="left")

        self._transition_var = ctk.StringVar(value="auto")
        self._transition = ctk.CTkSegmentedButton(
            row2,
            values=["auto", "cuts_only", "dissolve_only"],
            variable=self._transition_var,
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_secondary"],
        )
        self._transition.pack(side="left", fill="x", expand=True, padx=(10, 0))

        # Scene order
        row3 = ctk.CTkFrame(self._options_frame, fg_color="transparent")
        row3.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(
            row3, text="장면 순서", font=FONT_BODY,
            text_color=COLORS["text_secondary"], width=100, anchor="w",
        ).pack(side="left")

        self._order_var = ctk.StringVar(value="ai")
        self._order = ctk.CTkSegmentedButton(
            row3,
            values=["ai", "filename"],
            variable=self._order_var,
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_secondary"],
        )
        self._order.pack(side="left", fill="x", expand=True, padx=(10, 0))

        # ── Gemini API Section ──
        gemini_divider = ctk.CTkFrame(self._options_frame, fg_color=COLORS["border"], height=1)
        gemini_divider.pack(fill="x", padx=15, pady=(5, 10))

        gemini_header = ctk.CTkFrame(self._options_frame, fg_color="transparent")
        gemini_header.pack(fill="x", padx=15, pady=(0, 5))

        self._gemini_toggle_var = ctk.BooleanVar(value=bool(self._saved_gemini_key))
        self._gemini_toggle = ctk.CTkSwitch(
            gemini_header,
            text="Gemini AI 향상 모드",
            font=FONT_BODY,
            text_color=COLORS["text_primary"],
            fg_color=COLORS["bg_secondary"],
            progress_color=COLORS["accent"],
            variable=self._gemini_toggle_var,
            command=self._on_gemini_toggle,
        )
        self._gemini_toggle.pack(side="left")

        ctk.CTkLabel(
            gemini_header,
            text="(선택사항)",
            font=FONT_SMALL,
            text_color=COLORS["text_muted"],
        ).pack(side="left", padx=(8, 0))

        # Gemini key input area (hidden initially)
        self._gemini_frame = ctk.CTkFrame(self._options_frame, fg_color="transparent")

        self._gemini_desc = ctk.CTkLabel(
            self._gemini_frame,
            text="Gemini API 키를 입력하면 AI가 장면을 더 정확하게 분석합니다.",
            font=FONT_SMALL,
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self._gemini_desc.pack(fill="x", padx=0, pady=(0, 5))

        key_row = ctk.CTkFrame(self._gemini_frame, fg_color="transparent")
        key_row.pack(fill="x", pady=(0, 5))

        self._gemini_key_var = ctk.StringVar(value=self._saved_gemini_key)
        self._gemini_key_entry = ctk.CTkEntry(
            key_row,
            textvariable=self._gemini_key_var,
            placeholder_text="AIzaSy... (Google AI Studio에서 발급)",
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            show="*",
            height=32,
        )
        self._gemini_key_entry.pack(side="left", fill="x", expand=True)

        self._gemini_show_btn = ctk.CTkButton(
            key_row,
            text="👁",
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            hover_color=COLORS["accent_hover"],
            width=32,
            height=32,
            command=self._toggle_key_visibility,
        )
        self._gemini_show_btn.pack(side="left", padx=(5, 0))

        self._gemini_test_btn = ctk.CTkButton(
            key_row,
            text="확인",
            font=FONT_SMALL,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            width=50,
            height=32,
            command=self._test_gemini_key,
        )
        self._gemini_test_btn.pack(side="left", padx=(5, 0))

        self._gemini_status = ctk.CTkLabel(
            self._gemini_frame,
            text="",
            font=FONT_SMALL,
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self._gemini_status.pack(fill="x")

        # Bottom padding for options frame
        ctk.CTkFrame(self._options_frame, fg_color="transparent", height=5).pack()

        # ── Export Settings Section ──
        self._export_frame = ctk.CTkFrame(
            self._scroll, fg_color=COLORS["bg_card"], corner_radius=CORNER_RADIUS,
        )

        export_title = ctk.CTkLabel(
            self._export_frame, text="내보내기 설정",
            font=FONT_SUBTITLE, text_color=COLORS["text_primary"], anchor="w",
        )
        export_title.pack(fill="x", padx=15, pady=(12, 8))

        # Preset selector
        exp_row1 = ctk.CTkFrame(self._export_frame, fg_color="transparent")
        exp_row1.pack(fill="x", padx=15, pady=(0, 5))

        ctk.CTkLabel(
            exp_row1, text="프리셋", font=FONT_BODY,
            text_color=COLORS["text_secondary"], width=65, anchor="w",
        ).pack(side="left")

        from config.defaults import EXPORT_PRESETS
        preset_names = list(EXPORT_PRESETS.keys())
        self._export_preset_var = ctk.StringVar(value=preset_names[0])
        self._export_preset = ctk.CTkOptionMenu(
            exp_row1, variable=self._export_preset_var,
            values=preset_names,
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_hover_color=COLORS["accent"],
            height=30,
            command=self._on_export_preset_change,
        )
        self._export_preset.pack(side="left", fill="x", expand=True, padx=(5, 0))

        # Custom settings (shown when "사용자 지정" is selected)
        self._export_custom_frame = ctk.CTkFrame(self._export_frame, fg_color="transparent")

        # Resolution
        exp_res_row = ctk.CTkFrame(self._export_custom_frame, fg_color="transparent")
        exp_res_row.pack(fill="x", pady=(5, 3))

        ctk.CTkLabel(
            exp_res_row, text="해상도", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=55, anchor="w",
        ).pack(side="left")

        self._export_res_var = ctk.StringVar(value="1080p")
        ctk.CTkOptionMenu(
            exp_res_row, variable=self._export_res_var,
            values=["original", "2160p", "1080p", "720p", "480p"],
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"], width=100, height=26,
        ).pack(side="left", padx=(5, 15))

        ctk.CTkLabel(
            exp_res_row, text="FPS", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=30, anchor="w",
        ).pack(side="left")

        self._export_fps_var = ctk.StringVar(value="30")
        ctk.CTkOptionMenu(
            exp_res_row, variable=self._export_fps_var,
            values=["24", "30", "60"],
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"], width=60, height=26,
        ).pack(side="left", padx=(5, 0))

        # Quality / format
        exp_qual_row = ctk.CTkFrame(self._export_custom_frame, fg_color="transparent")
        exp_qual_row.pack(fill="x", pady=(3, 3))

        ctk.CTkLabel(
            exp_qual_row, text="품질", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=55, anchor="w",
        ).pack(side="left")

        self._export_quality_var = ctk.StringVar(value="높음")
        ctk.CTkSegmentedButton(
            exp_qual_row,
            values=["최고", "높음", "보통", "경량"],
            variable=self._export_quality_var,
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_secondary"],
        ).pack(side="left", fill="x", expand=True, padx=(5, 0))

        exp_fmt_row = ctk.CTkFrame(self._export_custom_frame, fg_color="transparent")
        exp_fmt_row.pack(fill="x", pady=(3, 5))

        ctk.CTkLabel(
            exp_fmt_row, text="포맷", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=55, anchor="w",
        ).pack(side="left")

        self._export_format_var = ctk.StringVar(value="MP4 (H.264)")
        ctk.CTkOptionMenu(
            exp_fmt_row, variable=self._export_format_var,
            values=["MP4 (H.264)", "MOV (ProRes)", "WebM (VP9)"],
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"], width=140, height=26,
        ).pack(side="left", padx=(5, 0))

        # Export info label
        self._export_info = ctk.CTkLabel(
            self._export_frame, text="", font=FONT_SMALL,
            text_color=COLORS["text_muted"], anchor="w",
        )
        self._export_info.pack(fill="x", padx=15, pady=(0, 10))
        self._update_export_info()

        # ── Watermark Section ──
        self._wm_frame = ctk.CTkFrame(
            self._scroll, fg_color=COLORS["bg_card"], corner_radius=CORNER_RADIUS,
        )

        wm_title = ctk.CTkLabel(
            self._wm_frame, text="워터마크 설정",
            font=FONT_SUBTITLE, text_color=COLORS["text_primary"], anchor="w",
        )
        wm_title.pack(fill="x", padx=15, pady=(12, 8))

        # Watermark file select
        wm_row1 = ctk.CTkFrame(self._wm_frame, fg_color="transparent")
        wm_row1.pack(fill="x", padx=15, pady=(0, 5))

        self._wm_path_var = ctk.StringVar(value=get_setting("watermark_path", ""))
        self._wm_path_entry = ctk.CTkEntry(
            wm_row1, textvariable=self._wm_path_var,
            placeholder_text="워터마크 이미지 (PNG 권장)",
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            border_color=COLORS["border"], text_color=COLORS["text_primary"],
            height=30,
        )
        self._wm_path_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            wm_row1, text="찾기", font=FONT_SMALL,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            width=50, height=30, command=self._browse_watermark,
        ).pack(side="left", padx=(5, 0))

        # Watermark options row
        wm_row2 = ctk.CTkFrame(self._wm_frame, fg_color="transparent")
        wm_row2.pack(fill="x", padx=15, pady=(0, 5))

        ctk.CTkLabel(
            wm_row2, text="위치", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=35, anchor="w",
        ).pack(side="left")

        self._wm_pos_var = ctk.StringVar(value=get_setting("watermark_position", "bottom_right"))
        self._wm_pos = ctk.CTkOptionMenu(
            wm_row2, variable=self._wm_pos_var,
            values=["top_left", "top_right", "bottom_left", "bottom_right", "center"],
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"], width=120, height=28,
        )
        self._wm_pos.pack(side="left", padx=(5, 15))

        ctk.CTkLabel(
            wm_row2, text="크기", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=35, anchor="w",
        ).pack(side="left")

        self._wm_scale_var = ctk.DoubleVar(value=get_setting("watermark_scale", 0.1))
        self._wm_scale = ctk.CTkSlider(
            wm_row2, from_=0.03, to=0.3, variable=self._wm_scale_var,
            fg_color=COLORS["bg_secondary"], progress_color=COLORS["accent"],
            width=100, height=16,
        )
        self._wm_scale.pack(side="left", padx=(5, 5))

        self._wm_scale_label = ctk.CTkLabel(
            wm_row2, text="10%", font=FONT_SMALL,
            text_color=COLORS["text_muted"], width=35,
        )
        self._wm_scale_label.pack(side="left")
        self._wm_scale_var.trace_add("write", lambda *_: self._wm_scale_label.configure(
            text=f"{int(self._wm_scale_var.get()*100)}%"
        ))

        # Opacity row
        wm_row3 = ctk.CTkFrame(self._wm_frame, fg_color="transparent")
        wm_row3.pack(fill="x", padx=15, pady=(0, 12))

        ctk.CTkLabel(
            wm_row3, text="투명도", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=45, anchor="w",
        ).pack(side="left")

        self._wm_opacity_var = ctk.DoubleVar(value=get_setting("watermark_opacity", 0.7))
        ctk.CTkSlider(
            wm_row3, from_=0.1, to=1.0, variable=self._wm_opacity_var,
            fg_color=COLORS["bg_secondary"], progress_color=COLORS["accent"],
            width=100, height=16,
        ).pack(side="left", padx=(5, 5))

        self._wm_opacity_label = ctk.CTkLabel(
            wm_row3, text="70%", font=FONT_SMALL,
            text_color=COLORS["text_muted"], width=35,
        )
        self._wm_opacity_label.pack(side="left")
        self._wm_opacity_var.trace_add("write", lambda *_: self._wm_opacity_label.configure(
            text=f"{int(self._wm_opacity_var.get()*100)}%"
        ))

        # ── Outro Video Section ──
        self._outro_frame = ctk.CTkFrame(
            self._scroll, fg_color=COLORS["bg_card"], corner_radius=CORNER_RADIUS,
        )

        outro_title_row = ctk.CTkFrame(self._outro_frame, fg_color="transparent")
        outro_title_row.pack(fill="x", padx=15, pady=(12, 8))

        ctk.CTkLabel(
            outro_title_row, text="엔딩 영상",
            font=FONT_SUBTITLE, text_color=COLORS["text_primary"], anchor="w",
        ).pack(side="left")

        ctk.CTkLabel(
            outro_title_row, text="(선택사항 - 영상 맨 뒤에 추가)",
            font=FONT_SMALL, text_color=COLORS["text_muted"],
        ).pack(side="left", padx=(8, 0))

        outro_row = ctk.CTkFrame(self._outro_frame, fg_color="transparent")
        outro_row.pack(fill="x", padx=15, pady=(0, 12))

        self._outro_path_var = ctk.StringVar(value=get_setting("outro_video_path", ""))
        self._outro_entry = ctk.CTkEntry(
            outro_row, textvariable=self._outro_path_var,
            placeholder_text="엔딩 영상 파일 (.mp4)",
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            border_color=COLORS["border"], text_color=COLORS["text_primary"],
            height=30,
        )
        self._outro_entry.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            outro_row, text="찾기", font=FONT_SMALL,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            width=50, height=30, command=self._browse_outro,
        ).pack(side="left", padx=(5, 0))

        ctk.CTkButton(
            outro_row, text="삭제", font=FONT_SMALL,
            fg_color=COLORS["error"], hover_color="#dc2626",
            width=50, height=30, command=lambda: self._outro_path_var.set(""),
        ).pack(side="left", padx=(5, 0))

        # ── YouTube Upload Section ──
        self._yt_frame = ctk.CTkFrame(
            self._scroll, fg_color=COLORS["bg_card"], corner_radius=CORNER_RADIUS,
        )

        yt_header = ctk.CTkFrame(self._yt_frame, fg_color="transparent")
        yt_header.pack(fill="x", padx=15, pady=(12, 8))

        self._yt_toggle_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            yt_header, text="YouTube 자동 업로드",
            font=FONT_BODY, text_color=COLORS["text_primary"],
            fg_color=COLORS["bg_secondary"], progress_color="#ff0000",
            variable=self._yt_toggle_var,
            command=self._on_yt_toggle,
        ).pack(side="left")

        ctk.CTkLabel(
            yt_header, text="(비공개)",
            font=FONT_SMALL, text_color=COLORS["text_muted"],
        ).pack(side="left", padx=(8, 0))

        # YouTube details (hidden initially)
        self._yt_detail_frame = ctk.CTkFrame(self._yt_frame, fg_color="transparent")

        # Title
        yt_title_row = ctk.CTkFrame(self._yt_detail_frame, fg_color="transparent")
        yt_title_row.pack(fill="x", pady=(0, 5))

        ctk.CTkLabel(
            yt_title_row, text="제목", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=50, anchor="w",
        ).pack(side="left")

        self._yt_title_var = ctk.StringVar(value="")
        ctk.CTkEntry(
            yt_title_row, textvariable=self._yt_title_var,
            placeholder_text="YouTube 영상 제목",
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            border_color=COLORS["border"], text_color=COLORS["text_primary"],
            height=30,
        ).pack(side="left", fill="x", expand=True)

        # Privacy
        yt_privacy_row = ctk.CTkFrame(self._yt_detail_frame, fg_color="transparent")
        yt_privacy_row.pack(fill="x", pady=(0, 5))

        ctk.CTkLabel(
            yt_privacy_row, text="공개설정", font=FONT_SMALL,
            text_color=COLORS["text_secondary"], width=50, anchor="w",
        ).pack(side="left")

        self._yt_privacy_var = ctk.StringVar(value="private")
        ctk.CTkSegmentedButton(
            yt_privacy_row,
            values=["private", "unlisted", "public"],
            variable=self._yt_privacy_var,
            font=FONT_SMALL,
            fg_color=COLORS["bg_secondary"],
            selected_color="#ff0000",
            selected_hover_color="#cc0000",
            unselected_color=COLORS["bg_secondary"],
        ).pack(side="left", fill="x", expand=True, padx=(5, 0))

        # OAuth setup
        yt_auth_row = ctk.CTkFrame(self._yt_detail_frame, fg_color="transparent")
        yt_auth_row.pack(fill="x", pady=(5, 0))

        ctk.CTkButton(
            yt_auth_row, text="OAuth 설정 (client_secret.json)",
            font=FONT_SMALL, fg_color=COLORS["bg_secondary"],
            hover_color=COLORS["accent_hover"],
            height=28, command=self._setup_youtube_oauth,
        ).pack(side="left")

        self._yt_auth_status = ctk.CTkLabel(
            yt_auth_row, text="", font=FONT_SMALL,
            text_color=COLORS["text_muted"],
        )
        self._yt_auth_status.pack(side="left", padx=(10, 0))

        # Bottom padding
        ctk.CTkFrame(self._yt_frame, fg_color="transparent", height=8).pack()

        # ── Action Button ──
        self._action_btn = ctk.CTkButton(
            self._scroll,
            text="🚀  영상 만들기",
            font=FONT_BUTTON,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            corner_radius=CORNER_RADIUS,
            height=BUTTON_HEIGHT,
            command=self._on_start,
            state="disabled",
        )

        # ── Progress ──
        self._progress_panel = ProgressPanel(self._scroll)

        # ── Open Output Button (hidden initially) ──
        self._open_btn = ctk.CTkButton(
            self._scroll,
            text="📂  결과물 폴더 열기",
            font=FONT_BODY,
            fg_color=COLORS["success"],
            hover_color="#38b86c",
            corner_radius=8,
            height=36,
            command=self._open_output,
        )

        # ── YouTube result (hidden initially) ──
        self._yt_result_label = ctk.CTkLabel(
            self._scroll, text="", font=FONT_BODY,
            text_color=COLORS["success"],
        )
    def _setup_dnd(self):
        """Set up drag-and-drop if tkinterdnd2 is available."""
        try:
            from tkinterdnd2 import DND_FILES
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass  # Folder browse button still works

    def _on_drop(self, event):
        """Handle drag-and-drop of a folder."""
        path = event.data.strip().strip("{}")
        if Path(path).is_dir():
            self._on_folder_selected(path)

    def _on_folder_selected(self, folder_path: str):
        """Handle folder selection."""
        self._folder_path = folder_path
        self._drop_zone.set_folder(folder_path)

        # Scan folder
        scan = scan_folder(folder_path)

        if scan.is_valid:
            self._file_info.update_info(
                scan.video_count,
                scan.music_file.name if scan.music_file else "없음",
                scan.music_duration,
            )
            self._options_frame.pack(fill="x", padx=PADDING, pady=(10, 0))
            self._export_frame.pack(fill="x", padx=PADDING, pady=(10, 0))
            self._wm_frame.pack(fill="x", padx=PADDING, pady=(10, 0))
            self._outro_frame.pack(fill="x", padx=PADDING, pady=(10, 0))
            self._yt_frame.pack(fill="x", padx=PADDING, pady=(10, 0))
            self._action_btn.configure(state="normal")
            self._action_btn.pack(fill="x", padx=PADDING, pady=(15, 0))
            self._progress_panel.hide()
            self._open_btn.pack_forget()
            self._yt_result_label.pack_forget()
        else:
            self._file_info.hide()
            self._options_frame.pack_forget()
            self._export_frame.pack_forget()
            self._wm_frame.pack_forget()
            self._outro_frame.pack_forget()
            self._yt_frame.pack_forget()
            self._action_btn.configure(state="disabled")
            self._action_btn.pack_forget()
            # Show errors
            self._progress_panel.show()
            self._progress_panel.show_error("\n".join(scan.errors))

    def _on_gemini_toggle(self):
        """Show/hide Gemini API key input."""
        if self._gemini_toggle_var.get():
            self._gemini_frame.pack(fill="x", padx=15, pady=(0, 5),
                                    in_=self._options_frame)
        else:
            self._gemini_frame.pack_forget()

    def _on_export_preset_change(self, value: str):
        """Handle export preset selection."""
        if value == "사용자 지정":
            self._export_custom_frame.pack(fill="x", padx=15, pady=(0, 0),
                                            in_=self._export_frame)
        else:
            self._export_custom_frame.pack_forget()
        self._update_export_info()

    def _update_export_info(self):
        """Update the export info label with current preset details."""
        from config.defaults import EXPORT_PRESETS
        preset_name = self._export_preset_var.get()
        preset = EXPORT_PRESETS.get(preset_name, {})
        if preset_name == "사용자 지정":
            self._export_info.configure(text="위 옵션에서 직접 설정하세요")
        else:
            res = preset.get("resolution", "original")
            fps = preset.get("fps", 30)
            codec = preset.get("codec", "libx264")
            crf = preset.get("crf", "N/A")
            ext = preset.get("ext", ".mp4")
            self._export_info.configure(
                text=f"  {res}  |  {fps}fps  |  {codec}  |  CRF {crf}  |  {ext}"
            )

    def _get_export_settings(self) -> dict:
        """Build export settings dict from current UI state."""
        from config.defaults import EXPORT_PRESETS
        preset_name = self._export_preset_var.get()

        if preset_name != "사용자 지정":
            return dict(EXPORT_PRESETS[preset_name])

        # Custom settings
        quality_map = {"최고": 12, "높음": 18, "보통": 23, "경량": 28}
        format_map = {
            "MP4 (H.264)": ("libx264", "aac", ".mp4", "192k", None),
            "MOV (ProRes)": ("prores_ks", "pcm_s16le", ".mov", None, "3"),
            "WebM (VP9)": ("libvpx-vp9", "libvorbis", ".webm", "192k", None),
        }
        fmt = format_map.get(self._export_format_var.get(), format_map["MP4 (H.264)"])

        return {
            "resolution": self._export_res_var.get(),
            "fps": int(self._export_fps_var.get()),
            "codec": fmt[0],
            "audio_codec": fmt[1],
            "ext": fmt[2],
            "audio_bitrate": fmt[3],
            "profile": fmt[4],
            "crf": quality_map.get(self._export_quality_var.get(), 18),
            "preset": "medium" if fmt[0] == "libx264" else None,
        }

    def _toggle_key_visibility(self):
        """Toggle API key show/hide."""
        current = self._gemini_key_entry.cget("show")
        if current == "*":
            self._gemini_key_entry.configure(show="")
            self._gemini_show_btn.configure(text="🔒")
        else:
            self._gemini_key_entry.configure(show="*")
            self._gemini_show_btn.configure(text="👁")

    def _test_gemini_key(self):
        """Test the Gemini API key."""
        key = self._gemini_key_var.get().strip()
        if not key:
            self._gemini_status.configure(
                text="API 키를 입력해주세요.",
                text_color=COLORS["warning"],
            )
            return

        self._gemini_status.configure(
            text="확인 중...",
            text_color=COLORS["text_muted"],
        )
        self._gemini_test_btn.configure(state="disabled")
        self.update()

        def _check():
            from core.gemini_analyzer import validate_api_key
            valid, msg = validate_api_key(key)
            self.after(0, _on_result, valid, msg)

        def _on_result(valid, msg):
            self._gemini_test_btn.configure(state="normal")
            if valid:
                self._gemini_status.configure(
                    text=f"✅ {msg}",
                    text_color=COLORS["success"],
                )
            else:
                self._gemini_status.configure(
                    text=f"❌ {msg}",
                    text_color=COLORS["error"],
                )

        threading.Thread(target=_check, daemon=True).start()

    def _browse_watermark(self):
        """Browse for watermark image file."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="워터마크 이미지 선택",
            filetypes=[("이미지", "*.png *.jpg *.jpeg *.webp *.bmp"), ("모든 파일", "*.*")],
        )
        if path:
            self._wm_path_var.set(path)
            set_setting("watermark_path", path)

    def _browse_outro(self):
        """Browse for outro video file."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="엔딩 영상 선택",
            filetypes=[("영상", "*.mp4 *.mov *.webm *.avi"), ("모든 파일", "*.*")],
        )
        if path:
            self._outro_path_var.set(path)
            set_setting("outro_video_path", path)

    def _on_yt_toggle(self):
        """Show/hide YouTube details."""
        if self._yt_toggle_var.get():
            self._yt_detail_frame.pack(fill="x", padx=15, pady=(0, 5),
                                       in_=self._yt_frame)
            self._check_yt_auth()
        else:
            self._yt_detail_frame.pack_forget()

    def _check_yt_auth(self):
        """Check YouTube authentication status."""
        try:
            from core.youtube_uploader import check_auth_status
            valid, msg = check_auth_status()
            color = COLORS["success"] if valid else COLORS["warning"]
            self._yt_auth_status.configure(text=msg, text_color=color)
        except Exception:
            self._yt_auth_status.configure(
                text="YouTube 모듈 로드 실패",
                text_color=COLORS["error"],
            )

    def _setup_youtube_oauth(self):
        """Set up YouTube OAuth by selecting client_secret.json."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Google OAuth client_secret.json 선택",
            filetypes=[("JSON", "*.json"), ("모든 파일", "*.*")],
        )
        if path:
            try:
                from core.youtube_uploader import save_client_secret
                save_client_secret(path)
                self._yt_auth_status.configure(
                    text="client_secret.json 등록 완료. 첫 업로드 시 브라우저 인증 필요.",
                    text_color=COLORS["success"],
                )
            except Exception as e:
                self._yt_auth_status.configure(
                    text=f"등록 실패: {e}",
                    text_color=COLORS["error"],
                )

    def _on_start(self):
        """Start the rendering pipeline."""
        if self._running or not self._folder_path:
            return

        self._running = True
        self._action_btn.configure(state="disabled", text="⏳  처리 중...")
        self._open_btn.pack_forget()
        self._yt_result_label.pack_forget()
        self._progress_panel.reset()
        self._progress_panel.show()

        # Get Gemini API key if enabled
        gemini_key = ""
        if self._gemini_toggle_var.get():
            gemini_key = self._gemini_key_var.get().strip()
            if gemini_key:
                set_setting("gemini_api_key", gemini_key)

        # Get watermark settings
        wm_path = self._wm_path_var.get().strip() or None
        if wm_path:
            set_setting("watermark_path", wm_path)
            set_setting("watermark_position", self._wm_pos_var.get())
            set_setting("watermark_scale", self._wm_scale_var.get())
            set_setting("watermark_opacity", self._wm_opacity_var.get())

        # Get outro path
        outro_path = self._outro_path_var.get().strip() or None
        if outro_path:
            set_setting("outro_video_path", outro_path)

        # Get export settings
        export_settings = self._get_export_settings()

        # Run pipeline in background thread
        self._pipeline = RenderPipeline(
            folder_path=self._folder_path,
            cut_style=self._cut_style_var.get(),
            transition_mode=self._transition_var.get(),
            scene_order=self._order_var.get(),
            gemini_api_key=gemini_key,
            watermark_path=wm_path,
            watermark_position=self._wm_pos_var.get(),
            watermark_scale=self._wm_scale_var.get(),
            watermark_opacity=self._wm_opacity_var.get(),
            outro_video_path=outro_path,
            export_settings=export_settings,
        )
        self._pipeline.set_progress_callback(self._on_progress)

        thread = threading.Thread(target=self._run_pipeline, daemon=True)
        thread.start()

    def _run_pipeline(self):
        """Execute pipeline (runs in background thread)."""
        try:
            success, message = self._pipeline.run()
            self.after(0, self._on_complete, success, message)
        except Exception as e:
            log.error("파이프라인 에러: %s", e)
            self.after(0, self._on_complete, False, str(e))

    def _on_progress(self, progress: PipelineProgress):
        """Called from pipeline thread — schedule UI update on main thread."""
        self.after(0, self._update_ui_progress, progress)

    def _update_ui_progress(self, progress: PipelineProgress):
        """Update progress UI (runs on main thread)."""
        self._progress_panel.update_progress(
            progress.phase,
            progress.total_phases,
            progress.phase_name,
            progress.overall,
        )

    def _on_complete(self, success: bool, message: str):
        """Called when pipeline finishes."""
        self._running = False
        self._action_btn.configure(state="normal", text="🚀  영상 만들기")

        if success:
            self._progress_panel.show_complete(message)
            self._output_path = message
            self._open_btn.pack(fill="x", padx=PADDING, pady=(10, 0))

            # YouTube upload if enabled
            if self._yt_toggle_var.get():
                self._start_youtube_upload(message)
        else:
            self._progress_panel.show_error(message)

    def _start_youtube_upload(self, video_path: str):
        """Start YouTube upload in background thread."""
        self._action_btn.configure(state="disabled", text="⏳  YouTube 업로드 중...")

        def _upload():
            try:
                from core.youtube_uploader import upload_video
                title = self._yt_title_var.get().strip()
                if not title:
                    title = Path(video_path).stem
                privacy = self._yt_privacy_var.get()

                ok, result = upload_video(
                    video_path=video_path,
                    title=title,
                    privacy=privacy,
                )
                self.after(0, self._on_upload_complete, ok, result)
            except Exception as e:
                self.after(0, self._on_upload_complete, False, str(e))

        threading.Thread(target=_upload, daemon=True).start()

    def _on_upload_complete(self, success: bool, result: str):
        """Called when YouTube upload finishes."""
        self._action_btn.configure(state="normal", text="🚀  영상 만들기")
        if success:
            url = f"https://youtu.be/{result}"
            self._yt_result_label.configure(
                text=f"YouTube 업로드 완료: {url}",
                text_color=COLORS["success"],
            )
            self._yt_result_label.pack(fill="x", padx=PADDING, pady=(5, 0))
        else:
            self._yt_result_label.configure(
                text=f"YouTube 업로드 실패: {result}",
                text_color=COLORS["error"],
            )
            self._yt_result_label.pack(fill="x", padx=PADDING, pady=(5, 0))

    def _open_output(self):
        """Open the output folder in file explorer."""
        if hasattr(self, "_output_path"):
            import subprocess
            folder = str(Path(self._output_path).parent)
            if sys.platform == "win32":
                subprocess.Popen(["explorer", folder])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
