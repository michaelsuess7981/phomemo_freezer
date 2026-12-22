from pathlib import Path
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont
import qrcode

OUTPUT_DIR = Path(os.getenv("LABEL_OUTPUT_DIR", "/data/labels"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Phomemo M220 Freezer Relay")


class LabelPayload(BaseModel):
    printer_model: str = "M220"
    bluetooth_mac: str = ""
    width_mm: int = 40
    height_mm: int = 30
    dpi: int = 203
    item_id: str
    name: str
    freeze_date: str
    compartment: str = ""
    qr_mode: str = "toggle"
    qr_active: str
    qr_in: str
    qr_out: str


def build_label(payload: LabelPayload) -> Path:
    width_px = round(payload.width_mm * payload.dpi / 25.4)
    height_px = round(payload.height_mm * payload.dpi / 25.4)

    img = Image.new("1", (width_px, height_px), color=1)
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except OSError:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    margin = 10
    draw.text((margin, 12), payload.name[:16], fill=0, font=font_title)
    draw.text((margin, 52), f"Datum: {payload.freeze_date}", fill=0, font=font_body)
    if payload.compartment:
        draw.text((margin, 78), f"Fach: {payload.compartment[:16]}", fill=0, font=font_body)
    draw.text((margin, 110), f"ID: {payload.item_id}", fill=0, font=font_body)

    label_hint = "QR = Einlagern" if payload.qr_active.startswith("FZ:IN:") else "QR = Entnehmen"
    draw.text((margin, 152), label_hint, fill=0, font=font_body)

    qr = qrcode.QRCode(border=1, box_size=4)
    qr.add_data(payload.qr_active)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("1")
    qr_size = min(height_px - 20, 140)
    qr_img = qr_img.resize((qr_size, qr_size))
    img.paste(qr_img, (width_px - qr_size - margin, (height_px - qr_size) // 2))

    out_file = OUTPUT_DIR / f"{payload.item_id}.png"
    img.save(out_file)
    return out_file


@app.post("/print")
def handle_print(payload: LabelPayload):
    try:
        png_path = build_label(payload)
        return {
            "status": "queued",
            "item_id": payload.item_id,
            "qr_active": payload.qr_active,
            "preview_file": str(png_path),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
