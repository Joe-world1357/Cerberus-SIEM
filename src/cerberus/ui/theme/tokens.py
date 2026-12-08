"""Design tokens derived from the Cerberus implementation board.

The reference design is a dense security-operations console: near-black navy
backgrounds, layered panels with one-pixel borders, uppercase micro-labels, a single
blue accent, and semantic severity colors. Widgets read colors through QSS dynamic
properties so switching themes re-polishes without rebuilding any page.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.enums import Severity


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    display_name: str

    background: str
    surface: str
    surface_alt: str
    surface_raised: str
    border: str
    border_strong: str

    text: str
    text_muted: str
    text_dim: str

    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str

    success: str
    success_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str

    critical: str
    high: str
    medium: str
    low: str
    info: str
    info_soft: str

    sidebar: str
    sidebar_text: str
    sidebar_muted: str
    sidebar_active: str
    sidebar_border: str
    selection: str

    font_family: str = (
        '"Inter", "Segoe UI", "Ubuntu", "Noto Sans", "DejaVu Sans", sans-serif'
    )
    font_mono: str = '"JetBrains Mono", "Fira Code", "DejaVu Sans Mono", monospace'
    font_size: int = 13
    radius_sm: int = 4
    radius_md: int = 7
    radius_lg: int = 10

    def severity_color(self, severity: Severity) -> str:
        return {
            Severity.CRITICAL: self.critical,
            Severity.HIGH: self.high,
            Severity.MEDIUM: self.medium,
            Severity.LOW: self.low,
            Severity.INFO: self.info,
        }[severity]

    @property
    def other(self) -> Theme:
        return LIGHT if self.name == "dark" else DARK


DARK = Theme(
    name="dark",
    display_name="Dark",
    background="#050a14",
    surface="#0a1526",
    surface_alt="#0e1c31",
    surface_raised="#14253f",
    border="#182a44",
    border_strong="#27405f",
    text="#e6eefc",
    text_muted="#93a6c4",
    text_dim="#607594",
    accent="#2f6df6",
    accent_hover="#4b84ff",
    accent_soft="#0e2748",
    accent_text="#ffffff",
    success="#2ecc71",
    success_soft="#0b2b1d",
    warning="#f5a623",
    warning_soft="#32230a",
    danger="#ef3e5b",
    danger_soft="#38121c",
    critical="#f25767",
    high="#fb923c",
    medium="#f5c542",
    low="#38bdf8",
    info="#8fa3c0",
    info_soft="#17263c",
    sidebar="#060c18",
    sidebar_text="#e6eefc",
    sidebar_muted="#8094b4",
    sidebar_active="#1d4ed8",
    sidebar_border="#101e32",
    selection="#14335f",
)

LIGHT = Theme(
    name="light",
    display_name="Light",
    background="#eef2f8",
    surface="#ffffff",
    surface_alt="#f5f8fc",
    surface_raised="#eaf0f8",
    border="#d3dce8",
    border_strong="#b6c4d6",
    text="#0f1a2b",
    text_muted="#4d5f78",
    text_dim="#75869e",
    accent="#1d4ed8",
    accent_hover="#1e40af",
    accent_soft="#e3ecff",
    accent_text="#ffffff",
    success="#15803d",
    success_soft="#e3f6e8",
    warning="#a16207",
    warning_soft="#fdf1d8",
    danger="#dc2626",
    danger_soft="#fde8e8",
    critical="#be123c",
    high="#c2410c",
    medium="#a16207",
    low="#0369a1",
    info="#475569",
    info_soft="#e8edf4",
    sidebar="#0b1524",
    sidebar_text="#eef4ff",
    sidebar_muted="#8fa2bc",
    sidebar_active="#1d4ed8",
    sidebar_border="#16233a",
    selection="#d7e5fb",
)

THEMES: dict[str, Theme] = {DARK.name: DARK, LIGHT.name: LIGHT}

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 22,
    "2xl": 30,
}
