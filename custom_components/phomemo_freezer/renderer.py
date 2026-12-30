from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
import unicodedata

from PIL import Image, ImageDraw, ImageFont
import qrcode

_LOGGER = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Normalize Unicode to NFC so German umlauts (ä, ö, ü, ß) render reliably."""
    return unicodedata.normalize("NFC", text)


def _load_font(
    bold: bool, size: int
) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load a UTF-8/Latin-1 capable TrueType font with clear strokes for thermal printing."""
    bundled_dir = Path(__file__).parent / "fonts"
    candidates = (
        [
            str(bundled_dir / "DejaVuSans-Bold.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        if bold
        else [
            str(bundled_dir / "DejaVuSans.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    )

    for path in candidates:
        if not Path(path).exists():
            continue
        try:
            return ImageFont.truetype(path, size, encoding="unic")
        except OSError:
            continue

    _LOGGER.warning(
        "Keine TrueType-Schriftart gefunden – nutze Pillow-Standard-Bitmap-Font (Umlaute können abweichen)."
    )
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _truncate_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    max_width: int,
) -> str:
    text = _normalize_text(text)
    if draw.textlength(text, font=font) <= max_width:
        return text
    ellipsis = "..."
    trimmed = text
    while trimmed and draw.textlength(trimmed + ellipsis, font=font) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + ellipsis) if trimmed else ellipsis


def _wrap_title(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    max_width: int,
    max_lines: int = 2,
) -> list[str]:
    text = _normalize_text(text)
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines - 1:
                break

    used_words = sum(len(line.split()) for line in lines)
    remainder = " ".join(words[used_words:])
    if remainder:
        lines.append(_truncate_text(draw, remainder, font, max_width))
    return lines[:max_lines]


def build_label(label_data: dict[str, Any], output_dir: Path) -> Path:
    """Render a crisp, high-contrast 1-bit freezer label PNG with dynamic sizing."""
    output_dir.mkdir(parents=True, exist_ok=True)

    width_mm = max(20, int(label_data.get("width_mm", 40)))
    height_mm = max(15, int(label_data.get("height_mm", 30)))
    dpi = max(100, int(label_data.get("dpi", 203)))

    width_px = round(width_mm * dpi / 25.4)
    height_px = round(height_mm * dpi / 25.4)

    # Scale factor relative to the reference 40x30 mm @ 203 DPI label (320x240 px)
    scale_w = width_px / 320.0
    scale_h = height_px / 240.0
    scale = min(scale_w, scale_h)

    def sc(val: float, minimum: int = 1) -> int:
        return max(minimum, round(val * scale))

    # Render in grayscale first without anti-aliasing artifacts, then hard-threshold to 1-bit
    img_gray = Image.new("L", (width_px, height_px), color=255)
    draw = ImageDraw.Draw(img_gray)

    # Outer rounded frame
    pad = sc(4, 2)
    border_w = max(2, sc(2, 2))
    radius = sc(10, 4)
    draw.rounded_rectangle(
        (pad, pad, width_px - pad - 1, height_px - pad - 1),
        radius=radius,
        outline=0,
        width=border_w,
    )

    # Top header bar (inverted black bar with crisp white text)
    header_h = sc(30, 18)
    draw.rounded_rectangle(
        (pad, pad, width_px - pad - 1, pad + header_h),
        radius=radius,
        fill=0,
        outline=0,
    )
    draw.rectangle(
        (pad, pad + header_h - sc(10, 4), width_px - pad - 1, pad + header_h),
        fill=0,
    )

    # Use slightly larger, bolder fonts for crisp readability on thermal paper
    font_header = _load_font(bold=True, size=sc(15, 10))
    font_title = _load_font(bold=True, size=sc(26, 14))
    font_meta_bold = _load_font(bold=True, size=sc(16, 10))
    font_meta = _load_font(bold=True, size=sc(16, 10))
    font_hint = _load_font(bold=False, size=sc(12, 8))

    item_id = _normalize_text(str(label_data.get("item_id", "")).strip())
    name = _normalize_text(str(label_data.get("name", "")).strip())
    freeze_date = _normalize_text(str(label_data.get("freeze_date", "")).strip())
    compartment = _normalize_text(str(label_data.get("compartment", "")).strip())
    qr_active = str(label_data.get("qr_active", "")).strip()

    # Header content: Category on left, ID on right
    side_pad = sc(12, 6)
    draw.text((side_pad, pad + sc(6, 3)), "TIEFKÜHLER", fill=255, font=font_header)
    id_text = f"#{item_id}" if item_id else ""
    if id_text:
        id_w = draw.textlength(id_text, font=font_header)
        draw.text((width_px - side_pad - id_w, pad + sc(6, 3)), id_text, fill=255, font=font_header)

    # Content area coordinates (no action badge below QR -> larger, easier-to-scan QR)
    content_top = pad + header_h + sc(10, 5)
    avail_h = height_px - content_top - pad - sc(10, 5)
    qr_box_size = min(avail_h, round(width_px * 0.40))
    qr_x = width_px - side_pad - qr_box_size
    qr_y = content_top + (avail_h - qr_box_size) // 2

    text_x = side_pad
    div_x = qr_x - sc(8, 4)
    max_text_w = div_x - text_x - sc(6, 3)

    # Vertical dashed divider between text and QR area
    dash_step = sc(8, 4)
    dash_len = sc(4, 2)
    for y in range(content_top, height_px - pad - sc(8, 4), dash_step):
        draw.line(
            (div_x, y, div_x, min(y + dash_len, height_px - pad - sc(8, 4))),
            fill=0,
            width=1,
        )

    # Product title (up to 2 lines, bold, high contrast)
    title_lines = _wrap_title(draw, name or "Artikel", font_title, max_text_w, max_lines=2)
    y_cursor = content_top + sc(2, 1)
    line_step = sc(29, 15)
    for line in title_lines:
        draw.text((text_x, y_cursor), line, fill=0, font=font_title)
        y_cursor += line_step

    # Thin horizontal rule under title
    rule_y = max(y_cursor + sc(5, 3), content_top + sc(62, 30))
    draw.line((text_x, rule_y, div_x - sc(8, 4), rule_y), fill=0, width=max(1, sc(2, 1)))

    # Meta information (Date & Compartment)
    meta_y = rule_y + sc(10, 5)
    meta_step = sc(24, 13)
    if freeze_date:
        label_txt = "Datum:"
        lw = draw.textlength(label_txt, font=font_meta_bold) + sc(6, 3)
        draw.text((text_x, meta_y), label_txt, fill=0, font=font_meta_bold)
        draw.text(
            (text_x + lw, meta_y),
            _truncate_text(draw, freeze_date, font_meta, max_text_w - lw),
            fill=0,
            font=font_meta,
        )
        meta_y += meta_step

    if compartment:
        label_txt = "Fach:"
        lw = draw.textlength(label_txt, font=font_meta_bold) + sc(6, 3)
        draw.text((text_x, meta_y), label_txt, fill=0, font=font_meta_bold)
        draw.text(
            (text_x + lw, meta_y),
            _truncate_text(draw, compartment, font_meta, max_text_w - lw),
            fill=0,
            font=font_meta,
        )
        meta_y += meta_step

    # Subtle footer hint if enough vertical space remains
    hint_y = height_px - pad - sc(22, 12)
    if hint_y > meta_y + sc(4, 2):
        draw.text(
            (text_x, hint_y),
            f"{width_mm}x{height_mm} mm • M220",
            fill=0,
            font=font_hint,
        )

    # QR code with subtle rounded border (no "ENTNEHMEN" badge)
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=1,
    )
    qr.add_data(qr_active)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("L")
    inner_qr = qr_box_size - sc(8, 4)
    qr_img = qr_img.resize((inner_qr, inner_qr), resample=Image.NEAREST)

    draw.rounded_rectangle(
        (qr_x, qr_y, qr_x + qr_box_size, qr_y + qr_box_size),
        radius=sc(6, 3),
        outline=0,
        width=max(1, sc(2, 1)),
    )
    img_gray.paste(qr_img, (qr_x + sc(4, 2), qr_y + sc(4, 2)))

    # Crisp 1-bit conversion with threshold so thermal printers get pure black/white
    img_bw = img_gray.point(lambda p: 255 if p > 150 else 0, mode="1")

    out_file = output_dir / f"{item_id}.png"
    img_bw.save(out_file)
    return out_file
