from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
import qrcode


def build_label(label_data: dict[str, Any], output_dir: Path) -> Path:
    """Render a 1-bit freezer label PNG with QR code directly in Home Assistant."""
    output_dir.mkdir(parents=True, exist_ok=True)

    width_mm = int(label_data.get("width_mm", 40))
    height_mm = int(label_data.get("height_mm", 30))
    dpi = int(label_data.get("dpi", 203))

    width_px = round(width_mm * dpi / 25.4)
    height_px = round(height_mm * dpi / 25.4)

    img = Image.new("1", (width_px, height_px), color=1)
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22
        )
        font_body = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16
        )
    except OSError:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    margin = 10
    name = str(label_data.get("name", ""))
    freeze_date = str(label_data.get("freeze_date", ""))
    compartment = str(label_data.get("compartment", ""))
    item_id = str(label_data.get("item_id", ""))
    qr_active = str(label_data.get("qr_active", ""))

    draw.text((margin, 12), name[:16], fill=0, font=font_title)
    draw.text((margin, 52), f"Datum: {freeze_date}", fill=0, font=font_body)
    if compartment:
        draw.text((margin, 78), f"Fach: {compartment[:16]}", fill=0, font=font_body)
    draw.text((margin, 110), f"ID: {item_id}", fill=0, font=font_body)

    label_hint = "QR = Einlagern" if qr_active.startswith("FZ:IN:") else "QR = Entnehmen"
    draw.text((margin, 152), label_hint, fill=0, font=font_body)

    qr = qrcode.QRCode(border=1, box_size=4)
    qr.add_data(qr_active)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("1")
    qr_size = min(height_px - 20, 140)
    qr_img = qr_img.resize((qr_size, qr_size))
    img.paste(qr_img, (width_px - qr_size - margin, (height_px - qr_size) // 2))

    out_file = output_dir / f"{item_id}.png"
    img.save(out_file)
    return out_file
