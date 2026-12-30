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


def _font_supports_umlauts(
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> bool:
    """Check whether the loaded font actually has glyphs for German umlauts."""
    try:
        bbox = font.getbbox("ÄÖÜäöüß")
        return bool(bbox and (bbox[2] - bbox[0]) > 0)
    except Exception:
        return False


def _replace_umlauts_fallback(text: str) -> str:
    """Last-resort transliteration only if no TrueType font is available."""
    return (
        text.replace("Ä", "Ae")
        .replace("Ö", "Oe")
        .replace("Ü", "Ue")
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
        .replace("•", "-")
    )


def _load_font(
    bold: bool, size: int
) -> tuple[ImageFont.ImageFont | ImageFont.FreeTypeFont, bool]:
    """Load a bundled or system TrueType font with verified German umlaut support."""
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
            font = ImageFont.truetype(path, size, encoding="unic")
            if _font_supports_umlauts(font):
                return font, True
        except OSError:
            continue

    _LOGGER.warning(
        "Keine TrueType-Schriftart mit Umlaut-Unterstützung gefunden – nutze Fallback."
    )
    try:
        return ImageFont.load_default(size=size), False
    except TypeError:
        return ImageFont.load_default(), False


def _text_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> float:
    try:
        return float(draw.textlength(text, font=font))
    except Exception:
        bbox = font.getbbox(text)
        return float(bbox[2] - bbox[0]) if bbox else 0.0


def _fit_single_line_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    bold: bool,
    start_size: int,
    min_size: int,
    max_width: int,
) -> tuple[ImageFont.ImageFont | ImageFont.FreeTypeFont, bool, str]:
    """Dynamically shrink font size so a single line fits without clipping."""
    text = _normalize_text(text)
    size = start_size
    font, supports_uni = _load_font(bold=bold, size=size)
    while size > min_size and _text_width(draw, text, font) > max_width:
        size -= 1
        font, supports_uni = _load_font(bold=bold, size=size)
    if _text_width(draw, text, font) <= max_width:
        return font, supports_uni, text

    ellipsis = "..."
    trimmed = text
    while trimmed and _text_width(draw, trimmed + ellipsis, font) > max_width:
        trimmed = trimmed[:-1]
    return font, supports_uni, (trimmed + ellipsis) if trimmed else ellipsis


def _fit_title_layout(
    draw: ImageDraw.ImageDraw,
    text: str,
    start_size: int,
    min_size: int,
    max_width: int,
    max_height: int,
    max_lines: int = 3,
) -> tuple[ImageFont.ImageFont | ImageFont.FreeTypeFont, bool, list[str], int]:
    """Dynamically choose font size and line wrapping so long titles never clip."""
    text = _normalize_text(text).strip() or "Artikel"
    words = text.split()

    for size in range(start_size, min_size - 1, -1):
        font, supports_uni = _load_font(bold=True, size=size)
        line_step = max(size + 3, round(size * 1.18))

        lines: list[str] = []
        current = ""
        overflow = False

        for word in words:
            if _text_width(draw, word, font) > max_width:
                # Word itself is longer than a line; flush current if needed
                if current:
                    lines.append(current)
                    current = ""
                if len(lines) >= max_lines:
                    overflow = True
                    break
                # Split long word into chunks that fit
                chunk = ""
                for ch in word:
                    cand = chunk + ch
                    if _text_width(draw, cand, font) <= max_width:
                        chunk = cand
                    else:
                        lines.append(chunk)
                        chunk = ch
                        if len(lines) >= max_lines:
                            overflow = True
                            break
                if overflow:
                    break
                current = chunk
                continue

            candidate = f"{current} {word}".strip() if current else word
            if _text_width(draw, candidate, font) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
                if len(lines) >= max_lines:
                    overflow = True
                    break

        if not overflow and current and len(lines) < max_lines:
            lines.append(current)

        total_h = len(lines) * line_step
        if not overflow and total_h <= max_height:
            return font, supports_uni, lines, line_step

    # Fallback at min_size: clamp to max_lines and truncate last line cleanly
    font, supports_uni = _load_font(bold=True, size=min_size)
    line_step = max(min_size + 3, round(min_size * 1.18))
    allowed_lines = max(1, min(max_lines, max_height // max(1, line_step)))

    lines = []
    current = ""
    idx = 0
    while idx < len(words):
        word = words[idx]
        candidate = f"{current} {word}".strip() if current else word
        if _text_width(draw, candidate, font) <= max_width:
            current = candidate
            idx += 1
        else:
            if current:
                lines.append(current)
                current = ""
            else:
                _, _, part = _fit_single_line_font(
                    draw, word, True, min_size, min_size, max_width
                )
                lines.append(part)
                idx += 1
            if len(lines) == allowed_lines:
                break

    if current and len(lines) < allowed_lines:
        lines.append(current)

    if idx < len(words) and lines:
        _, _, last_trunc = _fit_single_line_font(
            draw, f"{lines[-1]} ...", True, min_size, min_size, max_width
        )
        lines[-1] = last_trunc

    return font, supports_uni, lines[:allowed_lines], line_step


def build_label(label_data: dict[str, Any], output_dir: Path) -> Path:
    """Render a crisp, high-contrast 1-bit freezer label PNG with dynamic sizing."""
    output_dir.mkdir(parents=True, exist_ok=True)

    width_mm = max(20, int(label_data.get("width_mm", 40)))
    height_mm = max(15, int(label_data.get("height_mm", 30)))
    dpi = max(100, int(label_data.get("dpi", 203)))

    width_px = round(width_mm * dpi / 25.4)
    height_px = round(height_mm * dpi / 25.4)

    # Scale factor relative to the reference 40x30 mm @ 203 DPI label (320x240 px)
    scale = min(width_px / 320.0, height_px / 240.0)

    def sc(val: float, minimum: int = 1) -> int:
        return max(minimum, round(val * scale))

    # Render in grayscale first, then hard-threshold to 1-bit for crisp thermal output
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

    # Top header bar (inverted black bar with white text)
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

    font_header, ok_header = _load_font(bold=True, size=sc(15, 10))
    item_id_raw = _normalize_text(str(label_data.get("item_id", "")).strip())
    name_raw = _normalize_text(str(label_data.get("name", "")).strip())
    freeze_date_raw = _normalize_text(str(label_data.get("freeze_date", "")).strip())
    compartment_raw = _normalize_text(str(label_data.get("compartment", "")).strip())
    qr_active = str(label_data.get("qr_active", "")).strip()

    # Header content: Category on left, ID on right
    side_pad = sc(12, 6)
    header_title = (
        _normalize_text("TIEFKÜHLER")
        if ok_header
        else _replace_umlauts_fallback("TIEFKÜHLER")
    )
    draw.text((side_pad, pad + sc(6, 3)), header_title, fill=255, font=font_header)

    id_text = f"#{item_id_raw}" if item_id_raw else ""
    if id_text:
        id_text = id_text if ok_header else _replace_umlauts_fallback(id_text)
        id_w = _text_width(draw, id_text, font_header)
        draw.text(
            (width_px - side_pad - id_w, pad + sc(6, 3)),
            id_text,
            fill=255,
            font=font_header,
        )

    # Content area coordinates (no action badge, no footer hint -> maximum space)
    content_top = pad + header_h + sc(10, 5)
    content_bottom = height_px - pad - sc(8, 4)
    avail_h = max(24, content_bottom - content_top)

    qr_box_size = min(avail_h, round(width_px * 0.42))
    qr_x = width_px - side_pad - qr_box_size
    qr_y = content_top + (avail_h - qr_box_size) // 2

    text_x = side_pad
    div_x = qr_x - sc(8, 4)
    max_text_w = max(40, div_x - text_x - sc(6, 3))

    # Vertical dashed divider between text and QR area
    dash_step = sc(8, 4)
    dash_len = sc(4, 2)
    for y in range(content_top, content_bottom, dash_step):
        draw.line(
            (div_x, y, div_x, min(y + dash_len, content_bottom)),
            fill=0,
            width=1,
        )

    # Reserve space for meta rows (Datum & Fach) so long titles never overlap them
    meta_rows = (1 if freeze_date_raw else 0) + (1 if compartment_raw else 0)
    meta_font_size = sc(15, 10)
    meta_line_h = max(meta_font_size + 5, sc(22, 13))
    meta_block_h = meta_rows * meta_line_h + (sc(12, 6) if meta_rows else 0)
    max_title_h = max(sc(26, 16), avail_h - meta_block_h)

    font_title, ok_title, title_lines, line_step = _fit_title_layout(
        draw=draw,
        text=name_raw or "Artikel",
        start_size=sc(26, 14),
        min_size=sc(12, 9),
        max_width=max_text_w,
        max_height=max_title_h,
        max_lines=3,
    )

    y_cursor = content_top + sc(2, 1)
    for line in title_lines:
        rendered_line = line if ok_title else _replace_umlauts_fallback(line)
        draw.text((text_x, y_cursor), rendered_line, fill=0, font=font_title)
        y_cursor += line_step

    # Meta information (Date & Compartment) with dynamic font scaling so nothing clips
    rule_y = min(y_cursor + sc(4, 2), content_bottom - meta_block_h + sc(2, 1))
    if meta_rows:
        draw.line(
            (text_x, rule_y, div_x - sc(8, 4), rule_y),
            fill=0,
            width=max(1, sc(2, 1)),
        )
        meta_y = rule_y + sc(7, 4)

        def draw_meta_row(label: str, value: str, y_pos: int) -> None:
            font_lbl, ok_lbl = _load_font(bold=True, size=meta_font_size)
            lbl_txt = label if ok_lbl else _replace_umlauts_fallback(label)
            lbl_w = _text_width(draw, lbl_txt, font_lbl) + sc(5, 3)
            draw.text((text_x, y_pos), lbl_txt, fill=0, font=font_lbl)

            avail_val_w = max(20, max_text_w - lbl_w)
            font_val, ok_val, fitted_val = _fit_single_line_font(
                draw=draw,
                text=value,
                bold=True,
                start_size=meta_font_size,
                min_size=sc(9, 8),
                max_width=int(avail_val_w),
            )
            val_txt = fitted_val if ok_val else _replace_umlauts_fallback(fitted_val)
            draw.text((text_x + lbl_w, y_pos), val_txt, fill=0, font=font_val)

        if freeze_date_raw:
            draw_meta_row("Datum:", freeze_date_raw, meta_y)
            meta_y += meta_line_h

        if compartment_raw:
            draw_meta_row("Fach:", compartment_raw, meta_y)

    # QR code with subtle rounded border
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

    # Crisp 1-bit conversion with threshold for pure black/white thermal print
    img_bw = img_gray.point(lambda p: 255 if p > 150 else 0, mode="1")

    out_file = output_dir / f"{item_id_raw}.png"
    img_bw.save(out_file)
    return out_file
