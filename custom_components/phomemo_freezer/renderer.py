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
    max_lines: int = 2,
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
                if current:
                    lines.append(current)
                    current = ""
                if len(lines) >= max_lines:
                    overflow = True
                    break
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


def _draw_meta_card(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    label: str,
    value: str,
    radius: int,
    border_w: int,
    header_h: int,
    header_font_size: int,
    value_start_size: int,
    value_min_size: int,
) -> None:
    """Draw a rounded card box with an inverted black header bar and centered value."""
    box_w = max(20, x2 - x1)
    box_h = max(24, y2 - y1)
    effective_radius = min(radius, box_h // 3, box_w // 4)
    effective_header_h = min(header_h, max(14, box_h // 2))

    # White body with rounded outer border
    draw.rounded_rectangle(
        (x1, y1, x2, y2),
        radius=effective_radius,
        fill=255,
        outline=0,
        width=border_w,
    )

    # Inverted black top header bar
    draw.rounded_rectangle(
        (x1, y1, x2, y1 + effective_header_h),
        radius=effective_radius,
        fill=0,
        outline=0,
    )
    square_top = min(effective_radius, max(2, effective_header_h // 3))
    draw.rectangle(
        (x1, y1 + effective_header_h - square_top, x2, y1 + effective_header_h),
        fill=0,
    )

    # Re-stroke outer border so rounded corners stay crisp
    draw.rounded_rectangle(
        (x1, y1, x2, y2),
        radius=effective_radius,
        outline=0,
        width=border_w,
    )

    # Header label (left-aligned, white on black)
    font_lbl, ok_lbl = _load_font(bold=True, size=header_font_size)
    lbl_pad_x = max(5, round(box_w * 0.07))
    lbl_txt = _normalize_text(label)
    lbl_txt = lbl_txt if ok_lbl else _replace_umlauts_fallback(lbl_txt)
    lbl_bbox = font_lbl.getbbox(lbl_txt)
    lbl_h = (lbl_bbox[3] - lbl_bbox[1]) if lbl_bbox else header_font_size
    lbl_y = y1 + max(1, (effective_header_h - lbl_h) // 2) - (lbl_bbox[1] if lbl_bbox else 0)
    draw.text((x1 + lbl_pad_x, lbl_y), lbl_txt, fill=255, font=font_lbl)

    # Value in lower white box (centered, dynamically fitted)
    body_top = y1 + effective_header_h
    body_h = max(10, y2 - body_top)
    inner_w = max(12, box_w - max(8, round(box_w * 0.12)))

    font_val, ok_val, fitted_val = _fit_single_line_font(
        draw=draw,
        text=value,
        bold=False,
        start_size=min(value_start_size, max(9, round(body_h * 0.62))),
        min_size=min(value_min_size, max(8, round(body_h * 0.42))),
        max_width=inner_w,
    )
    val_txt = fitted_val if ok_val else _replace_umlauts_fallback(fitted_val)
    val_w = _text_width(draw, val_txt, font_val)
    val_bbox = font_val.getbbox(val_txt)
    val_h = (val_bbox[3] - val_bbox[1]) if val_bbox else value_min_size
    val_x = x1 + (box_w - val_w) / 2.0
    val_y = body_top + (body_h - val_h) / 2.0 - (val_bbox[1] if val_bbox else 0)
    draw.text((val_x, val_y), val_txt, fill=0, font=font_val)


def build_label(label_data: dict[str, Any], output_dir: Path) -> Path:
    """Render a crisp, high-contrast 1-bit freezer label PNG with card-style meta boxes."""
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

    # Content area coordinates
    content_top = pad + header_h + sc(9, 5)
    content_bottom = height_px - pad - sc(8, 4)
    avail_h = max(24, content_bottom - content_top)

    qr_box_size = min(avail_h, round(width_px * 0.40))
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

    # Meta cards (Datum & Fach) side-by-side or stacked depending on available width
    meta_entries: list[tuple[str, str]] = []
    if freeze_date_raw:
        meta_entries.append(("Datum:", freeze_date_raw))
    if compartment_raw:
        meta_entries.append(("Fach:", compartment_raw))

    card_gap = sc(6, 3)
    card_border = max(2, sc(2, 2))
    card_radius = sc(7, 3)

    if len(meta_entries) == 2:
        card_h = sc(56, 34)
        max_title_h = max(sc(28, 18), avail_h - card_h - sc(8, 4))
    elif len(meta_entries) == 1:
        card_h = sc(54, 32)
        max_title_h = max(sc(34, 20), avail_h - card_h - sc(8, 4))
    else:
        card_h = 0
        max_title_h = avail_h

    font_title, ok_title, title_lines, line_step = _fit_title_layout(
        draw=draw,
        text=name_raw or "Artikel",
        start_size=sc(26, 14),
        min_size=sc(12, 9),
        max_width=max_text_w,
        max_height=max_title_h,
        max_lines=2 if meta_entries else 3,
    )

    y_cursor = content_top + sc(1, 1)
    for line in title_lines:
        rendered_line = line if ok_title else _replace_umlauts_fallback(line)
        draw.text((text_x, y_cursor), rendered_line, fill=0, font=font_title)
        y_cursor += line_step

    if meta_entries:
        cards_top = max(y_cursor + sc(5, 3), content_bottom - card_h)
        cards_bottom = content_bottom
        if cards_bottom - cards_top < sc(36, 24):
            cards_top = max(content_top + sc(18, 12), cards_bottom - sc(42, 26))

        if len(meta_entries) == 2:
            card_w = (max_text_w - card_gap) // 2
            # If cards are too narrow for both values, stack them vertically instead
            if card_w < sc(68, 42):
                half_h = max(22, (cards_bottom - cards_top - sc(4, 2)) // 2)
                for idx, (lbl, val) in enumerate(meta_entries):
                    cy1 = cards_top + idx * (half_h + sc(4, 2))
                    cy2 = cards_bottom if idx == 1 else (cy1 + half_h)
                    _draw_meta_card(
                        draw=draw,
                        x1=text_x,
                        y1=cy1,
                        x2=text_x + max_text_w,
                        y2=cy2,
                        label=lbl,
                        value=val,
                        radius=card_radius,
                        border_w=card_border,
                        header_h=max(14, half_h // 2),
                        header_font_size=sc(11, 8),
                        value_start_size=sc(15, 10),
                        value_min_size=sc(9, 8),
                    )
            else:
                for idx, (lbl, val) in enumerate(meta_entries):
                    cx1 = text_x + idx * (card_w + card_gap)
                    cx2 = (text_x + max_text_w) if idx == 1 else (cx1 + card_w)
                    _draw_meta_card(
                        draw=draw,
                        x1=cx1,
                        y1=cards_top,
                        x2=cx2,
                        y2=cards_bottom,
                        label=lbl,
                        value=val,
                        radius=card_radius,
                        border_w=card_border,
                        header_h=sc(20, 13),
                        header_font_size=sc(11, 8),
                        value_start_size=sc(16, 10),
                        value_min_size=sc(9, 8),
                    )
        else:
            lbl, val = meta_entries[0]
            _draw_meta_card(
                draw=draw,
                x1=text_x,
                y1=cards_top,
                x2=text_x + max_text_w,
                y2=cards_bottom,
                label=lbl,
                value=val,
                radius=card_radius,
                border_w=card_border,
                header_h=sc(20, 13),
                header_font_size=sc(11, 8),
                value_start_size=sc(17, 11),
                value_min_size=sc(9, 8),
            )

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
