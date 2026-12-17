"""Shared style labels and direction mappings for the bidirectional experiment."""

STYLE_NAMES = {0: "polished", 1: "rough"}
REVIEW_FLAGS = ("a0_to_a1_content", "a1_to_a2_content",
                "a1_has_target_style", "a2_has_target_style")
DESIGN = "bidirectional_style_rewrite"


def direction(original_style):
    """Return the intended styles and contrast roles without relabelling data."""
    if type(original_style) is not int or original_style not in STYLE_NAMES:
        raise ValueError("Original style must be integer 0 (polished) or 1 (rough).")
    return {
        "original_group": "originally_" + STYLE_NAMES[original_style],
        "a1_style": 1 - original_style,
        "a2_style": original_style,
        "rough_variant": "a1" if original_style == 0 else "a2",
        "polished_variant": "a2" if original_style == 0 else "a1",
    }
