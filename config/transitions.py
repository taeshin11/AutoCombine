"""Transition effect presets for different song segments."""

# Maps (from_segment, to_segment) -> transition type
SEGMENT_TRANSITIONS = {
    (None, "intro"): "fade_in",         # Start of video
    ("intro", "verse"): "cross_dissolve",
    ("verse", "verse"): "cross_dissolve",
    ("verse", "chorus"): "flash_white",
    ("chorus", "chorus"): "hard_cut",
    ("chorus", "verse"): "cross_dissolve_long",
    ("chorus", "bridge"): "cross_dissolve_long",
    ("bridge", "chorus"): "flash_white",
    ("bridge", "verse"): "cross_dissolve",
    ("outro", None): "fade_out",        # End of video
}

# Within-segment transition types
WITHIN_SEGMENT_TRANSITIONS = {
    "intro": "cross_dissolve",
    "verse": "cross_dissolve",
    "chorus": "hard_cut",
    "bridge": "cross_dissolve",
    "outro": "cross_dissolve",
}

# User-selectable transition modes
TRANSITION_MODES = {
    "auto": None,           # Use segment-based automatic transitions
    "cuts_only": "hard_cut",
    "dissolve_only": "cross_dissolve",
}
