from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
import qrcode


def _load_font(bold: bool, size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _truncate_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    max_width: int,
) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    ellipsis = "…"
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
    """Render a polished 1-bit freezer label PNG (default 40x30 mm, 203 DPI)."""
    output_dir.mkdir(parents=True, exist_ok=True)

    width_mm = int(label_data.get("width_mm", 40))
    height_mm = int(label_data.get("height_mm", 30))
    dpi = int(label_data.get("dpi", 203))

    width_px = round(width_mm * dpi / 25.4)
    height_px = round(height_mm * dpi / 25.4)

    img = Image.new("1", (width_px, height_px), color=1)
    draw = ImageDraw.Draw(img)

    # Outer rounded frame for crisp thermal-label look
    pad = 4
    draw.rounded_rectangle(
        (pad, pad, width_px - pad - 1, height_px - pad - 1),
        radius=12,
        outline=0,
        width=2,
    )

    # Top header bar (inverted black bar with white text)
    header_h = 30
    draw.rounded_rectangle(
        (pad, pad, width_px - pad - 1, pad + header_h),
        radius=12,
        fill=0,
        outline=0,
    )
    draw.rectangle(
        (pad, pad + header_h - 10, width_px - pad - 1, pad + header_h),
        fill=0,
    )

    font_header = _load_font(bold=True, size=14)
    font_title = _load_font(bold=True, size=24)
    font_meta = _load_font(bold=False, size=15)
    font_meta_bold = _load_font(bold=True, size=15)
    font_badge = _load_font(bold=True, size=12)

    item_id = str(label_data.get("item_id", "")).strip()
    name = str(label_data.get("name", "")).strip()
    freeze_date = str(label_data.get("freeze_date", "")).strip()
    compartment = str(label_data.get("compartment", "")).strip()
    qr_active = str(label_data.get("qr_active", "")).strip()

    # Header content: Category on left, ID on right
    draw.text((14, pad + 7), "TIEFKÜHLER", fill=1, font=font_header)
    id_text = f"#{item_id}" if item_id else ""
    if id_text:
        id_w = draw.textlength(id_text, font=font_header)
        draw.text((width_px - 14 - id_w, pad + 7), id_text, fill=1, font=font_header)

    # Content area coordinates
    content_top = pad + header_h + 10
    qr_box_size = min(height_px - content_top - 42, 128)
    qr_x = width_px - 12 - qr_box_size
    qr_y = content_top + 2

    text_x = 14
    max_text_w = qr_x - text_x - 10

    # Vertical dashed divider between text and QR area
    div_x = qr_x - 7
    for y in range(content_top, height_px - 12, 8):
        draw.line((div_x, y, div_x, min(y + 4, height_px - 12)), fill=0, width=1)

    # Product title (up to 2 lines, bold, clean wrap)
    title_lines = _wrap_title(draw, name or "Artikel", font_title, max_text_w, max_lines=2)
    y_cursor = content_top + 2
    for line in title_lines:
        draw.text((text_x, y_cursor), line, fill=0, font=font_title)
        y_cursor += 27

    # Thin horizontal rule under title
    rule_y = max(y_cursor + 4, content_top + 58)
    draw.line((text_x, rule_y, div_x - 8, rule_y), fill=0, width=1)

    # Meta information (Date & Compartment)
    meta_y = rule_y + 9
    if freeze_date:
        draw.text((text_x, meta_y), "Datum:", fill=0, font=font_meta_bold)
        draw.text(
            (text_x + 56, meta_y),
            _truncate_text(draw, freeze_date, font_meta, max_text_w - 56),
            fill=0,
            font=font_meta,
        )
        meta_y += 22

    if compartment:
        draw.text((text_x, meta_y), "Fach:", fill=0, font=font_meta_bold)
        draw.text(
            (text_x + 44, meta_y),
            _truncate_text(draw, compartment, font_meta, max_text_w - 44),
            fill=0,
            font=font_meta,
        )
        meta_y += 22

    # QR code with subtle rounded border
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=1,
    )
    qr.add_data(qr_active)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("1")
    qr_img = qr_img.resize((qr_box_size - 6, qr_box_size - 6))

    draw.rounded_rectangle(
        (qr_x, qr_y, qr_x + qr_box_size, qr_y + qr_box_size),
        radius=6,
        outline=0,
        width=1,
    )
    img.paste(qr_img, (qr_x + 3, qr_y + 3))

    # Action pill badge directly below QR code
    badge_text = "EINLAGERN" if qr_active.startswith("FZ:IN:") else "ENTNEHMEN"
    badge_y1 = qr_y + qr_box_size + 6
    badge_y2 = badge_y1 + 22
    draw.rounded_rectangle(
        (qr_x, badge_y1, qr_x + qr_box_size, badge_y2),
        radius=5,
        fill=0,
    )
    bt_w = draw.textlength(badge_text, font=font_badge)
    draw.text(
        (qr_x + (qr_box_size - bt_w) / 2, badge_y1 + 4),
        badge_text,
        fill=1,
        font=font_badge,
    )

    # Bottom subtle hint on the left
    hint_y = height_px - 28
    draw.text(
        (text_x, hint_y),
        "Phomemo M220 • QR Scan",
        fill=0,
        font=_load_font(bold=False, size=11),
    )

    out_file = output_dir / f"{item_id}.png"
    img.save(out_file)
    return out_file
