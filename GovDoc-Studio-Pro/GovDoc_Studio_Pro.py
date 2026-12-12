import base64
import io
import json
import os
import re
import sys
import threading
import urllib.request
import zipfile

# Prevent NoneType stdout/stderr crashes in PyInstaller --windowed mode
if sys.stdout is None:
    sys.stdout = io.StringIO()
if sys.stderr is None:
    sys.stderr = io.StringIO()

# Portable AI models folder setup with safe fallback for read-only directories
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _resolve_rembg_dir() -> str:
    preferred = os.path.join(BASE_DIR, "rembg_models")
    try:
        os.makedirs(preferred, exist_ok=True)
        probe = os.path.join(preferred, ".write_test")
        with open(probe, "wb") as f:
            f.write(b"1")
        os.remove(probe)
        return preferred
    except OSError:
        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        fallback = os.path.join(local_app, "GovDocStudioPro", "rembg_models")
        os.makedirs(fallback, exist_ok=True)
        return fallback


REMBG_HOME_DIR = _resolve_rembg_dir()

os.environ["REMBG_HOME"] = REMBG_HOME_DIR
os.environ["U2NET_HOME"] = REMBG_HOME_DIR

AI_MODEL_NAME = "u2net.onnx"
AI_MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx"
AI_MODEL_MIN_BYTES = 100_000_000  # ~176 MB

try:
    import webview
except ImportError:
    print("ERROR: pywebview not installed. Run: pip install pywebview")
    sys.exit(1)

try:
    from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageEnhance
except ImportError:
    print("ERROR: Pillow not installed. Run: pip install pillow")
    sys.exit(1)

try:
    import pymupdf
except ImportError:
    print("ERROR: PyMuPDF not installed. Run: pip install pymupdf")
    sys.exit(1)


LANCZOS = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
OPEN_DIALOG = getattr(getattr(webview, "FileDialog", webview), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
SAVE_DIALOG = getattr(getattr(webview, "FileDialog", webview), "SAVE", getattr(webview, "SAVE_DIALOG", 30))

PRESETS = {
    "MPSC_PHOTO": {"width": 128, "height": 160, "min_kb": 20, "max_kb": 50, "default_kb": 35, "dpi": 200, "max_name": 10, "filename": "mpscphoto", "note": "MPSC: 125-130 x 150-170 px | 20-50 KB | Max 10 chars filename"},
    "MPSC_SIGN": {"width": 128, "height": 55, "min_kb": 10, "max_kb": 50, "default_kb": 18, "dpi": 200, "max_name": 10, "filename": "mpscsign", "note": "MPSC: 125-130 x 50-60 px | 10-50 KB | Max 10 chars filename"},
    "UPSC_PHOTO": {"width": 400, "height": 400, "min_kb": 20, "max_kb": 100, "default_kb": 80, "dpi": 300, "max_name": 40, "filename": "upsc_photo", "note": "UPSC: 350-500 px square | 20-100 KB | 300 DPI"},
    "UPSC_SIGN": {"width": 400, "height": 400, "min_kb": 20, "max_kb": 100, "default_kb": 50, "dpi": 300, "max_name": 40, "filename": "upsc_sign", "note": "UPSC: 350-500 px square | 20-100 KB | 300 DPI"},
    "SSC_SIGN": {"width": 709, "height": 236, "min_kb": 10, "max_kb": 20, "default_kb": 16, "dpi": 300, "max_name": 40, "filename": "ssc_sign", "note": "SSC 2026: 6x2 cm @ 300 DPI (709x236 px) | 10-20 KB"},
    "SSC_PHOTO": {"width": 350, "height": 450, "min_kb": 20, "max_kb": 50, "default_kb": 35, "dpi": 200, "max_name": 40, "filename": "ssc_photo", "note": "SSC Standard: 350x450 px | 20-50 KB | 200 DPI"},
    "IBPS_PHOTO": {"width": 200, "height": 230, "min_kb": 20, "max_kb": 50, "default_kb": 35, "dpi": 200, "max_name": 40, "filename": "ibps_photo", "note": "IBPS / SBI: 200x230 px | 20-50 KB | 200 DPI"},
    "IBPS_SIGN": {"width": 140, "height": 60, "min_kb": 10, "max_kb": 20, "default_kb": 15, "dpi": 200, "max_name": 40, "filename": "ibps_sign", "note": "IBPS / SBI: 140x60 px | 10-20 KB | 200 DPI"},
    "IBPS_THUMB": {"width": 240, "height": 240, "min_kb": 20, "max_kb": 50, "default_kb": 35, "dpi": 200, "max_name": 40, "filename": "ibps_thumb", "note": "IBPS: 240x240 px (3x3 cm) | 20-50 KB | 200 DPI"},
    "IBPS_DECLARATION": {"width": 800, "height": 400, "min_kb": 50, "max_kb": 100, "default_kb": 80, "dpi": 200, "max_name": 40, "filename": "ibps_decl", "note": "IBPS: 800x400 px (10x5 cm) | 50-100 KB | 200 DPI"},
    "RRB_SIGN": {"width": 200, "height": 80, "min_kb": 30, "max_kb": 49, "default_kb": 40, "dpi": 200, "max_name": 40, "filename": "rrb_sign", "note": "RRB 2026: Min 140x60 px | 30-49 KB | 100+ DPI"},
    "MH_POLICE_PHOTO": {"width": 200, "height": 230, "min_kb": 20, "max_kb": 50, "default_kb": 35, "dpi": 200, "max_name": 40, "filename": "police_photo", "note": "MH Police: 200x230 px | 20-50 KB | 200 DPI"},
    "MH_POLICE_SIGN": {"width": 140, "height": 60, "min_kb": 10, "max_kb": 20, "default_kb": 15, "dpi": 200, "max_name": 40, "filename": "police_sign", "note": "MH Police: 140x60 px | 10-20 KB | 200 DPI"},
    "PASSPORT_35X45": {"width": 413, "height": 531, "min_kb": 20, "max_kb": 300, "default_kb": 150, "dpi": 300, "max_name": 40, "filename": "passport_35x45", "note": "Indian Passport: 35x45 mm @ 300 DPI (413x531 px)"},
    "CUSTOM": {"width": 300, "height": 350, "min_kb": 5, "max_kb": 5000, "default_kb": 50, "dpi": 200, "max_name": 50, "filename": "custom_doc", "note": "Manual Mode: Original photo properties loaded"},
}

BG_COLORS = {
    "white": (255, 255, 255, 255),
    "lightblue": (210, 232, 255, 255),
    "passportblue": (59, 130, 246, 255),
    "gray": (235, 235, 235, 255),
}


def sanitize_filename(name: str, fallback: str = "document") -> str:
    base = os.path.basename(str(name or "")).strip()
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", base)
    base = base.strip(". ")
    return base or fallback


def hex_to_rgba(hex_str: str) -> tuple:
    h = str(hex_str or "").lstrip("#")
    if len(h) == 6 and re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
    return (255, 255, 255, 255)


def pad_jpeg_to_min_bytes(jpeg_data: bytes, desired_bytes: int) -> bytes:
    """Safely increases small JPEG file size using standard JPEG COM (0xFF 0xFE) segments."""
    if len(jpeg_data) >= desired_bytes or not jpeg_data.endswith(b"\xff\xd9"):
        return jpeg_data
    body = jpeg_data[:-2]
    needed = desired_bytes - len(jpeg_data)
    chunks = []
    max_payload = 65500
    while needed >= 5:
        payload_len = min(max_payload, needed - 4)
        seg_len = payload_len + 2
        chunks.append(b"\xff\xfe" + seg_len.to_bytes(2, "big") + (b" " * payload_len))
        needed -= (payload_len + 4)
    return body + b"".join(chunks) + b"\xff\xd9"


def compress_image_to_kb(img: Image.Image, target_kb: int, dpi: int = 200, min_kb: int = 0) -> bytes:
    rgb = img.convert("RGB")
    target_bytes = max(1024, target_kb * 1024)
    min_bytes = max(0, min_kb * 1024)
    best_data = b""

    low, high = 10, 98
    while low <= high:
        mid = (low + high) // 2
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=mid, optimize=True, dpi=(dpi, dpi))
        data = buf.getvalue()
        if len(data) <= target_bytes:
            best_data = data
            low = mid + 1
        else:
            high = mid - 1

    if not best_data:
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=10, optimize=True, dpi=(dpi, dpi))
        best_data = buf.getvalue()

    desired_floor = max(min_bytes, int(target_bytes * 0.88)) if min_bytes > 0 else int(target_bytes * 0.85)
    if len(best_data) < desired_floor:
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=100, subsampling=0, optimize=False, dpi=(dpi, dpi))
        hi_data = buf.getvalue()
        if len(hi_data) <= target_bytes:
            best_data = hi_data

    if len(best_data) < desired_floor and target_bytes > len(best_data) + 512:
        safe_target = min(target_bytes - 256, max(min_bytes + 1024, int(target_bytes * 0.92)))
        if safe_target > len(best_data):
            best_data = pad_jpeg_to_min_bytes(best_data, safe_target)

    return best_data


def load_font(size: int):
    for font_path in [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]:
        if os.path.exists(font_path):
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def add_name_date_strip(img: Image.Image, name_text: str, date_text: str) -> Image.Image:
    w, h = img.size
    strip_h = max(30, int(h * 0.18))
    canvas = Image.new("RGB", (w, h + strip_h), (255, 255, 255))
    canvas.paste(img.convert("RGB"), (0, 0))

    draw = ImageDraw.Draw(canvas)
    draw.line([(0, h), (w, h)], fill=(17, 17, 17), width=2)

    lines = [t.strip() for t in (name_text, date_text) if t.strip()]
    label = " | ".join(lines)
    if label:
        font_size = max(10, min(18, int(strip_h * 0.42)))
        font = load_font(font_size)
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = max(4, (w - tw) // 2)
        ty = h + max(2, (strip_h - th) // 2)
        draw.text((tx, ty), label, fill=(17, 17, 17), font=font)

    return canvas


def clean_signature(img: Image.Image, threshold: int = 175) -> Image.Image:
    gray = img.convert("L")
    cleaned = gray.point(lambda p: 0 if p < threshold else 255, mode="1")
    return cleaned.convert("RGB")


def enhance_document_scan(img: Image.Image) -> Image.Image:
    img = ImageOps.autocontrast(img.convert("RGB"), cutoff=2)
    img = ImageEnhance.Brightness(img).enhance(1.12)
    img = ImageEnhance.Contrast(img).enhance(1.35)
    img = ImageEnhance.Sharpness(img).enhance(1.5)
    return img


def parse_page_ranges(range_str: str, total_pages: int) -> list:
    if not range_str.strip():
        return list(range(total_pages))
    pages = []
    try:
        for part in range_str.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                start = max(1, int(a.strip()))
                end = min(total_pages, int(b.strip()))
                if start <= end:
                    for p in range(start, end + 1):
                        pages.append(p - 1)
            else:
                p = int(part)
                if 1 <= p <= total_pages:
                    pages.append(p - 1)
    except ValueError:
        return []
    return sorted(set(pages))


class Api:
    def __init__(self):
        self._window = None
        self._src_bytes = None
        self._nobg_bytes = None
        self._src_name = ""
        self._last_processed_bytes = None
        self._downloading_model = False
        self._rembg_session = None

    def set_window(self, win):
        self._window = win

    def _safe_eval_js(self, code: str):
        if not self._window:
            return
        try:
            self._window.evaluate_js(code)
        except Exception:
            pass

    def get_presets(self):
        return PRESETS

    def clear_photo_state(self):
        self._src_bytes = None
        self._nobg_bytes = None
        self._src_name = ""
        self._last_processed_bytes = None
        return {"ok": True}

    def _make_canvas_preview(self, raw_bytes: bytes, rotate_deg: int = 0) -> dict:
        with Image.open(io.BytesIO(raw_bytes)) as src:
            dpi_raw = src.info.get("dpi")
            orig_dpi = 200
            if isinstance(dpi_raw, (tuple, list)) and len(dpi_raw) > 0:
                try:
                    val = int(round(float(dpi_raw[0])))
                    if 72 <= val <= 1200:
                        orig_dpi = val
                except Exception:
                    pass
            im = ImageOps.exif_transpose(src).convert("RGBA")

        if rotate_deg:
            im = im.rotate(-rotate_deg, expand=True)
        orig_w, orig_h = im.size
        orig_kb_exact = round(len(raw_bytes) / 1024, 2)
        orig_kb = max(5, min(10000, int(round(orig_kb_exact))))

        preview = im.copy()
        preview.thumbnail((640, 480), LANCZOS)
        buf = io.BytesIO()
        preview.save(buf, format="PNG")
        return {
            "ok": True,
            "canvas_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "orig_w": orig_w,
            "orig_h": orig_h,
            "orig_kb": orig_kb,
            "orig_kb_exact": orig_kb_exact,
            "orig_dpi": orig_dpi,
            "name": self._src_name,
        }

    def load_photo_from_path(self, path: str) -> dict:
        try:
            if not path or not os.path.exists(path):
                return {"ok": False, "error": "File not found."}
            with open(path, "rb") as f:
                self._src_bytes = f.read()
            self._nobg_bytes = None
            self._src_name = os.path.basename(path)
            return self._make_canvas_preview(self._src_bytes, 0)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def load_photo_from_b64(self, name: str, data_b64: str) -> dict:
        try:
            if "," in data_b64:
                data_b64 = data_b64.split(",", 1)[1]
            self._src_bytes = base64.b64decode(data_b64)
            self._nobg_bytes = None
            self._src_name = sanitize_filename(name, "dropped_image.jpg")
            return self._make_canvas_preview(self._src_bytes, 0)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_rotated_canvas(self, rotate_deg: int = 0, use_ai_bg: bool = False) -> dict:
        try:
            raw = self._nobg_bytes if (use_ai_bg and self._nobg_bytes) else self._src_bytes
            if not raw:
                return {"ok": False, "error": "Select a photo first."}
            return self._make_canvas_preview(raw, int(rotate_deg) % 360)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def inspect_kit_files(self, paths: list) -> dict:
        items = []
        for p in paths or []:
            if not p or not os.path.exists(p):
                continue
            name = os.path.basename(p)
            size_kb = round(os.path.getsize(p) / 1024, 2)
            ext = os.path.splitext(name)[1].lower()
            thumb_b64 = ""
            kind = "file"
            if ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"):
                kind = "image"
                try:
                    with Image.open(p) as im:
                        im = ImageOps.exif_transpose(im).convert("RGB")
                        im.thumbnail((180, 180), LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, format="JPEG", quality=80)
                        thumb_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                except Exception:
                    pass
            elif ext == ".pdf":
                kind = "pdf"
                try:
                    with pymupdf.open(p) as doc:
                        if not doc.is_encrypted and len(doc) > 0:
                            pix = doc[0].get_pixmap(dpi=60)
                            with Image.open(io.BytesIO(pix.tobytes("png"))) as im:
                                im = im.convert("RGB")
                                im.thumbnail((180, 180), LANCZOS)
                                buf = io.BytesIO()
                                im.save(buf, format="JPEG", quality=75)
                                thumb_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                except Exception:
                    pass
            items.append({
                "path": p,
                "name": name,
                "size_kb": size_kb,
                "kind": kind,
                "thumb_b64": thumb_b64,
            })
        return {"ok": True, "items": items}

    def check_and_download_ai_model(self) -> dict:
        model_path = os.path.join(REMBG_HOME_DIR, AI_MODEL_NAME)
        if os.path.exists(model_path) and os.path.getsize(model_path) > AI_MODEL_MIN_BYTES:
            return {"ok": True, "status": "ready"}

        if self._downloading_model:
            return {"ok": True, "status": "downloading"}

        self._downloading_model = True
        tmp_path = model_path + ".tmp"

        def _download():
            try:
                req = urllib.request.Request(AI_MODEL_URL, headers={"User-Agent": "GovDocStudioPro/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    total_size = int(resp.headers.get("Content-Length", "0") or 0)
                    downloaded = 0
                    last_pct = -1
                    last_mb_reported = -1.0
                    chunk_size = 256 * 1024

                    with open(tmp_path, "wb") as out_f:
                        while True:
                            chunk = resp.read(chunk_size)
                            if not chunk:
                                break
                            out_f.write(chunk)
                            downloaded += len(chunk)
                            mb_done = round(downloaded / (1024 * 1024), 1)
                            if total_size > 0:
                                pct = min(100, int(downloaded * 100 / total_size))
                                if pct != last_pct:
                                    last_pct = pct
                                    mb_total = round(total_size / (1024 * 1024), 1)
                                    size_txt = f"{mb_done} / {mb_total} MB"
                                    self._safe_eval_js(
                                        f"window.updateAiModelProgress({pct}, {json.dumps(size_txt)})"
                                    )
                            elif mb_done - last_mb_reported >= 2.0:
                                last_mb_reported = mb_done
                                size_txt = f"{mb_done} MB downloaded..."
                                self._safe_eval_js(
                                    f"window.updateAiModelProgress(50, {json.dumps(size_txt)})"
                                )

                if total_size > 0 and downloaded != total_size:
                    raise IOError(f"Incomplete download ({downloaded} / {total_size} bytes)")
                if downloaded < AI_MODEL_MIN_BYTES:
                    raise IOError("Downloaded model file is smaller than expected.")

                os.replace(tmp_path, model_path)
                self._safe_eval_js("window.onAiModelDownloadComplete()")
            except Exception as exc:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                self._safe_eval_js(f"window.onAiModelDownloadError({json.dumps(str(exc))})")
            finally:
                self._downloading_model = False

        threading.Thread(target=_download, daemon=True).start()
        return {"ok": True, "status": "downloading"}

    def remove_background_ai(self, rotate_deg: int = 0) -> dict:
        try:
            if not self._src_bytes:
                return {"ok": False, "error": "Select a photo first."}
            try:
                from rembg import new_session, remove as rembg_remove
            except ImportError as imp_err:
                return {"ok": False, "error": f"AI module missing: {imp_err}"}

            if self._rembg_session is None:
                self._rembg_session = new_session("u2net", providers=["CPUExecutionProvider"])

            self._nobg_bytes = rembg_remove(self._src_bytes, session=self._rembg_session)
            res = self._make_canvas_preview(self._nobg_bytes, int(rotate_deg) % 360)
            res["ai_ready"] = True
            return res
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def pick_files(self, allow_multiple=True, pdf_only=False, images_only=False):
        if not self._window:
            return []
        if pdf_only:
            ft = ("PDF Files (*.pdf)", "All files (*.*)")
        elif images_only:
            ft = ("Image Files (*.jpg;*.jpeg;*.png;*.webp;*.bmp;*.tiff)", "All files (*.*)")
        else:
            ft = (
                "Images and PDF (*.jpg;*.jpeg;*.png;*.webp;*.bmp;*.pdf)",
                "PDF Files (*.pdf)",
                "Image Files (*.jpg;*.jpeg;*.png;*.webp;*.bmp)",
                "All files (*.*)",
            )
        try:
            result = self._window.create_file_dialog(
                OPEN_DIALOG,
                allow_multiple=bool(allow_multiple),
                file_types=ft,
            )
            return list(result) if result else []
        except Exception:
            try:
                result = self._window.create_file_dialog(
                    OPEN_DIALOG,
                    allow_multiple=bool(allow_multiple),
                    file_types=("All files (*.*)",),
                )
                return list(result) if result else []
            except Exception:
                return []

    def save_file(self, default_name: str, data_base64: str, file_types=None):
        try:
            if not self._window:
                return {"ok": False, "error": "Window not ready"}

            safe_name = sanitize_filename(default_name, "document.jpg")
            ft = tuple(file_types) if file_types else ("All files (*.*)",)
            path = self._window.create_file_dialog(
                SAVE_DIALOG,
                save_filename=safe_name,
                file_types=ft,
            )
            if not path:
                return {"ok": False, "cancelled": True}

            out_path = path[0] if isinstance(path, (list, tuple)) else path
            raw = base64.b64decode(data_base64)
            with open(out_path, "wb") as f:
                f.write(raw)
            return {"ok": True, "path": out_path, "size_kb": round(len(raw) / 1024, 2)}
        except Exception as exc:
            return {"ok": False, "error": f"Could not save file: {exc}"}

    def process_image(self, payload: dict) -> dict:
        try:
            use_ai_bg = bool(payload.get("use_ai_bg", False))
            raw = self._nobg_bytes if (use_ai_bg and self._nobg_bytes) else self._src_bytes
            if not raw:
                return {"ok": False, "error": "Select or drop an image first."}

            width = max(20, min(5000, int(payload.get("width", 200))))
            height = max(20, min(5000, int(payload.get("height", 230))))
            target_kb = max(5, min(10000, int(payload.get("target_kb", 30))))
            min_kb = max(0, min(target_kb, int(payload.get("min_kb", 0))))
            dpi = max(72, min(1200, int(payload.get("dpi", 200))))
            rotate_deg = int(payload.get("rotate_deg", 0)) % 360
            crop_norm = payload.get("crop_norm")
            sig_clean = bool(payload.get("sig_clean", False))
            sig_thresh = max(50, min(240, int(payload.get("sig_thresh", 175))))
            doc_enhance = bool(payload.get("doc_enhance", False))
            name_text = str(payload.get("name_text", ""))
            date_text = str(payload.get("date_text", ""))
            bg_mode = str(payload.get("bg_mode", "white"))
            custom_bg = str(payload.get("custom_bg", "#ffffff"))

            with Image.open(io.BytesIO(raw)) as src:
                img = ImageOps.exif_transpose(src).convert("RGBA")

            if rotate_deg:
                img = img.rotate(-rotate_deg, expand=True)

            if crop_norm and len(crop_norm) == 4:
                iw, ih = img.size
                x1 = max(0, min(iw - 1, int(float(crop_norm[0]) * iw)))
                y1 = max(0, min(ih - 1, int(float(crop_norm[1]) * ih)))
                x2 = max(x1 + 10, min(iw, int(float(crop_norm[2]) * iw)))
                y2 = max(y1 + 10, min(ih, int(float(crop_norm[3]) * ih)))
                img = img.crop((x1, y1, x2, y2))

            bg_rgba = hex_to_rgba(custom_bg) if bg_mode == "custom" else BG_COLORS.get(bg_mode, (255, 255, 255, 255))
            bg = Image.new("RGBA", img.size, bg_rgba)
            img = Image.alpha_composite(bg, img).convert("RGB")

            if doc_enhance:
                img = enhance_document_scan(img)

            if sig_clean:
                img = clean_signature(img, threshold=sig_thresh)

            fitted = ImageOps.fit(img.convert("RGB"), (width, height), method=LANCZOS)

            if name_text.strip() or date_text.strip():
                fitted = add_name_date_strip(fitted, name_text, date_text)

            out_bytes = compress_image_to_kb(fitted, target_kb=target_kb, dpi=dpi, min_kb=min_kb)
            self._last_processed_bytes = out_bytes
            b64 = base64.b64encode(out_bytes).decode("ascii")

            return {
                "ok": True,
                "preview_b64": b64,
                "size_kb": round(len(out_bytes) / 1024, 2),
                "out_w": fitted.width,
                "out_h": fitted.height,
                "dpi": dpi,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def build_passport_sheet(self, payload: dict) -> dict:
        try:
            sheet_photo_path = str(payload.get("photo_path", "") or "").strip()
            source_bytes = None
            if sheet_photo_path and os.path.exists(sheet_photo_path):
                with open(sheet_photo_path, "rb") as f:
                    source_bytes = f.read()
            else:
                source_bytes = self._last_processed_bytes or self._src_bytes

            if not source_bytes:
                return {"ok": False, "error": "Select a photo here or process one in Tab 1 first."}

            paper = str(payload.get("paper", "4x6"))
            sheet_dpi = max(100, min(600, int(payload.get("dpi", 300))))
            copies = max(1, min(100, int(payload.get("copies", 8))))
            show_border = bool(payload.get("show_border", True))
            gap_px = max(4, int(payload.get("gap_px", 28)))
            margin_px = max(10, int(payload.get("margin_px", 55)))
            photo_w_mm = max(15.0, float(payload.get("photo_w_mm", 35.0)))
            photo_h_mm = max(15.0, float(payload.get("photo_h_mm", 45.0)))

            mm_to_px = lambda mm: int(round((mm / 25.4) * sheet_dpi))

            if paper == "A4":
                sheet_w, sheet_h = mm_to_px(210.0), mm_to_px(297.0)
            elif paper == "4x6":
                sheet_w, sheet_h = mm_to_px(152.4), mm_to_px(101.6)
            else:
                paper_w_mm = max(50.0, float(payload.get("paper_w_mm", 152.4)))
                paper_h_mm = max(50.0, float(payload.get("paper_h_mm", 101.6)))
                sheet_w, sheet_h = mm_to_px(paper_w_mm), mm_to_px(paper_h_mm)

            photo_w, photo_h = mm_to_px(photo_w_mm), mm_to_px(photo_h_mm)
            with Image.open(io.BytesIO(source_bytes)) as src:
                photo = ImageOps.fit(ImageOps.exif_transpose(src).convert("RGB"), (photo_w, photo_h), method=LANCZOS)

            sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
            draw = ImageDraw.Draw(sheet)

            cols = max(1, (sheet_w - 2 * margin_px + gap_px) // (photo_w + gap_px))
            rows = max(1, (sheet_h - 2 * margin_px + gap_px) // (photo_h + gap_px))
            max_fit = cols * rows
            actual_copies = min(copies, max_fit)

            total_grid_w = cols * photo_w + (cols - 1) * gap_px
            start_x = max(0, (sheet_w - total_grid_w) // 2)
            start_y = margin_px

            placed = 0
            for r in range(rows):
                for c in range(cols):
                    if placed >= actual_copies:
                        break
                    x = start_x + c * (photo_w + gap_px)
                    y = start_y + r * (photo_h + gap_px)
                    sheet.paste(photo, (x, y))
                    if show_border:
                        draw.rectangle([x - 1, y - 1, x + photo_w, y + photo_h], outline=(80, 80, 80), width=2)
                    placed += 1

            jpg_buf = io.BytesIO()
            sheet.save(jpg_buf, format="JPEG", quality=95, dpi=(sheet_dpi, sheet_dpi))
            jpg_bytes = jpg_buf.getvalue()

            with pymupdf.open() as pdf_doc:
                w_pt, h_pt = sheet_w * 72.0 / sheet_dpi, sheet_h * 72.0 / sheet_dpi
                page = pdf_doc.new_page(width=w_pt, height=h_pt)
                page.insert_image(pymupdf.Rect(0, 0, w_pt, h_pt), stream=jpg_bytes)
                pdf_bytes = pdf_doc.tobytes(deflate=True)

            prev = sheet.copy()
            prev.thumbnail((720, 520), LANCZOS)
            prev_buf = io.BytesIO()
            prev.save(prev_buf, format="JPEG", quality=85)

            return {
                "ok": True,
                "preview_b64": base64.b64encode(prev_buf.getvalue()).decode("ascii"),
                "jpg_b64": base64.b64encode(jpg_bytes).decode("ascii"),
                "pdf_b64": base64.b64encode(pdf_bytes).decode("ascii"),
                "placed": placed,
                "max_fit": max_fit,
                "paper": f"{paper} ({sheet_dpi} DPI)",
                "size_kb": round(len(jpg_bytes) / 1024, 2),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def build_id_card_sheet(self, payload: dict) -> dict:
        try:
            front_path = payload.get("front_path", "")
            back_path = payload.get("back_path", "")
            paper = str(payload.get("paper", "A4"))
            layout = str(payload.get("layout", "side"))
            dpi = max(150, min(600, int(payload.get("dpi", 300))))
            card_w_mm = max(40.0, float(payload.get("card_w_mm", 85.6)))
            card_h_mm = max(30.0, float(payload.get("card_h_mm", 54.0)))
            gap_mm = max(0.0, min(80.0, float(payload.get("gap_mm", 8.0))))
            show_border = bool(payload.get("show_border", True))

            if not front_path or not os.path.exists(front_path):
                return {"ok": False, "error": "Select the Front image first."}

            mm_to_px = lambda mm: int(round((mm / 25.4) * dpi))
            card_w, card_h = mm_to_px(card_w_mm), mm_to_px(card_h_mm)
            sheet_w, sheet_h = (mm_to_px(210.0), mm_to_px(297.0)) if paper == "A4" else (mm_to_px(152.4), mm_to_px(101.6))

            with Image.open(front_path) as f_raw:
                front_im = ImageOps.fit(ImageOps.exif_transpose(f_raw).convert("RGB"), (card_w, card_h), method=LANCZOS)

            back_im = None
            if back_path and os.path.exists(back_path):
                with Image.open(back_path) as b_raw:
                    back_im = ImageOps.fit(ImageOps.exif_transpose(b_raw).convert("RGB"), (card_w, card_h), method=LANCZOS)

            sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
            draw = ImageDraw.Draw(sheet)
            gap = mm_to_px(gap_mm)
            top_y = mm_to_px(18.0)

            if layout == "side" and (2 * card_w + gap <= sheet_w):
                start_x = (sheet_w - (2 * card_w + gap if back_im else card_w)) // 2
                sheet.paste(front_im, (start_x, top_y))
                if show_border:
                    draw.rectangle([start_x - 2, top_y - 2, start_x + card_w + 1, top_y + card_h + 1], outline=(40, 40, 40), width=3)
                if back_im:
                    bx = start_x + card_w + gap
                    sheet.paste(back_im, (bx, top_y))
                    if show_border:
                        draw.rectangle([bx - 2, top_y - 2, bx + card_w + 1, top_y + card_h + 1], outline=(40, 40, 40), width=3)
            else:
                start_x = max(0, (sheet_w - card_w) // 2)
                sheet.paste(front_im, (start_x, top_y))
                if show_border:
                    draw.rectangle([start_x - 2, top_y - 2, start_x + card_w + 1, top_y + card_h + 1], outline=(40, 40, 40), width=3)
                if back_im:
                    by = top_y + card_h + gap
                    sheet.paste(back_im, (start_x, by))
                    if show_border:
                        draw.rectangle([start_x - 2, by - 2, start_x + card_w + 1, by + card_h + 1], outline=(40, 40, 40), width=3)

            jpg_buf = io.BytesIO()
            sheet.save(jpg_buf, format="JPEG", quality=95, dpi=(dpi, dpi))
            jpg_bytes = jpg_buf.getvalue()

            with pymupdf.open() as pdf_doc:
                w_pt, h_pt = sheet_w * 72.0 / dpi, sheet_h * 72.0 / dpi
                page = pdf_doc.new_page(width=w_pt, height=h_pt)
                page.insert_image(pymupdf.Rect(0, 0, w_pt, h_pt), stream=jpg_bytes)
                pdf_bytes = pdf_doc.tobytes(deflate=True)

            prev = sheet.copy()
            prev.thumbnail((720, 520), LANCZOS)
            prev_buf = io.BytesIO()
            prev.save(prev_buf, format="JPEG", quality=85)

            return {
                "ok": True,
                "preview_b64": base64.b64encode(prev_buf.getvalue()).decode("ascii"),
                "jpg_b64": base64.b64encode(jpg_bytes).decode("ascii"),
                "pdf_b64": base64.b64encode(pdf_bytes).decode("ascii"),
                "size_kb": round(len(jpg_bytes) / 1024, 2),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def merge_and_compress_pdf(self, payload: dict) -> dict:
        try:
            paths = payload.get("paths", [])
            target_kb = max(20, int(payload.get("target_kb", 200)))
            dpi = max(72, min(300, int(payload.get("dpi", 130))))
            jpeg_q = max(30, min(95, int(payload.get("jpeg_q", 75))))

            if not paths:
                return {"ok": False, "error": "Add at least one Image or PDF."}

            with pymupdf.open() as out_doc:
                for p in paths:
                    if not os.path.exists(p):
                        continue
                    if os.path.splitext(p)[1].lower() == ".pdf":
                        with pymupdf.open(p) as src_pdf:
                            if src_pdf.is_encrypted:
                                fname = os.path.basename(p)
                                return {"ok": False, "error": f"'{fname}' is password-protected. Unlock it first."}
                            out_doc.insert_pdf(src_pdf)
                    else:
                        with pymupdf.open() as img_doc:
                            with Image.open(p) as im:
                                im_rgb = ImageOps.exif_transpose(im).convert("RGB")
                                buf = io.BytesIO()
                                im_rgb.save(buf, format="JPEG", quality=85)
                                img_bytes = buf.getvalue()
                            rect = pymupdf.Rect(0, 0, 595, 842)
                            page = img_doc.new_page(width=rect.width, height=rect.height)
                            page.insert_image(rect, stream=img_bytes)
                            out_doc.insert_pdf(img_doc)

                target_bytes = target_kb * 1024
                best_pdf_bytes = b""

                for current_dpi in [dpi, max(72, dpi - 25), 90, 72]:
                    with pymupdf.open() as temp_doc:
                        for page in out_doc:
                            pix = page.get_pixmap(dpi=current_dpi)
                            with Image.open(io.BytesIO(pix.tobytes("png"))) as pil_raw:
                                pil_im = pil_raw.convert("RGB")
                            jpg_buf = io.BytesIO()
                            pil_im.save(jpg_buf, format="JPEG", quality=jpeg_q, optimize=True)
                            new_page = temp_doc.new_page(width=page.rect.width, height=page.rect.height)
                            new_page.insert_image(new_page.rect, stream=jpg_buf.getvalue())

                        pdf_bytes = temp_doc.tobytes(deflate=True, garbage=4)
                    best_pdf_bytes = pdf_bytes
                    if len(pdf_bytes) <= target_bytes:
                        break

                page_count = len(out_doc)

            return {
                "ok": True,
                "pdf_b64": base64.b64encode(best_pdf_bytes).decode("ascii"),
                "size_kb": round(len(best_pdf_bytes) / 1024, 2),
                "pages": page_count,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def pdf_to_jpg(self, payload: dict) -> dict:
        try:
            path = payload.get("path", "")
            range_str = str(payload.get("range_str", ""))
            dpi = max(72, min(300, int(payload.get("dpi", 200))))
            target_kb = max(15, int(payload.get("target_kb", 150)))

            if not path or not os.path.exists(path):
                return {"ok": False, "error": "Select a PDF file first."}

            with pymupdf.open(path) as doc:
                if doc.is_encrypted:
                    return {"ok": False, "error": "PDF is password-protected. Unlock it first."}

                indices = parse_page_ranges(range_str, len(doc))
                if not indices:
                    return {"ok": False, "error": "Invalid page range."}

                results = []
                for idx in indices:
                    pix = doc[idx].get_pixmap(dpi=dpi)
                    with Image.open(io.BytesIO(pix.tobytes("png"))) as raw_im:
                        im = raw_im.convert("RGB")
                    jpg_bytes = compress_image_to_kb(im, target_kb=target_kb, dpi=dpi)
                    results.append((f"page_{idx + 1}.jpg", jpg_bytes))

            if len(results) == 1:
                name, raw = results[0]
                return self.save_file(name, base64.b64encode(raw).decode("ascii"), ["JPEG Image (*.jpg)", "All files (*.*)"])

            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                for name, raw in results:
                    zf.writestr(name, raw)
            return self.save_file("PDF_Pages_JPG.zip", base64.b64encode(zbuf.getvalue()).decode("ascii"), ["ZIP Archive (*.zip)", "All files (*.*)"])
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def strict_jpg_convert(self, payload: dict) -> dict:
        try:
            paths = payload.get("paths", [])
            target_kb = max(10, int(payload.get("target_kb", 100)))
            dpi = max(72, min(600, int(payload.get("dpi", 200))))

            if not paths:
                return {"ok": False, "error": "Select at least one image."}

            converted = []
            for p in paths:
                if not os.path.exists(p):
                    continue
                with Image.open(p) as raw_im:
                    im = ImageOps.exif_transpose(raw_im)
                    if im.mode in ("RGBA", "LA", "P"):
                        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
                        im = Image.alpha_composite(bg, im.convert("RGBA")).convert("RGB")
                    else:
                        im = im.convert("RGB")
                raw = compress_image_to_kb(im, target_kb=target_kb, dpi=dpi)
                base = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(os.path.basename(p))[0])[:25] or "image"
                converted.append((f"{base}.jpg", raw))

            if not converted:
                return {"ok": False, "error": "No valid images found."}

            if len(converted) == 1:
                name, raw = converted[0]
                return self.save_file(name, base64.b64encode(raw).decode("ascii"), ["JPEG Image (*.jpg)", "All files (*.*)"])

            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                for name, raw in converted:
                    zf.writestr(name, raw)
            return self.save_file("Strict_JPG_Cleaned.zip", base64.b64encode(zbuf.getvalue()).decode("ascii"), ["ZIP Archive (*.zip)", "All files (*.*)"])
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def unlock_pdf(self, path: str, password: str) -> dict:
        try:
            if not path or not os.path.exists(path):
                return {"ok": False, "error": "Select a PDF file first."}
            with pymupdf.open(path) as doc:
                if doc.is_encrypted:
                    if not doc.authenticate(password):
                        return {"ok": False, "error": "Incorrect password."}
                unlocked_bytes = doc.tobytes(deflate=True, garbage=4)
                pages = len(doc)
            return {
                "ok": True,
                "pdf_b64": base64.b64encode(unlocked_bytes).decode("ascii"),
                "size_kb": round(len(unlocked_bytes) / 1024, 2),
                "pages": pages,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def extract_pdf_pages(self, path: str, range_str: str) -> dict:
        try:
            if not path or not os.path.exists(path):
                return {"ok": False, "error": "Select a PDF file first."}
            with pymupdf.open(path) as src:
                if src.is_encrypted:
                    return {"ok": False, "error": "PDF is password-protected. Unlock it first."}
                indices = parse_page_ranges(range_str, len(src))
                if not indices:
                    return {"ok": False, "error": "Invalid page range."}
                with pymupdf.open() as out:
                    for idx in indices:
                        out.insert_pdf(src, from_page=idx, to_page=idx)
                    pdf_bytes = out.tobytes(deflate=True, garbage=4)
            return {
                "ok": True,
                "pdf_b64": base64.b64encode(pdf_bytes).decode("ascii"),
                "size_kb": round(len(pdf_bytes) / 1024, 2),
                "pages": len(indices),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def export_documents_kit_zip(self, payload: dict) -> dict:
        try:
            items = payload.get("items", [])
            if not items:
                return {"ok": False, "error": "Select at least one file for the Documents Kit."}
            buf = io.BytesIO()
            used_names = set()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for it in items:
                    safe_entry = sanitize_filename(it.get("name", ""), "file.bin")
                    base, ext = os.path.splitext(safe_entry)
                    candidate = safe_entry
                    counter = 1
                    while candidate.lower() in used_names:
                        candidate = f"{base}_{counter}{ext}"
                        counter += 1
                    used_names.add(candidate.lower())

                    if it.get("b64"):
                        zf.writestr(candidate, base64.b64decode(it["b64"]))
                    elif it.get("path") and os.path.exists(it["path"]):
                        zf.write(it["path"], arcname=candidate)

            if not used_names:
                return {"ok": False, "error": "No valid files found to zip."}

            zip_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return self.save_file("Documents_Kit_2026.zip", zip_b64, ["ZIP Archive (*.zip)", "All files (*.*)"])
        except Exception as exc:
            return {"ok": False, "error": str(exc)}


HTML_UI = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>GovDoc Studio Pro</title>
  <style>
    :root {
      --bg: #F6F1E3;
      --surface: #FFFDF7;
      --ink: #141414;
      --accent: #FFD23F;
      --accent-2: #7CE0C3;
      --accent-3: #C9B6FF;
      --danger: #FF6B6B;
      --ok: #D8F8E1;
      --warn: #FFE0E0;
      --border: 3px solid #141414;
      --shadow: 5px 5px 0px #141414;
    }

    * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
    body { margin: 0; padding: 16px; background: var(--bg); color: var(--ink); }

    .topbar {
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
      background: var(--surface); border: var(--border); box-shadow: var(--shadow);
      padding: 12px 18px; margin-bottom: 14px; flex-wrap: wrap;
    }
    .title { font-size: 19px; font-weight: 900; margin: 0; }
    .top-right { display: flex; align-items: center; gap: 10px; }
    .badge {
      background: var(--accent-2); border: 2px solid #141414;
      padding: 4px 10px; font-weight: 800; font-size: 12px;
    }
    .lang-bar { display: flex; border: 2.5px solid #141414; background: #FFF; }
    .lang-btn {
      border: none; background: transparent; padding: 5px 10px;
      font-weight: 800; font-size: 12px; cursor: pointer;
    }
    .lang-btn.active { background: var(--accent); }

    .tabs { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
    .tab-btn {
      background: var(--surface); border: var(--border); box-shadow: 4px 4px 0 #141414;
      padding: 9px 14px; font-weight: 800; cursor: pointer; font-size: 13px;
    }
    .tab-btn.active { background: var(--accent); transform: translate(-1px, -1px); }

    .grid { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 16px; }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .panel {
      background: var(--surface); border: var(--border); box-shadow: var(--shadow); padding: 15px;
      margin-bottom: 14px;
    }
    .panel-hdr {
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      border-bottom: 2px solid #141414; padding-bottom: 6px; margin-bottom: 10px;
    }
    .panel-hdr h3 { margin: 0; font-size: 15px; font-weight: 900; border: none; padding: 0; }

    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 9px; }
    .row-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; margin-bottom: 9px; }
    .row-4 { display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap: 8px; margin-bottom: 9px; }
    label { display: block; font-size: 12px; font-weight: 800; margin-bottom: 3px; }

    input, select {
      width: 100%; padding: 7px 9px; border: 2.5px solid #141414;
      background: #FFF; font-weight: 700; font-size: 13px;
    }
    input[type="color"] { padding: 2px; height: 35px; cursor: pointer; }
    input[type="checkbox"] { width: 17px; height: 17px; cursor: pointer; }

    .btn {
      border: 2.5px solid #141414; box-shadow: 3px 3px 0 #141414;
      background: var(--accent); color: var(--ink); font-weight: 800;
      padding: 8px 12px; cursor: pointer; margin-top: 5px; margin-right: 5px; font-size: 12.5px;
    }
    .btn.secondary { background: var(--accent-2); }
    .btn.purple { background: var(--accent-3); }
    .btn.danger { background: var(--danger); color: #fff; }
    .btn.sm { padding: 4px 9px; margin: 0 2px; font-size: 12px; }
    .btn:active { transform: translate(2px, 2px); box-shadow: 1px 1px 0 #141414; }
    .btn:disabled { opacity: 0.5; cursor: wait; }

    .drop-zone {
      border: 3px dashed #141414; background: #FAF6EA; padding: 12px; text-align: center;
      font-weight: 800; font-size: 13px; margin-bottom: 10px; cursor: pointer;
    }
    .drop-zone.dragover { background: var(--accent); }

    .canvas-wrap {
      border: 2.5px solid #141414;
      background: repeating-conic-gradient(#e8e4d8 0% 25%, #fffdf7 0% 50%) 50% / 16px 16px;
      min-height: 210px; display: flex; align-items: center; justify-content: center;
      padding: 8px; margin-bottom: 8px; user-select: none;
    }
    canvas#cropCanvas { max-width: 100%; cursor: crosshair; display: none; border: 2px solid #141414; }

    .preview-box {
      border: 2.5px dashed #141414; min-height: 180px; display: flex;
      align-items: center; justify-content: center; background: #FAF6EA;
      padding: 10px; margin-bottom: 8px;
    }
    .preview-box img { max-width: 100%; max-height: 340px; border: 2px solid #141414; }

    .meta {
      background: var(--bg); border: 2px solid #141414; padding: 8px 10px;
      font-size: 12px; font-weight: 700; margin: 7px 0; word-break: break-all;
    }
    .note-bar {
      background: #FFF3B0; border: 2px solid #141414; padding: 7px 10px;
      font-size: 12px; font-weight: 800; margin-bottom: 10px;
    }

    .validator-box { border: 2.5px solid #141414; padding: 9px 10px; margin-top: 8px; background: #FFF; }
    .val-item { padding: 5px 8px; margin-bottom: 5px; font-size: 12px; font-weight: 800; border: 2px solid #141414; }
    .val-ok { background: var(--ok); }
    .val-bad { background: var(--warn); }

    ul.file-list { list-style: none; padding: 0; margin: 10px 0; }
    ul.file-list li {
      display: flex; justify-content: space-between; align-items: center; gap: 8px;
      border: 2px solid #141414; background: #FFF; padding: 6px 10px;
      margin-bottom: 6px; font-size: 12px; font-weight: 700;
    }
    .hidden { display: none !important; }

    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(20, 20, 20, 0.55);
      display: flex; align-items: center; justify-content: center; z-index: 9999;
    }
    .modal-card {
      width: min(480px, 92vw); max-height: 86vh; overflow-y: auto;
      background: var(--surface); border: var(--border); box-shadow: 7px 7px 0 #141414; padding: 18px;
    }
    .modal-card.wide { width: min(760px, 94vw); }
    .modal-card h3 {
      margin: 0 0 8px 0; font-size: 16px; font-weight: 900;
      border-bottom: 2px solid #141414; padding-bottom: 6px;
    }
    .modal-note {
      background: #FFF3B0; border: 2px solid #141414; padding: 8px 10px;
      font-size: 12.5px; font-weight: 700; margin-bottom: 12px; line-height: 1.45;
    }
    .prog-track { width: 100%; height: 22px; border: 2.5px solid #141414; background: #FFF; overflow: hidden; }
    .prog-fill { width: 0%; height: 100%; background: var(--accent-2); transition: width 0.2s ease; }
    .prog-stats { margin-top: 8px; font-size: 13px; font-weight: 900; text-align: right; }

    .kit-grid {
      display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
      gap: 10px; margin: 10px 0;
    }
    .kit-card {
      border: 2.5px solid #141414; background: #FFF; padding: 8px;
      display: flex; flex-direction: column; gap: 6px;
    }
    .kit-thumb {
      height: 110px; background: #FAF6EA; border: 2px solid #141414;
      display: flex; align-items: center; justify-content: center; overflow: hidden;
      font-weight: 900; font-size: 13px;
    }
    .kit-thumb img { max-width: 100%; max-height: 100%; object-fit: contain; }
    .kit-card-top { display: flex; justify-content: space-between; align-items: center; gap: 4px; }
    .kit-name { font-size: 11.5px; font-weight: 800; word-break: break-all; }
  </style>
</head>
<body>
  <div class="topbar">
    <h1 class="title" data-i18n="appTitle">GovDoc Studio Pro</h1>
    <div class="top-right">
      <div class="lang-bar">
        <button class="lang-btn" id="langEn" onclick="setLang('en')">English</button>
        <button class="lang-btn" id="langHi" onclick="setLang('hi')">हिंदी</button>
        <button class="lang-btn" id="langMr" onclick="setLang('mr')">मराठी</button>
      </div>
      <span class="badge" data-i18n="offlineBadge">100% OFFLINE</span>
    </div>
  </div>

  <!-- AI Model Download Progress Modal -->
  <div id="aiModelModal" class="modal-backdrop hidden">
    <div class="modal-card">
      <h3 data-i18n="aiDlTitle">Downloading AI Model (U2NET ~176 MB)...</h3>
      <div class="modal-note" data-i18n="aiDlNote">
        This lightweight AI model (~176 MB) downloads only once. Once saved in the app's folder, background removal works offline.
      </div>
      <div class="prog-track"><div id="aiProgBar" class="prog-fill"></div></div>
      <div id="aiProgStats" class="prog-stats">0% (0 / 176 MB)</div>
    </div>
  </div>

  <!-- Documents Kit Preview Modal -->
  <div id="kitPreviewModal" class="modal-backdrop hidden">
    <div class="modal-card wide">
      <h3 data-i18n="hdrKitModal">Preview & Select Documents for ZIP</h3>
      <div class="kit-grid" id="kitModalGrid"></div>
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:10px;">
        <button class="btn danger" onclick="closeKitModal()" data-i18n="btnCancel">Cancel</button>
        <button class="btn secondary" onclick="confirmExportKitZip()" data-i18n="btnConfirmZip">Confirm & Save ZIP</button>
      </div>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" id="tabPhotoBtn" onclick="switchTab('photo')" data-i18n="tabPhoto">1. Photo & Sign</button>
    <button class="tab-btn" id="tabSheetBtn" onclick="switchTab('sheet')" data-i18n="tabSheet">2. Print Sheet & ID Card</button>
    <button class="tab-btn" id="tabPdfBtn" onclick="switchTab('pdf')" data-i18n="tabPdf">3. PDF Studio</button>
    <button class="tab-btn" id="tabUtilBtn" onclick="switchTab('util')" data-i18n="tabUtil">4. Utilities & Documents Kit</button>
  </div>

  <!-- TAB 1 -->
  <div id="photoSection" class="grid">
    <div class="panel">
      <div class="panel-hdr">
        <h3 data-i18n="hdrPhotoPanel">Photo & Signature Editor</h3>
        <button class="btn danger sm" onclick="resetPhotoSection()" data-i18n="btnReset">Reset</button>
      </div>

      <div class="drop-zone" id="dropZone" onclick="choosePhoto()" data-i18n="dropZone">
        Drag & Drop photo here or click to browse
      </div>

      <div style="margin-bottom:8px;">
        <button class="btn purple" id="aiBgBtn" onclick="runAiBgRemove()" data-i18n="btnAiBg">Remove Background</button>
        <button class="btn" onclick="rotatePhoto(-90)">↺ 90°</button>
        <button class="btn" onclick="rotatePhoto(90)">↻ 90°</button>
        <button class="btn danger" onclick="resetCrop()" data-i18n="btnResetCrop">Reset Crop</button>
      </div>

      <div class="note-bar" id="presetNote">-</div>

      <div class="row">
        <div>
          <label data-i18n="lblPreset">Exam Preset</label>
          <select id="presetSelect" onchange="applyPreset(true)">
            <option value="MPSC_PHOTO">MPSC Photo (128×160)</option>
            <option value="MPSC_SIGN">MPSC Sign (128×55)</option>
            <option value="UPSC_PHOTO">UPSC Photo (400×400)</option>
            <option value="UPSC_SIGN">UPSC Sign (400×400)</option>
            <option value="SSC_SIGN">SSC 2026 Sign (709×236)</option>
            <option value="SSC_PHOTO">SSC Photo (350×450)</option>
            <option value="IBPS_PHOTO">IBPS / SBI Photo (200×230)</option>
            <option value="IBPS_SIGN">IBPS / SBI Sign (140×60)</option>
            <option value="IBPS_THUMB">IBPS Left Thumb (240×240)</option>
            <option value="IBPS_DECLARATION">IBPS Declaration (800×400)</option>
            <option value="RRB_SIGN">RRB Sign (200×80)</option>
            <option value="MH_POLICE_PHOTO">MH Police Photo (200×230)</option>
            <option value="MH_POLICE_SIGN">MH Police Sign (140×60)</option>
            <option value="PASSPORT_35X45">Passport 35×45mm</option>
            <option value="CUSTOM">Manual / Original</option>
          </select>
        </div>
        <div>
          <label data-i18n="lblTargetKb">Target Size (KB)</label>
          <input type="number" id="targetKb" value="35" min="5" max="10000" />
        </div>
      </div>

      <div class="row-3">
        <div><label data-i18n="lblWidth">Width (px)</label><input type="number" id="widthPx" value="128" min="20" max="5000" /></div>
        <div><label data-i18n="lblHeight">Height (px)</label><input type="number" id="heightPx" value="160" min="20" max="5000" /></div>
        <div>
          <label data-i18n="lblDpi">DPI</label>
          <input type="number" id="dpiInput" list="dpiList" value="200" min="72" max="1200" />
          <datalist id="dpiList"><option value="96"></option><option value="150"></option><option value="200"></option><option value="300"></option><option value="600"></option></datalist>
        </div>
      </div>

      <div class="row">
        <div><label data-i18n="lblNamePhoto">Name on Photo</label><input type="text" id="nameText" placeholder="RAVI PATIL" /></div>
        <div><label data-i18n="lblDatePhoto">Date on Photo</label><input type="text" id="dateText" placeholder="06-12-2026" /></div>
      </div>

      <div class="row-3">
        <div>
          <label data-i18n="lblBgColor">Background</label>
          <select id="bgMode" onchange="toggleCustomBg()">
            <option value="white" data-i18n="optWhite">White</option>
            <option value="lightblue" data-i18n="optLightBlue">Light Blue</option>
            <option value="passportblue" data-i18n="optPassBlue">Passport Blue</option>
            <option value="gray" data-i18n="optGray">Light Gray</option>
            <option value="custom" data-i18n="optCustom">Custom</option>
          </select>
        </div>
        <div id="customBgWrap" class="hidden">
          <label data-i18n="lblCustomColor">Pick Color</label>
          <input type="color" id="customBgColor" value="#ffffff" />
        </div>
        <div>
          <label data-i18n="lblFilter">Filter</label>
          <select id="filterMode" onchange="toggleSigThresh()">
            <option value="none" data-i18n="optNone">None</option>
            <option value="sig" data-i18n="optSigClean">Signature Clean</option>
            <option value="doc" data-i18n="optDocScan">Document Scan</option>
          </select>
        </div>
        <div id="sigThreshWrap" class="hidden">
          <label data-i18n="lblThresh">Threshold</label>
          <input type="number" id="sigThresh" value="175" min="50" max="240" />
        </div>
      </div>

      <div class="row">
        <div><label data-i18n="lblFilename">Save Filename</label><input type="text" id="saveFileName" value="mpscphoto" oninput="updateValidator()" /></div>
        <div style="display:flex;align-items:flex-end;gap:6px;">
          <button class="btn" style="flex:1;" onclick="runPhotoProcess()" data-i18n="btnProcess">Process</button>
          <button class="btn secondary" style="flex:1;" onclick="saveProcessedPhoto()" data-i18n="btnSaveJpg">Save JPG</button>
        </div>
      </div>

      <div class="validator-box">
        <label style="margin-bottom:6px;" data-i18n="lblValidator">Portal Validator</label>
        <div id="validatorList"></div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-hdr"><h3 data-i18n="hdrCrop">Interactive Crop</h3></div>
      <div class="canvas-wrap">
        <span id="canvasPlaceholder" data-i18n="cropPlaceholder">Load a photo to crop with mouse</span>
        <canvas id="cropCanvas"></canvas>
      </div>
      <div class="meta" id="srcInfo">-</div>

      <div class="panel-hdr"><h3 data-i18n="hdrOutput">Output Preview</h3></div>
      <div class="preview-box" id="previewBox"><span data-i18n="previewPlaceholder">Preview appears here</span></div>
      <div class="meta" id="outMeta">-</div>
    </div>
  </div>

  <!-- TAB 2 -->
  <div id="sheetSection" class="hidden">
    <div class="grid">
      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrPassSheet">Passport Print Sheet</h3>
          <button class="btn danger sm" onclick="resetPassportSheet()" data-i18n="btnReset">Reset</button>
        </div>

        <button class="btn secondary" onclick="pickSheetPhoto()" data-i18n="btnPickSheetPhoto">Select Photo</button>
        <div class="meta" id="sheetPhotoInfo" data-i18n="sheetPhotoDefault">Uses Tab 1 photo by default, or select a photo here</div>

        <div class="row">
          <div>
            <label data-i18n="lblPhotoPreset">Passport Size Preset</label>
            <select id="sheetPhotoPreset" onchange="applySheetPhotoPreset()">
              <option value="IN_PASS">Indian Passport / Exam (35 × 45 mm)</option>
              <option value="STAMP">Stamp Size (20 × 25 mm)</option>
              <option value="PAN">PAN Card Photo (25 × 35 mm)</option>
              <option value="US_VISA">US / Visa Square (51 × 51 mm)</option>
              <option value="MANUAL">Manual / Custom (mm)</option>
            </select>
          </div>
          <div>
            <label data-i18n="lblPaper">Paper Size</label>
            <select id="sheetPaper" onchange="toggleCustomPaper()">
              <option value="4x6">4×6 inch</option>
              <option value="A4">A4</option>
              <option value="CUSTOM">Custom (mm)</option>
            </select>
          </div>
        </div>

        <div id="customPaperRow" class="row hidden">
          <div><label data-i18n="lblPaperW">Paper Width (mm)</label><input type="number" id="paperWMm" value="152.4" step="0.1" /></div>
          <div><label data-i18n="lblPaperH">Paper Height (mm)</label><input type="number" id="paperHMm" value="101.6" step="0.1" /></div>
        </div>

        <div class="row-3">
          <div><label data-i18n="lblPhotoW">Photo Width (mm)</label><input type="number" id="photoWMm" value="35" step="0.5" oninput="markSheetManual()" /></div>
          <div><label data-i18n="lblPhotoH">Photo Height (mm)</label><input type="number" id="photoHMm" value="45" step="0.5" oninput="markSheetManual()" /></div>
          <div><label data-i18n="lblCopies">Copies</label><input type="number" id="sheetCopies" value="8" min="1" max="100" /></div>
        </div>

        <div class="row-4">
          <div><label data-i18n="lblDpi">DPI</label><input type="number" id="sheetDpi" value="300" min="100" max="600" /></div>
          <div>
            <label data-i18n="lblBorder">Cutting Border</label>
            <select id="sheetBorder"><option value="true" data-i18n="optYes">Yes</option><option value="false" data-i18n="optNo">No</option></select>
          </div>
          <div><label data-i18n="lblGap">Gap (px)</label><input type="number" id="sheetGap" value="28" min="4" max="120" /></div>
          <div><label data-i18n="lblMargin">Margin (px)</label><input type="number" id="sheetMargin" value="55" min="10" max="200" /></div>
        </div>

        <button class="btn" onclick="buildPrintSheet()" data-i18n="btnBuildSheet">Generate Sheet</button>
        <button class="btn secondary" onclick="saveSheetJpg()" data-i18n="btnSaveJpg">Save JPG</button>
        <button class="btn purple" onclick="saveSheetPdf()" data-i18n="btnSavePdf">Save PDF</button>
        <div class="meta" id="sheetMeta">-</div>
      </div>

      <div class="panel">
        <div class="panel-hdr"><h3 data-i18n="hdrSheetPrev">Sheet Preview</h3></div>
        <div class="preview-box" id="sheetPreviewBox" style="min-height:300px;"><span data-i18n="previewPlaceholder">Preview appears here</span></div>
      </div>
    </div>

    <div class="grid">
      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrIdCard">ID Card Print Maker</h3>
          <button class="btn danger sm" onclick="resetIdCard()" data-i18n="btnReset">Reset</button>
        </div>
        <button class="btn secondary" onclick="pickIdFront()" data-i18n="btnIdFront">Select Front</button>
        <button class="btn secondary" onclick="pickIdBack()" data-i18n="btnIdBack">Select Back</button>
        <div class="meta" id="idFrontInfo">-</div>
        <div class="meta" id="idBackInfo">-</div>

        <div class="row-3">
          <div><label data-i18n="lblPaper">Paper Size</label><select id="idPaper"><option value="A4">A4</option><option value="4x6">4×6 inch</option></select></div>
          <div>
            <label data-i18n="lblLayout">Layout</label>
            <select id="idLayout"><option value="side" data-i18n="optSide">Side by Side</option><option value="stack" data-i18n="optStack">Top & Bottom</option></select>
          </div>
          <div><label data-i18n="lblDpi">DPI</label><input type="number" id="idDpi" value="300" min="150" max="600" /></div>
        </div>

        <div class="row-4">
          <div><label data-i18n="lblCardW">Card Width (mm)</label><input type="number" id="idWMm" value="85.6" step="0.1" /></div>
          <div><label data-i18n="lblCardH">Card Height (mm)</label><input type="number" id="idHMm" value="54.0" step="0.1" /></div>
          <div><label data-i18n="lblIdGap">Gap (mm)</label><input type="number" id="idGapMm" value="8.0" min="0" max="80" step="0.5" /></div>
          <div>
            <label data-i18n="lblBorder">Cutting Border</label>
            <select id="idBorder"><option value="true" data-i18n="optYes">Yes</option><option value="false" data-i18n="optNo">No</option></select>
          </div>
        </div>

        <button class="btn" onclick="buildIdSheet()" data-i18n="btnBuildId">Generate ID Sheet</button>
        <button class="btn secondary" onclick="saveIdJpg()" data-i18n="btnSaveJpg">Save JPG</button>
        <button class="btn purple" onclick="saveIdPdf()" data-i18n="btnSavePdf">Save PDF</button>
        <div class="meta" id="idMeta">-</div>
      </div>

      <div class="panel">
        <div class="panel-hdr"><h3 data-i18n="hdrIdPrev">ID Card Preview</h3></div>
        <div class="preview-box" id="idPreviewBox" style="min-height:280px;"><span data-i18n="previewPlaceholder">Preview appears here</span></div>
      </div>
    </div>
  </div>

  <!-- TAB 3 -->
  <div id="pdfSection" class="hidden">
    <div class="panel">
      <div class="panel-hdr">
        <h3 data-i18n="hdrPdfMerge">PDF Merger & Compressor</h3>
        <button class="btn danger sm" onclick="resetPdfMerger()" data-i18n="btnReset">Reset</button>
      </div>
      <button class="btn secondary" onclick="addPdfFiles()" data-i18n="btnAddFiles">Add Images / PDFs</button>
      <button class="btn danger" onclick="clearPdfFiles()" data-i18n="btnClearList">Clear List</button>
      <ul class="file-list" id="pdfFileList"></ul>

      <div class="row-3">
        <div><label data-i18n="lblTargetKb">Target Size (KB)</label><input type="number" id="pdfTargetKb" value="200" min="20" max="10000" /></div>
        <div><label data-i18n="lblDpi">DPI</label><input type="number" id="pdfDpi" value="130" min="72" max="300" /></div>
        <div><label data-i18n="lblQuality">JPEG Quality</label><input type="number" id="pdfJpegQ" value="75" min="30" max="95" /></div>
      </div>

      <button class="btn" onclick="buildPdf()" data-i18n="btnBuildPdf">Build & Compress PDF</button>
      <button class="btn secondary" onclick="savePdf()" data-i18n="btnSavePdf">Save PDF</button>
      <div class="meta" id="pdfMeta">-</div>
    </div>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrPdf2Jpg">PDF to JPG Converter</h3>
          <button class="btn danger sm" onclick="resetPdfToJpg()" data-i18n="btnReset">Reset</button>
        </div>
        <button class="btn secondary" onclick="pickPdfToJpg()" data-i18n="btnPickPdf">Select PDF</button>
        <div class="meta" id="pdfToJpgInfo">-</div>
        <div class="row-3">
          <div><label data-i18n="lblPagesAll">Pages (blank = all)</label><input type="text" id="p2jRange" placeholder="1-3" /></div>
          <div><label data-i18n="lblTargetKb">Target KB</label><input type="number" id="p2jKb" value="150" min="15" max="2000" /></div>
          <div><label data-i18n="lblDpi">DPI</label><input type="number" id="p2jDpi" value="200" min="72" max="300" /></div>
        </div>
        <button class="btn" onclick="runPdfToJpg()" data-i18n="btnConvertSave">Convert & Save</button>
      </div>

      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrUnlock">PDF Password Remover</h3>
          <button class="btn danger sm" onclick="resetUnlockPdf()" data-i18n="btnReset">Reset</button>
        </div>
        <button class="btn secondary" onclick="pickUnlockPdf()" data-i18n="btnPickLocked">Select Locked PDF</button>
        <div class="meta" id="unlockPathInfo">-</div>
        <label data-i18n="lblPassword">PDF Password</label>
        <input type="password" id="pdfPassword" />
        <button class="btn" onclick="runUnlockPdf()" data-i18n="btnUnlockSave">Unlock & Save</button>
      </div>
    </div>

    <div class="panel">
      <div class="panel-hdr">
        <h3 data-i18n="hdrSplit">PDF Page Extractor</h3>
        <button class="btn danger sm" onclick="resetSplitPdf()" data-i18n="btnReset">Reset</button>
      </div>
      <button class="btn secondary" onclick="pickSplitPdf()" data-i18n="btnPickPdf">Select PDF</button>
      <div class="meta" id="splitPathInfo">-</div>
      <div class="row">
        <div><label data-i18n="lblPageRange">Page Range</label><input type="text" id="splitRange" placeholder="1-2, 4" /></div>
        <div style="display:flex;align-items:flex-end;"><button class="btn" onclick="runExtractPdf()" data-i18n="btnExtractSave">Extract & Save</button></div>
      </div>
    </div>
  </div>

  <!-- TAB 4 -->
  <div id="utilSection" class="hidden">
    <div class="panel">
      <div class="panel-hdr">
        <h3 data-i18n="hdrStrictJpg">Strict JPG Converter & EXIF Cleaner</h3>
        <button class="btn danger sm" onclick="resetStrictJpg()" data-i18n="btnReset">Reset</button>
      </div>
      <button class="btn secondary" onclick="pickStrictJpgFiles()" data-i18n="btnPickImages">Select Images</button>
      <div class="meta" id="strictJpgInfo">-</div>
      <div class="row-3">
        <div><label data-i18n="lblTargetKb">Target Size (KB)</label><input type="number" id="strictKb" value="100" min="10" max="5000" /></div>
        <div><label data-i18n="lblDpi">DPI</label><input type="number" id="strictDpi" value="200" min="72" max="600" /></div>
        <div style="display:flex;align-items:flex-end;"><button class="btn" onclick="runStrictJpg()" data-i18n="btnSaveCleanJpg">Save Clean JPG</button></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrAgeCalc">Exact Age Calculator</h3>
          <button class="btn danger sm" onclick="resetAgeCalc()" data-i18n="btnReset">Reset</button>
        </div>
        <div class="row">
          <div>
            <label data-i18n="lblDob">Date of Birth (DD/MM/YYYY)</label>
            <input type="text" id="dobInput" placeholder="DD/MM/YYYY" maxlength="10" oninput="formatDateInput(this)" />
          </div>
          <div>
            <label data-i18n="lblCutoff">Cut-off Date (DD/MM/YYYY)</label>
            <input type="text" id="cutoffInput" placeholder="DD/MM/YYYY" maxlength="10" oninput="formatDateInput(this)" />
          </div>
        </div>
        <button class="btn" onclick="calcAge()" data-i18n="btnCalcAge">Calculate Age</button>
        <div class="meta" id="ageResult">-</div>
      </div>

      <div class="panel">
        <div class="panel-hdr">
          <h3 data-i18n="hdrCgpa">CGPA to Percentage</h3>
          <button class="btn danger sm" onclick="resetCgpa()" data-i18n="btnReset">Reset</button>
        </div>
        <div class="row">
          <div><label data-i18n="lblCgpa">CGPA</label><input type="number" step="0.01" id="cgpaInput" placeholder="8.4" /></div>
          <div>
            <label data-i18n="lblMult">Multiplier</label>
            <input type="number" step="0.1" id="cgpaMult" list="cgpaList" value="9.5" />
            <datalist id="cgpaList"><option value="9.5"></option><option value="10.0"></option><option value="8.9"></option></datalist>
          </div>
        </div>
        <button class="btn" onclick="calcCgpa()" data-i18n="btnCalcCgpa">Calculate</button>
        <div class="meta" id="cgpaResult">-</div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-hdr">
        <h3 data-i18n="hdrDocsKit">One-Click Documents Kit</h3>
        <button class="btn danger sm" onclick="resetDocsKit()" data-i18n="btnReset">Reset</button>
      </div>
      <div>
        <button class="btn" onclick="addKitExtraFiles()" data-i18n="btnSelectKitFiles">Select Files</button>
        <button class="btn secondary" onclick="openKitPreviewModal()" data-i18n="btnExportZip">Preview & Save ZIP</button>
      </div>
      <div class="kit-grid" id="kitInlineGrid"></div>
    </div>
  </div>

  <script>
    const I18N = {
      en: {
        appTitle: "GovDoc Studio Pro",
        offlineBadge: "100% OFFLINE",
        aiDlTitle: "Downloading AI Model (U2NET ~176 MB)...",
        aiDlNote: "This lightweight AI model (~176 MB) downloads only once. Once saved in the app's folder, background removal works offline.",
        aiDlErr: "AI model download failed. Check internet connection: ",
        tabPhoto: "1. Photo & Sign",
        tabSheet: "2. Print Sheet & ID Card",
        tabPdf: "3. PDF Studio",
        tabUtil: "4. Utilities & Documents Kit",
        hdrPhotoPanel: "Photo & Signature Editor",
        btnReset: "Reset",
        dropZone: "Drag & Drop photo here or click to browse",
        btnAiBg: "Remove Background (AI)",
        btnAiBusy: "Processing AI...",
        btnResetCrop: "Reset Crop",
        lblPreset: "Exam Preset",
        lblTargetKb: "Target Size (KB)",
        lblWidth: "Width (px)",
        lblHeight: "Height (px)",
        lblDpi: "DPI",
        lblNamePhoto: "Name on Photo",
        lblDatePhoto: "Date on Photo",
        lblBgColor: "Background",
        optWhite: "White",
        optLightBlue: "Light Blue",
        optPassBlue: "Passport Blue",
        optGray: "Light Gray",
        optCustom: "Custom Color",
        lblCustomColor: "Pick Color",
        lblFilter: "Filter",
        optNone: "None",
        optSigClean: "Signature Clean",
        optDocScan: "Document Scan",
        lblThresh: "Threshold",
        lblFilename: "Save Filename",
        btnProcess: "Process",
        btnSaveJpg: "Save JPG",
        btnSavePdf: "Save PDF",
        lblValidator: "Portal Validator",
        hdrCrop: "Interactive Crop",
        cropPlaceholder: "Load a photo to crop with mouse",
        hdrOutput: "Output Preview",
        previewPlaceholder: "Preview appears here",
        hdrPassSheet: "Passport Print Sheet",
        btnPickSheetPhoto: "Select Photo",
        sheetPhotoDefault: "Uses Tab 1 photo by default, or select a photo here",
        lblPhotoPreset: "Passport Size Preset",
        lblPaper: "Paper Size",
        lblCopies: "Copies",
        lblPaperW: "Paper Width (mm)",
        lblPaperH: "Paper Height (mm)",
        lblPhotoW: "Photo Width (mm)",
        lblPhotoH: "Photo Height (mm)",
        lblBorder: "Cutting Border",
        optYes: "Yes",
        optNo: "No",
        lblGap: "Gap (px)",
        lblMargin: "Margin (px)",
        btnBuildSheet: "Generate Sheet",
        hdrSheetPrev: "Sheet Preview",
        hdrIdCard: "ID Card Print Maker",
        btnIdFront: "Select Front",
        btnIdBack: "Select Back",
        lblLayout: "Layout",
        optSide: "Side by Side",
        optStack: "Top & Bottom",
        lblCardW: "Card Width (mm)",
        lblCardH: "Card Height (mm)",
        lblIdGap: "Gap (mm)",
        btnBuildId: "Generate ID Sheet",
        hdrIdPrev: "ID Card Preview",
        hdrPdfMerge: "PDF Merger & Compressor",
        btnAddFiles: "Add Images / PDFs",
        btnClearList: "Clear List",
        lblQuality: "JPEG Quality",
        btnBuildPdf: "Build & Compress PDF",
        hdrPdf2Jpg: "PDF to JPG Converter",
        btnPickPdf: "Select PDF",
        lblPagesAll: "Pages (blank = all)",
        btnConvertSave: "Convert & Save",
        hdrUnlock: "PDF Password Remover",
        btnPickLocked: "Select Locked PDF",
        lblPassword: "PDF Password",
        btnUnlockSave: "Unlock & Save",
        hdrSplit: "PDF Page Extractor",
        lblPageRange: "Page Range",
        btnExtractSave: "Extract & Save",
        hdrStrictJpg: "Strict JPG Converter & EXIF Cleaner",
        btnPickImages: "Select Images",
        btnSaveCleanJpg: "Save Clean JPG",
        hdrAgeCalc: "Exact Age Calculator",
        lblDob: "Date of Birth (DD/MM/YYYY)",
        lblCutoff: "Cut-off Date (DD/MM/YYYY)",
        btnCalcAge: "Calculate Age",
        errBadDate: "Enter valid dates in DD/MM/YYYY format.",
        errCutBeforeDob: "Cut-off date must be after Date of Birth.",
        hdrCgpa: "CGPA to Percentage",
        lblCgpa: "CGPA",
        lblMult: "Multiplier",
        btnCalcCgpa: "Calculate",
        hdrDocsKit: "One-Click Documents Kit",
        btnSelectKitFiles: "Select Files",
        btnExportZip: "Preview & Save ZIP",
        hdrKitModal: "Preview & Select Documents for ZIP",
        btnCancel: "Cancel",
        btnConfirmZip: "Confirm & Save ZIP",
        kitEmpty: "No documents ready yet. Process files or click Select Files.",
        savedMsg: "Saved",
        origFmt: (w, h, kb, dpi) => `Original Photo: ${w}×${h} px | ${kb} KB | ${dpi} DPI`,
        ageFmt: (y, m, d) => `Exact Age: ${y} Years, ${m} Months, ${d} Days`,
        cgpaFmt: (p) => `Percentage: ${p}%`,
        valSize: (kb, min, max) => `Size: ${kb} KB (Expected: ${min}-${max} KB)`,
        valRes: (w, h, dpi) => `Resolution: ${w}×${h} px @ ${dpi} DPI`,
        valName: (f, max) => `Filename: ${f}.jpg (No spaces, max ${max} chars)`,
      },
      hi: {
        appTitle: "गवर्नमेंट डॉक स्टूडियो प्रो",
        offlineBadge: "100% ऑफलाइन",
        aiDlTitle: "AI मॉडल डाउनलोड हो रहा है (U2NET ~176 MB)...",
        aiDlNote: "यह हल्का AI मॉडल (~176 MB) केवल पहली बार डाउनलोड होगा। एक बार सेव होने के बाद बैकग्राउंड रिमूवल ऑफलाइन चलेगा।",
        aiDlErr: "AI मॉडल डाउनलोड विफल रहा। इंटरनेट कनेक्शन जांचें: ",
        tabPhoto: "1. फोटो और हस्ताक्षर",
        tabSheet: "2. प्रिंट शीट और आईडी कार्ड",
        tabPdf: "3. पीडीएफ स्टूडियो",
        tabUtil: "4. टूल्स और डॉक्यूमेंट्स किट",
        hdrPhotoPanel: "फोटो और हस्ताक्षर एडिटर",
        btnReset: "रीसेट",
        dropZone: "फोटो यहाँ खींचकर छोड़ें या क्लिक करके चुनें",
        btnAiBg: "बैकग्राउंड हटाएं (AI)",
        btnAiBusy: "AI प्रोसेस जारी है...",
        btnResetCrop: "क्रॉप रीसेट करें",
        lblPreset: "परीक्षा प्रीसेट",
        lblTargetKb: "लक्ष्य साइज (KB)",
        lblWidth: "चौड़ाई (px)",
        lblHeight: "ऊंचाई (px)",
        lblDpi: "डीपीआई",
        lblNamePhoto: "फोटो पर नाम",
        lblDatePhoto: "फोटो पर तारीख",
        lblBgColor: "बैकग्राउंड रंग",
        optWhite: "सफेद",
        optLightBlue: "हल्का नीला",
        optPassBlue: "पासपोर्ट नीला",
        optGray: "हल्का ग्रे",
        optCustom: "कस्टम रंग",
        lblCustomColor: "रंग चुनें",
        lblFilter: "फिल्टर",
        optNone: "कोई नहीं",
        optSigClean: "हस्ताक्षर साफ करें",
        optDocScan: "दस्तावेज़ स्कैन सुधारें",
        lblThresh: "थ्रेशोल्ड",
        lblFilename: "फाइल का नाम",
        btnProcess: "प्रोसेस करें",
        btnSaveJpg: "JPG सेव करें",
        btnSavePdf: "PDF सेव करें",
        lblValidator: "पोर्टल जांच",
        hdrCrop: "माउस से क्रॉप करें",
        cropPlaceholder: "क्रॉप करने के लिए फोटो चुनें",
        hdrOutput: "अंतिम प्रीव्यू",
        previewPlaceholder: "प्रीव्यू यहाँ दिखेगा",
        hdrPassSheet: "पासपोर्ट प्रिंट शीट",
        btnPickSheetPhoto: "फोटो चुनें",
        sheetPhotoDefault: "डिफ़ॉल्ट रूप से टैब 1 का फोटो उपयोग होता है, या यहाँ फोटो चुनें",
        lblPhotoPreset: "पासपोर्ट साइज प्रीसेट",
        lblPaper: "पेपर साइज",
        lblCopies: "कॉपी संख्या",
        lblPaperW: "पेपर चौड़ाई (mm)",
        lblPaperH: "पेपर ऊंचाई (mm)",
        lblPhotoW: "फोटो चौड़ाई (mm)",
        lblPhotoH: "फोटो ऊंचाई (mm)",
        lblBorder: "कटिंग बॉर्डर",
        optYes: "हाँ",
        optNo: "नहीं",
        lblGap: "दूरी (px)",
        lblMargin: "मार्जिन (px)",
        btnBuildSheet: "शीट बनाएं",
        hdrSheetPrev: "शीट प्रीव्यू",
        hdrIdCard: "आईडी कार्ड प्रिंट मेकर",
        btnIdFront: "आगे का भाग चुनें",
        btnIdBack: "पीछे का भाग चुनें",
        lblLayout: "लेआउट",
        optSide: "अगल-बगल",
        optStack: "ऊपर-नीचे",
        lblCardW: "कार्ड चौड़ाई (mm)",
        lblCardH: "कार्ड ऊंचाई (mm)",
        lblIdGap: "दोनों में दूरी (mm)",
        btnBuildId: "आईडी शीट बनाएं",
        hdrIdPrev: "आईडी कार्ड प्रीव्यू",
        hdrPdfMerge: "पीडीएफ मर्जर और कंप्रेसर",
        btnAddFiles: "फोटो / पीडीएफ जोड़ें",
        btnClearList: "सूची साफ करें",
        lblQuality: "क्वालिटी",
        btnBuildPdf: "पीडीएफ बनाएं",
        hdrPdf2Jpg: "पीडीएफ से JPG कन्वर्टर",
        btnPickPdf: "पीडीएफ चुनें",
        lblPagesAll: "पेज (खाली = सभी)",
        btnConvertSave: "कन्वर्ट और सेव करें",
        hdrUnlock: "पीडीएफ पासवर्ड हटाएं",
        btnPickLocked: "लॉक पीडीएफ चुनें",
        lblPassword: "पासवर्ड दर्ज करें",
        btnUnlockSave: "अनलॉक और सेव करें",
        hdrSplit: "पीडीएफ पेज निकालें",
        lblPageRange: "पेज नंबर",
        btnExtractSave: "पेज निकालें और सेव करें",
        hdrStrictJpg: "स्वच्छ JPG कन्वर्टर",
        btnPickImages: "इमेज चुनें",
        btnSaveCleanJpg: "JPG सेव करें",
        hdrAgeCalc: "सटीक आयु कैलकुलेटर",
        lblDob: "जन्म तिथि (DD/MM/YYYY)",
        lblCutoff: "कट-ऑफ तारीख (DD/MM/YYYY)",
        btnCalcAge: "आयु निकालें",
        errBadDate: "कृपया DD/MM/YYYY फॉर्मेट में सही तारीख दर्ज करें।",
        errCutBeforeDob: "कट-ऑफ तारीख जन्म तिथि के बाद होनी चाहिए।",
        hdrCgpa: "CGPA से प्रतिशत",
        lblCgpa: "CGPA दर्ज करें",
        lblMult: "गुणक",
        btnCalcCgpa: "प्रतिशत निकालें",
        hdrDocsKit: "वन-क्लिक डॉक्यूमेंट्स किट",
        btnSelectKitFiles: "फाइल्स चुनें",
        btnExportZip: "प्रीव्यू और ZIP सेव करें",
        hdrKitModal: "ZIP के लिए डॉक्यूमेंट्स जांचें और चुनें",
        btnCancel: "रद्द करें",
        btnConfirmZip: "ZIP सेव करें",
        kitEmpty: "कोई डॉक्यूमेंट तैयार नहीं है। फाइल्स प्रोसेस करें या चुनें।",
        savedMsg: "सेव हो गया",
        origFmt: (w, h, kb, dpi) => `मूल फोटो: ${w}×${h} px | ${kb} KB | ${dpi} DPI`,
        ageFmt: (y, m, d) => `सटीक आयु: ${y} वर्ष, ${m} महीने, ${d} दिन`,
        cgpaFmt: (p) => `प्रतिशत: ${p}%`,
        valSize: (kb, min, max) => `साइज: ${kb} KB (अपेक्षित: ${min}-${max} KB)`,
        valRes: (w, h, dpi) => `रिज़ॉल्यूशन: ${w}×${h} px @ ${dpi} DPI`,
        valName: (f, max) => `फाइल नाम: ${f}.jpg (स्पेस नहीं, अधिकतम ${max} अक्षर)`,
      },
      mr: {
        appTitle: "गव्हर्नमेंट डॉक स्टुडिओ प्रो",
        offlineBadge: "100% ऑफलाईन",
        aiDlTitle: "AI मॉडेल डाउनलोड होत आहे (U2NET ~176 MB)...",
        aiDlNote: "हे छोटे AI मॉडेल (~176 MB) फक्त पहिल्यांदाच डाउनलोड होईल. एकदा सेव्ह झाल्यावर बॅकग्राउंड रिमूव्हल ऑफलाईन चालेल.",
        aiDlErr: "AI मॉडेल डाउनलोड अयशस्वी झाले. इंटरनेट कनेक्शन तपासा: ",
        tabPhoto: "१. फोटो आणि सही",
        tabSheet: "२. प्रिंट शीट आणि आयडी कार्ड",
        tabPdf: "३. पीडीएफ स्टुडिओ",
        tabUtil: "४. विद्यार्थी टूल्स आणि डॉक्युमेंट्स किट",
        hdrPhotoPanel: "फोटो आणि सही एडिटर",
        btnReset: "रीसेट",
        dropZone: "फोटो येथे ओढून टाका किंवा क्लिक करून निवडा",
        btnAiBg: "बॅकग्राउंड काढा (AI)",
        btnAiBusy: "AI प्रोसेस चालू आहे...",
        btnResetCrop: "क्रॉप रीसेट करा",
        lblPreset: "परीक्षा प्रीसेट",
        lblTargetKb: "अपेक्षित साईज (KB)",
        lblWidth: "रुंदी (px)",
        lblHeight: "उंची (px)",
        lblDpi: "डीपीआय",
        lblNamePhoto: "फोटोवर नाव",
        lblDatePhoto: "फोटोवर तारीख",
        lblBgColor: "बॅकग्राउंड रंग",
        optWhite: "पांढरा",
        optLightBlue: "हलका निळा",
        optPassBlue: "पासपोर्ट निळा",
        optGray: "हलका राखाडी",
        optCustom: "वेगळा रंग",
        lblCustomColor: "रंग निवडा",
        lblFilter: "फिल्टर",
        optNone: "काही नाही",
        optSigClean: "सही स्वच्छ करा",
        optDocScan: "कागदपत्र स्कॅन सुधारा",
        lblThresh: "थ्रेशोल्ड",
        lblFilename: "फाईलचे नाव",
        btnProcess: "प्रोसेस करा",
        btnSaveJpg: "JPG सेव्ह करा",
        btnSavePdf: "PDF सेव्ह करा",
        lblValidator: "पोर्टल तपासणी",
        hdrCrop: "माऊसने क्रॉप करा",
        cropPlaceholder: "क्रॉप करण्यासाठी फोटो निवडा",
        hdrOutput: "अंतिम प्रिव्ह्यू",
        previewPlaceholder: "प्रिव्ह्यू येथे दिसेल",
        hdrPassSheet: "पासपोर्ट प्रिंट शीट",
        btnPickSheetPhoto: "फोटो निवडा",
        sheetPhotoDefault: "डिफॉल्ट टॅब १ चा फोटो वापरला जातो, किंवा येथे नवा फोटो निवडा",
        lblPhotoPreset: "पासपोर्ट साईज प्रीसेट",
        lblPaper: "पेपर साईज",
        lblCopies: "एकूण कॉपीज",
        lblPaperW: "पेपर रुंदी (mm)",
        lblPaperH: "पेपर उंची (mm)",
        lblPhotoW: "फोटो रुंदी (mm)",
        lblPhotoH: "फोटो उंची (mm)",
        lblBorder: "कटिंग बॉर्डर",
        optYes: "हो",
        optNo: "नाही",
        lblGap: "अंतर (px)",
        lblMargin: "मार्जिन (px)",
        btnBuildSheet: "शीट तयार करा",
        hdrSheetPrev: "शीट प्रिव्ह्यू",
        hdrIdCard: "आयडी कार्ड प्रिंट मेकर",
        btnIdFront: "पुढील बाजू निवडा",
        btnIdBack: "मागील बाजू निवडा",
        lblLayout: "मांडणी",
        optSide: "शेजारी-शेजारी",
        optStack: "वर-खाली",
        lblCardW: "कार्ड रुंदी (mm)",
        lblCardH: "कार्ड उंची (mm)",
        lblIdGap: "दोन्हींमधील अंतर (mm)",
        btnBuildId: "आयडी शीट तयार करा",
        hdrIdPrev: "आयडी कार्ड प्रिव्ह्यू",
        hdrPdfMerge: "पीडीएफ मर्जर आणि कॉम्प्रेसर",
        btnAddFiles: "फोटो / पीडीएफ जोडा",
        btnClearList: "यादी रिकामी करा",
        lblQuality: "क्वालिटी",
        btnBuildPdf: "पीडीएफ तयार करा",
        hdrPdf2Jpg: "पीडीएफ ते JPG कन्व्हर्टर",
        btnPickPdf: "पीडीएफ निवडा",
        lblPagesAll: "पाने (रिकामे = सर्व)",
        btnConvertSave: "कन्व्हर्ट आणि सेव्ह करा",
        hdrUnlock: "पीडीएफ पासवर्ड काढा",
        btnPickLocked: "लॉक पीडीएफ निवडा",
        lblPassword: "पासवर्ड टाका",
        btnUnlockSave: "लॉक काढा आणि सेव्ह करा",
        hdrSplit: "पीडीएफ पाने वेगळी काढा",
        lblPageRange: "पान क्रमांक",
        btnExtractSave: "पाने काढा आणि सेव्ह करा",
        hdrStrictJpg: "स्वच्छ JPG कन्व्हर्टर",
        btnPickImages: "इमेजेस निवडा",
        btnSaveCleanJpg: "JPG सेव्ह करा",
        hdrAgeCalc: "अचूक वय कॅल्क्युलेटर",
        lblDob: "जन्मतारीख (DD/MM/YYYY)",
        lblCutoff: "कट-ऑफ तारीख (DD/MM/YYYY)",
        btnCalcAge: "वय काढा",
        errBadDate: "कृपया DD/MM/YYYY फॉरमॅटमध्ये योग्य तारीख टाका.",
        errCutBeforeDob: "कट-ऑफ तारीख जन्मतारखेपेक्षा मोठी असावी.",
        hdrCgpa: "CGPA ते टक्केवारी",
        lblCgpa: "CGPA टाका",
        lblMult: "गुणक",
        btnCalcCgpa: "टक्केवारी काढा",
        hdrDocsKit: "वन-क्लिक डॉक्युमेंट्स किट",
        btnSelectKitFiles: "फाईल्स निवडा",
        btnExportZip: "प्रिव्ह्यू पहा आणि ZIP सेव्ह करा",
        hdrKitModal: "ZIP साठी डॉक्युमेंट्स तपासा आणि निवडा",
        btnCancel: "रद्द करा",
        btnConfirmZip: "ZIP सेव्ह करा",
        kitEmpty: "अद्याप कोणतेही डॉक्युमेंट नाही. फाईल्स प्रोसेस करा किंवा निवडा.",
        savedMsg: "सेव्ह झाले",
        origFmt: (w, h, kb, dpi) => `मूळ फोटो: ${w}×${h} px | ${kb} KB | ${dpi} DPI`,
        ageFmt: (y, m, d) => `अचूक वय: ${y} वर्षे, ${m} महिने, ${d} दिवस`,
        cgpaFmt: (p) => `टक्केवारी: ${p}%`,
        valSize: (kb, min, max) => `साईज: ${kb} KB (अपेक्षित: ${min}-${max} KB)`,
        valRes: (w, h, dpi) => `रिझोल्यूशन: ${w}×${h} px @ ${dpi} DPI`,
        valName: (f, max) => `फाईलचे नाव: ${f}.jpg (स्पेस नको, कमाल ${max} अक्षरे)`,
      },
    };

    const SHEET_PHOTO_PRESETS = {
      IN_PASS: { w: 35, h: 45 },
      STAMP: { w: 20, h: 25 },
      PAN: { w: 25, h: 35 },
      US_VISA: { w: 51, h: 51 },
    };

    function safeGetLang() {
      try { return localStorage.getItem("govdoc_lang") || "mr"; } catch (e) { return "mr"; }
    }
    function safeSetLang(lang) {
      try { localStorage.setItem("govdoc_lang", lang); } catch (e) {}
    }

    function getTodayDDMMYYYY() {
      const now = new Date();
      const dd = String(now.getDate()).padStart(2, "0");
      const mm = String(now.getMonth() + 1).padStart(2, "0");
      const yyyy = now.getFullYear();
      return `${dd}/${mm}/${yyyy}`;
    }

    function formatDateInput(el) {
      const digits = el.value.replace(/\D/g, "").slice(0, 8);
      let out = digits;
      if (digits.length > 4) out = `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`;
      else if (digits.length > 2) out = `${digits.slice(0, 2)}/${digits.slice(2)}`;
      el.value = out;
    }

    function parseDDMMYYYY(str) {
      const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((str || "").trim());
      if (!m) return null;
      const d = parseInt(m[1], 10);
      const mo = parseInt(m[2], 10);
      const y = parseInt(m[3], 10);
      if (mo < 1 || mo > 12 || d < 1 || d > 31 || y < 1900 || y > 2100) return null;
      const dt = new Date(y, mo - 1, d);
      if (dt.getFullYear() !== y || dt.getMonth() !== mo - 1 || dt.getDate() !== d) return null;
      return dt;
    }

    let currentLang = safeGetLang();
    let presets = {};
    let rotateDeg = 0;
    let useAiBg = false;
    let pendingAiRun = false;
    let lastPhotoB64 = "";
    let lastPhotoStats = null;

    const canvas = document.getElementById("cropCanvas");
    const ctx = canvas.getContext("2d");
    let canvasImg = null;
    let isDrawing = false;
    let startX = 0, startY = 0, endX = 0, endY = 0;
    let cropNorm = null;

    let sheetPhotoPath = "";
    let lastSheetJpgB64 = "", lastSheetPdfB64 = "", lastSheetPrevB64 = "";
    let idFrontPath = "", idBackPath = "", lastIdJpgB64 = "", lastIdPdfB64 = "", lastIdPrevB64 = "";
    let pdfQueue = [], lastPdfB64 = "", unlockPdfPath = "", splitPdfPath = "", pdfToJpgPath = "";
    let strictJpgPaths = [];

    let kitExtraItems = [];
    let kitGenChecked = { photo: true, sheet: true, idcard: true, pdf: true };

    function t(key) {
      return (I18N[currentLang] && I18N[currentLang][key]) || I18N.en[key] || key;
    }

    function setLang(lang) {
      if (!I18N[lang]) lang = "en";
      currentLang = lang;
      safeSetLang(lang);
      document.getElementById("langEn").classList.toggle("active", lang === "en");
      document.getElementById("langHi").classList.toggle("active", lang === "hi");
      document.getElementById("langMr").classList.toggle("active", lang === "mr");
      document.querySelectorAll("[data-i18n]").forEach((el) => {
        const key = el.getAttribute("data-i18n");
        if (I18N[lang][key]) el.textContent = I18N[lang][key];
      });
      if (!sheetPhotoPath) document.getElementById("sheetPhotoInfo").textContent = t("sheetPhotoDefault");
      updateValidator();
      renderKitGrid("kitInlineGrid");
    }

    document.addEventListener("DOMContentLoaded", () => {
      setLang(currentLang);
      document.getElementById("cutoffInput").value = getTodayDDMMYYYY();
      setupDragDrop();
      setupCropEvents();
    });

    window.addEventListener("pywebviewready", async () => {
      presets = await window.pywebview.api.get_presets();
      applyPreset(false);

      const check = await window.pywebview.api.check_and_download_ai_model();
      if (check.status === "downloading") {
        pendingAiRun = false;
        document.getElementById("aiProgBar").style.width = "0%";
        document.getElementById("aiProgStats").textContent = "0% (0 / 176 MB)";
        document.getElementById("aiModelModal").classList.remove("hidden");
      }
    });

    function switchTab(tab) {
      ["photo", "sheet", "pdf", "util"].forEach((x) => {
        document.getElementById(x + "Section").classList.toggle("hidden", x !== tab);
      });
      document.getElementById("tabPhotoBtn").classList.toggle("active", tab === "photo");
      document.getElementById("tabSheetBtn").classList.toggle("active", tab === "sheet");
      document.getElementById("tabPdfBtn").classList.toggle("active", tab === "pdf");
      document.getElementById("tabUtilBtn").classList.toggle("active", tab === "util");
      if (tab === "util") renderKitGrid("kitInlineGrid");
    }

    function toggleCustomBg() {
      document.getElementById("customBgWrap").classList.toggle("hidden", document.getElementById("bgMode").value !== "custom");
    }
    function toggleSigThresh() {
      document.getElementById("sigThreshWrap").classList.toggle("hidden", document.getElementById("filterMode").value !== "sig");
    }
    function toggleCustomPaper() {
      const paper = document.getElementById("sheetPaper").value;
      document.getElementById("customPaperRow").classList.toggle("hidden", paper !== "CUSTOM");
      if (paper === "A4") document.getElementById("sheetCopies").value = 30;
      else if (paper === "4x6") document.getElementById("sheetCopies").value = 8;
    }

    function applySheetPhotoPreset() {
      const key = document.getElementById("sheetPhotoPreset").value;
      const p = SHEET_PHOTO_PRESETS[key];
      if (!p) return;
      document.getElementById("photoWMm").value = p.w;
      document.getElementById("photoHMm").value = p.h;
    }

    function markSheetManual() {
      document.getElementById("sheetPhotoPreset").value = "MANUAL";
    }

    function setupDragDrop() {
      const dz = document.getElementById("dropZone");
      ["dragenter", "dragover"].forEach((evt) => dz.addEventListener(evt, (e) => { e.preventDefault(); dz.classList.add("dragover"); }));
      ["dragleave", "drop"].forEach((evt) => dz.addEventListener(evt, (e) => { e.preventDefault(); dz.classList.remove("dragover"); }));
      dz.addEventListener("drop", (e) => {
        const file = e.dataTransfer.files && e.dataTransfer.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = async () => {
          rotateDeg = 0; useAiBg = false; cropNorm = null;
          handleLoadedCanvas(await window.pywebview.api.load_photo_from_b64(file.name, reader.result), true);
        };
        reader.readAsDataURL(file);
      });
    }

    function setupCropEvents() {
      const getPos = (e) => {
        const rect = canvas.getBoundingClientRect();
        return {
          x: Math.max(0, Math.min(canvas.width, (e.clientX - rect.left) * (canvas.width / rect.width))),
          y: Math.max(0, Math.min(canvas.height, (e.clientY - rect.top) * (canvas.height / rect.height))),
        };
      };
      canvas.addEventListener("mousedown", (e) => {
        if (!canvasImg) return;
        const p = getPos(e);
        startX = endX = p.x; startY = endY = p.y; isDrawing = true;
      });
      canvas.addEventListener("mousemove", (e) => {
        if (!isDrawing) return;
        const p = getPos(e);
        endX = p.x; endY = p.y; redrawCropCanvas();
      });
      window.addEventListener("mouseup", () => {
        if (!isDrawing) return;
        isDrawing = false;
        const x1 = Math.min(startX, endX), y1 = Math.min(startY, endY);
        const x2 = Math.max(startX, endX), y2 = Math.max(startY, endY);
        if (x2 - x1 > 12 && y2 - y1 > 12) {
          cropNorm = [x1 / canvas.width, y1 / canvas.height, x2 / canvas.width, y2 / canvas.height];
          runPhotoProcess();
        }
      });
    }

    function redrawCropCanvas() {
      if (!canvasImg) return;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(canvasImg, 0, 0, canvas.width, canvas.height);
      let rx, ry, rw, rh;
      if (isDrawing) {
        rx = Math.min(startX, endX); ry = Math.min(startY, endY);
        rw = Math.abs(endX - startX); rh = Math.abs(endY - startY);
      } else if (cropNorm) {
        rx = cropNorm[0] * canvas.width; ry = cropNorm[1] * canvas.height;
        rw = (cropNorm[2] - cropNorm[0]) * canvas.width; rh = (cropNorm[3] - cropNorm[1]) * canvas.height;
      } else return;

      ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
      ctx.fillRect(0, 0, canvas.width, ry);
      ctx.fillRect(0, ry + rh, canvas.width, canvas.height - (ry + rh));
      ctx.fillRect(0, ry, rx, rh);
      ctx.fillRect(rx + rw, ry, canvas.width - (rx + rw), rh);
      ctx.strokeStyle = "#FFD23F"; ctx.lineWidth = 3;
      ctx.strokeRect(rx, ry, rw, rh);
    }

    function handleLoadedCanvas(res, isFreshLoad) {
      if (!res.ok) return alert(res.error);
      document.getElementById("srcInfo").textContent =
        `${res.name} | ${res.orig_w}×${res.orig_h} px | ${res.orig_kb_exact} KB | ${res.orig_dpi} DPI`;

      if (isFreshLoad) {
        document.getElementById("presetSelect").value = "CUSTOM";
        document.getElementById("widthPx").value = res.orig_w;
        document.getElementById("heightPx").value = res.orig_h;
        document.getElementById("targetKb").value = res.orig_kb;
        document.getElementById("dpiInput").value = res.orig_dpi;
        document.getElementById("presetNote").textContent = t("origFmt")(res.orig_w, res.orig_h, res.orig_kb_exact, res.orig_dpi);
        const cleanBase = (res.name || "photo").replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_-]+/g, "_").slice(0, 25) || "photo";
        document.getElementById("saveFileName").value = cleanBase;
      } else {
        document.getElementById("widthPx").value = res.orig_w;
        document.getElementById("heightPx").value = res.orig_h;
      }

      document.getElementById("canvasPlaceholder").style.display = "none";
      canvas.style.display = "block";
      const img = new Image();
      img.onload = () => {
        canvasImg = img;
        const maxW = 460;
        const scale = img.width > maxW ? maxW / img.width : 1;
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        redrawCropCanvas();
        runPhotoProcess();
      };
      img.src = "data:image/png;base64," + res.canvas_b64;
    }

    function resetCrop() { cropNorm = null; redrawCropCanvas(); if (canvasImg) runPhotoProcess(); }

    function applyPreset(triggerProcess) {
      const key = document.getElementById("presetSelect").value;
      const p = presets[key];
      if (!p) return;
      document.getElementById("widthPx").value = p.width;
      document.getElementById("heightPx").value = p.height;
      document.getElementById("targetKb").value = p.default_kb;
      document.getElementById("dpiInput").value = p.dpi;
      document.getElementById("saveFileName").value = p.filename;
      document.getElementById("presetNote").textContent = p.note;
      document.getElementById("filterMode").value = key.includes("SIGN") ? "sig" : "none";
      toggleSigThresh();
      updateValidator();
      if (triggerProcess && canvasImg) runPhotoProcess();
    }

    function updateValidator() {
      const box = document.getElementById("validatorList");
      box.textContent = "";
      if (!lastPhotoStats) {
        const empty = document.createElement("div");
        empty.className = "val-item";
        empty.textContent = "-";
        box.appendChild(empty);
        return;
      }
      const key = document.getElementById("presetSelect").value;
      const p = presets[key];
      if (!p) return;
      const fname = (document.getElementById("saveFileName").value || "").trim();
      const kbOk = lastPhotoStats.size_kb >= p.min_kb && lastPhotoStats.size_kb <= p.max_kb;
      const dimOk = key === "CUSTOM" || (lastPhotoStats.out_w === p.width && lastPhotoStats.out_h >= p.height);
      const nameClean = /^[A-Za-z0-9_-]+$/.test(fname) && fname.length <= p.max_name && fname.length > 0;

      [
        { ok: kbOk, text: t("valSize")(lastPhotoStats.size_kb, p.min_kb, p.max_kb) },
        { ok: dimOk, text: t("valRes")(lastPhotoStats.out_w, lastPhotoStats.out_h, lastPhotoStats.dpi) },
        { ok: nameClean, text: t("valName")(fname, p.max_name) },
      ].forEach((it) => {
        const div = document.createElement("div");
        div.className = `val-item ${it.ok ? "val-ok" : "val-bad"}`;
        div.textContent = `${it.ok ? "✅" : "❌"} ${it.text}`;
        box.appendChild(div);
      });
    }

    async function choosePhoto() {
      const files = await window.pywebview.api.pick_files(false, false, true);
      if (files && files.length > 0) {
        rotateDeg = 0; useAiBg = false; cropNorm = null;
        handleLoadedCanvas(await window.pywebview.api.load_photo_from_path(files[0]), true);
      }
    }

    async function rotatePhoto(delta) {
      if (!canvasImg) return;
      rotateDeg = (rotateDeg + delta + 360) % 360;
      cropNorm = null;
      handleLoadedCanvas(await window.pywebview.api.get_rotated_canvas(rotateDeg, useAiBg), false);
    }

    window.updateAiModelProgress = function(percent, sizeText) {
      document.getElementById("aiProgBar").style.width = percent + "%";
      document.getElementById("aiProgStats").textContent = `${percent}% (${sizeText})`;
    };
    window.onAiModelDownloadComplete = function() {
      document.getElementById("aiModelModal").classList.add("hidden");
      if (pendingAiRun) {
        pendingAiRun = false;
        executeAiBgRemove();
      }
    };
    window.onAiModelDownloadError = function(err) {
      document.getElementById("aiModelModal").classList.add("hidden");
      const wasUserInitiated = pendingAiRun;
      pendingAiRun = false;
      const btn = document.getElementById("aiBgBtn");
      btn.disabled = false;
      btn.textContent = t("btnAiBg");
      if (wasUserInitiated) {
        alert(t("aiDlErr") + err);
      }
    };

    async function executeAiBgRemove() {
      const btn = document.getElementById("aiBgBtn");
      btn.disabled = true; btn.textContent = t("btnAiBusy");
      try {
        const res = await window.pywebview.api.remove_background_ai(rotateDeg);
        if (!res.ok) return alert(res.error);
        useAiBg = true; handleLoadedCanvas(res, false);
      } finally {
        btn.disabled = false; btn.textContent = t("btnAiBg");
      }
    }

    async function runAiBgRemove() {
      if (!canvasImg) return;
      const btn = document.getElementById("aiBgBtn");
      btn.disabled = true; btn.textContent = t("btnAiBusy");
      const check = await window.pywebview.api.check_and_download_ai_model();
      if (check.status === "downloading") {
        pendingAiRun = true;
        document.getElementById("aiProgBar").style.width = "0%";
        document.getElementById("aiProgStats").textContent = "0% (0 / 176 MB)";
        document.getElementById("aiModelModal").classList.remove("hidden");
        return;
      }
      await executeAiBgRemove();
    }

    function setPreviewImage(boxId, b64) {
      const box = document.getElementById(boxId);
      box.textContent = "";
      const img = document.createElement("img");
      img.src = "data:image/jpeg;base64," + b64;
      box.appendChild(img);
    }

    function setPreviewPlaceholder(boxId) {
      const box = document.getElementById(boxId);
      box.textContent = "";
      const sp = document.createElement("span");
      sp.textContent = t("previewPlaceholder");
      box.appendChild(sp);
    }

    async function runPhotoProcess() {
      if (!canvasImg) return;
      const filterMode = document.getElementById("filterMode").value;
      const presetKey = document.getElementById("presetSelect").value;
      const p = presets[presetKey] || { min_kb: 0 };
      const res = await window.pywebview.api.process_image({
        width: document.getElementById("widthPx").value,
        height: document.getElementById("heightPx").value,
        target_kb: document.getElementById("targetKb").value,
        min_kb: presetKey === "CUSTOM" ? 0 : p.min_kb,
        dpi: document.getElementById("dpiInput").value,
        rotate_deg: rotateDeg,
        crop_norm: cropNorm,
        use_ai_bg: useAiBg,
        sig_clean: filterMode === "sig",
        sig_thresh: document.getElementById("sigThresh").value,
        doc_enhance: filterMode === "doc",
        name_text: document.getElementById("nameText").value,
        date_text: document.getElementById("dateText").value,
        bg_mode: document.getElementById("bgMode").value,
        custom_bg: document.getElementById("customBgColor").value,
      });
      if (!res.ok) return alert(res.error);
      lastPhotoB64 = res.preview_b64;
      lastPhotoStats = res;
      setPreviewImage("previewBox", lastPhotoB64);
      document.getElementById("outMeta").textContent = `${res.size_kb} KB | ${res.out_w}×${res.out_h} px @ ${res.dpi} DPI | ${rotateDeg}°`;
      updateValidator();
    }

    async function saveProcessedPhoto() {
      if (!lastPhotoB64) return;
      let fname = (document.getElementById("saveFileName").value || "document").trim().replace(/[<>:"/\\|?*]+/g, "_");
      if (!fname.toLowerCase().endsWith(".jpg") && !fname.toLowerCase().endsWith(".jpeg")) fname += ".jpg";
      const res = await window.pywebview.api.save_file(fname, lastPhotoB64, ["JPEG Image (*.jpg)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    // RESET FUNCTIONS FOR EVERY MENU
    async function resetPhotoSection() {
      await window.pywebview.api.clear_photo_state();
      canvasImg = null; rotateDeg = 0; useAiBg = false; cropNorm = null;
      lastPhotoB64 = ""; lastPhotoStats = null;
      canvas.style.display = "none";
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      document.getElementById("canvasPlaceholder").style.display = "inline";
      document.getElementById("srcInfo").textContent = "-";
      document.getElementById("outMeta").textContent = "-";
      document.getElementById("nameText").value = "";
      document.getElementById("dateText").value = "";
      document.getElementById("bgMode").value = "white";
      toggleCustomBg();
      document.getElementById("presetSelect").value = "MPSC_PHOTO";
      applyPreset(false);
      setPreviewPlaceholder("previewBox");
      updateValidator();
    }

    function resetPassportSheet() {
      sheetPhotoPath = ""; lastSheetJpgB64 = ""; lastSheetPdfB64 = ""; lastSheetPrevB64 = "";
      document.getElementById("sheetPhotoInfo").textContent = t("sheetPhotoDefault");
      document.getElementById("sheetPhotoPreset").value = "IN_PASS";
      applySheetPhotoPreset();
      document.getElementById("sheetPaper").value = "4x6";
      toggleCustomPaper();
      document.getElementById("sheetCopies").value = 8;
      document.getElementById("sheetDpi").value = 300;
      document.getElementById("sheetBorder").value = "true";
      document.getElementById("sheetGap").value = 28;
      document.getElementById("sheetMargin").value = 55;
      document.getElementById("sheetMeta").textContent = "-";
      setPreviewPlaceholder("sheetPreviewBox");
    }

    function resetIdCard() {
      idFrontPath = ""; idBackPath = ""; lastIdJpgB64 = ""; lastIdPdfB64 = ""; lastIdPrevB64 = "";
      document.getElementById("idFrontInfo").textContent = "-";
      document.getElementById("idBackInfo").textContent = "-";
      document.getElementById("idPaper").value = "A4";
      document.getElementById("idLayout").value = "side";
      document.getElementById("idDpi").value = 300;
      document.getElementById("idWMm").value = 85.6;
      document.getElementById("idHMm").value = 54.0;
      document.getElementById("idGapMm").value = 8.0;
      document.getElementById("idBorder").value = "true";
      document.getElementById("idMeta").textContent = "-";
      setPreviewPlaceholder("idPreviewBox");
    }

    function resetPdfMerger() {
      clearPdfFiles();
      document.getElementById("pdfTargetKb").value = 200;
      document.getElementById("pdfDpi").value = 130;
      document.getElementById("pdfJpegQ").value = 75;
      document.getElementById("pdfMeta").textContent = "-";
    }

    function resetPdfToJpg() {
      pdfToJpgPath = "";
      document.getElementById("pdfToJpgInfo").textContent = "-";
      document.getElementById("p2jRange").value = "";
      document.getElementById("p2jKb").value = 150;
      document.getElementById("p2jDpi").value = 200;
    }

    function resetUnlockPdf() {
      unlockPdfPath = "";
      document.getElementById("unlockPathInfo").textContent = "-";
      document.getElementById("pdfPassword").value = "";
    }

    function resetSplitPdf() {
      splitPdfPath = "";
      document.getElementById("splitPathInfo").textContent = "-";
      document.getElementById("splitRange").value = "";
    }

    function resetStrictJpg() {
      strictJpgPaths = [];
      document.getElementById("strictJpgInfo").textContent = "-";
      document.getElementById("strictKb").value = 100;
      document.getElementById("strictDpi").value = 200;
    }

    function resetAgeCalc() {
      document.getElementById("dobInput").value = "";
      document.getElementById("cutoffInput").value = getTodayDDMMYYYY();
      document.getElementById("ageResult").textContent = "-";
    }

    function resetCgpa() {
      document.getElementById("cgpaInput").value = "";
      document.getElementById("cgpaMult").value = 9.5;
      document.getElementById("cgpaResult").textContent = "-";
    }

    function resetDocsKit() {
      kitExtraItems = [];
      kitGenChecked = { photo: true, sheet: true, idcard: true, pdf: true };
      renderKitGrid("kitInlineGrid");
    }

    // PASSPORT SHEET
    async function pickSheetPhoto() {
      const files = await window.pywebview.api.pick_files(false, false, true);
      if (files && files.length > 0) {
        sheetPhotoPath = files[0];
        document.getElementById("sheetPhotoInfo").textContent = sheetPhotoPath;
      }
    }

    async function buildPrintSheet() {
      const res = await window.pywebview.api.build_passport_sheet({
        photo_path: sheetPhotoPath,
        paper: document.getElementById("sheetPaper").value,
        paper_w_mm: document.getElementById("paperWMm").value,
        paper_h_mm: document.getElementById("paperHMm").value,
        photo_w_mm: document.getElementById("photoWMm").value,
        photo_h_mm: document.getElementById("photoHMm").value,
        copies: document.getElementById("sheetCopies").value,
        dpi: document.getElementById("sheetDpi").value,
        show_border: document.getElementById("sheetBorder").value === "true",
        gap_px: document.getElementById("sheetGap").value,
        margin_px: document.getElementById("sheetMargin").value,
      });
      if (!res.ok) return alert(res.error);
      lastSheetJpgB64 = res.jpg_b64; lastSheetPdfB64 = res.pdf_b64; lastSheetPrevB64 = res.preview_b64;
      setPreviewImage("sheetPreviewBox", res.preview_b64);
      document.getElementById("sheetMeta").textContent = `${res.paper} | ${res.placed}/${res.max_fit} | ${res.size_kb} KB`;
    }
    async function saveSheetJpg() {
      if (!lastSheetJpgB64) return;
      const res = await window.pywebview.api.save_file("Passport_Sheet.jpg", lastSheetJpgB64, ["JPEG Image (*.jpg)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }
    async function saveSheetPdf() {
      if (!lastSheetPdfB64) return;
      const res = await window.pywebview.api.save_file("Passport_Sheet.pdf", lastSheetPdfB64, ["PDF Document (*.pdf)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    // ID CARD
    async function pickIdFront() {
      const files = await window.pywebview.api.pick_files(false, false, true);
      if (files && files.length > 0) { idFrontPath = files[0]; document.getElementById("idFrontInfo").textContent = idFrontPath; }
    }
    async function pickIdBack() {
      const files = await window.pywebview.api.pick_files(false, false, true);
      if (files && files.length > 0) { idBackPath = files[0]; document.getElementById("idBackInfo").textContent = idBackPath; }
    }
    async function buildIdSheet() {
      const res = await window.pywebview.api.build_id_card_sheet({
        front_path: idFrontPath,
        back_path: idBackPath,
        paper: document.getElementById("idPaper").value,
        layout: document.getElementById("idLayout").value,
        dpi: document.getElementById("idDpi").value,
        card_w_mm: document.getElementById("idWMm").value,
        card_h_mm: document.getElementById("idHMm").value,
        gap_mm: document.getElementById("idGapMm").value,
        show_border: document.getElementById("idBorder").value === "true",
      });
      if (!res.ok) return alert(res.error);
      lastIdJpgB64 = res.jpg_b64; lastIdPdfB64 = res.pdf_b64; lastIdPrevB64 = res.preview_b64;
      setPreviewImage("idPreviewBox", res.preview_b64);
      document.getElementById("idMeta").textContent = `${res.size_kb} KB`;
    }
    async function saveIdJpg() {
      if (!lastIdJpgB64) return;
      const res = await window.pywebview.api.save_file("ID_Card_Print.jpg", lastIdJpgB64, ["JPEG Image (*.jpg)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }
    async function saveIdPdf() {
      if (!lastIdPdfB64) return;
      const res = await window.pywebview.api.save_file("ID_Card_Print.pdf", lastIdPdfB64, ["PDF Document (*.pdf)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    // PDF STUDIO
    async function addPdfFiles() {
      try {
        const files = await window.pywebview.api.pick_files(true, false, false);
        if (files && files.length > 0) { pdfQueue = pdfQueue.concat(files); renderPdfList(); }
      } catch (err) {
        alert(String(err));
      }
    }
    function clearPdfFiles() { pdfQueue = []; lastPdfB64 = ""; renderPdfList(); }
    function movePdfItem(idx, dir) {
      const target = idx + dir; if (target < 0 || target >= pdfQueue.length) return;
      [pdfQueue[idx], pdfQueue[target]] = [pdfQueue[target], pdfQueue[idx]]; renderPdfList();
    }
    function removePdfItem(idx) { pdfQueue.splice(idx, 1); renderPdfList(); }

    function renderPdfList() {
      const ul = document.getElementById("pdfFileList");
      ul.textContent = "";
      pdfQueue.forEach((f, i) => {
        const li = document.createElement("li");
        const nameSpan = document.createElement("span");
        nameSpan.textContent = `${i + 1}. ${f}`;

        const ctrlSpan = document.createElement("span");
        const upBtn = document.createElement("button");
        upBtn.className = "btn sm"; upBtn.textContent = "↑"; upBtn.onclick = () => movePdfItem(i, -1);
        const downBtn = document.createElement("button");
        downBtn.className = "btn sm"; downBtn.textContent = "↓"; downBtn.onclick = () => movePdfItem(i, 1);
        const rmBtn = document.createElement("button");
        rmBtn.className = "btn danger sm"; rmBtn.textContent = "✕"; rmBtn.onclick = () => removePdfItem(i);

        ctrlSpan.append(upBtn, downBtn, rmBtn);
        li.append(nameSpan, ctrlSpan);
        ul.appendChild(li);
      });
    }

    async function buildPdf() {
      const res = await window.pywebview.api.merge_and_compress_pdf({
        paths: pdfQueue,
        target_kb: document.getElementById("pdfTargetKb").value,
        dpi: document.getElementById("pdfDpi").value,
        jpeg_q: document.getElementById("pdfJpegQ").value,
      });
      if (!res.ok) return alert(res.error);
      lastPdfB64 = res.pdf_b64;
      document.getElementById("pdfMeta").textContent = `${res.pages} pages | ${res.size_kb} KB`;
    }
    async function savePdf() {
      if (!lastPdfB64) return;
      const res = await window.pywebview.api.save_file("Combined_Documents.pdf", lastPdfB64, ["PDF Document (*.pdf)", "All files (*.*)"]);
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    async function pickPdfToJpg() {
      const files = await window.pywebview.api.pick_files(false, true, false);
      if (files && files.length > 0) { pdfToJpgPath = files[0]; document.getElementById("pdfToJpgInfo").textContent = pdfToJpgPath; }
    }
    async function runPdfToJpg() {
      const res = await window.pywebview.api.pdf_to_jpg({
        path: pdfToJpgPath,
        range_str: document.getElementById("p2jRange").value,
        target_kb: document.getElementById("p2jKb").value,
        dpi: document.getElementById("p2jDpi").value,
      });
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    async function pickUnlockPdf() {
      const files = await window.pywebview.api.pick_files(false, true, false);
      if (files && files.length > 0) { unlockPdfPath = files[0]; document.getElementById("unlockPathInfo").textContent = unlockPdfPath; }
    }
    async function runUnlockPdf() {
      const res = await window.pywebview.api.unlock_pdf(unlockPdfPath, document.getElementById("pdfPassword").value);
      if (!res.ok) return alert(res.error);
      const saved = await window.pywebview.api.save_file("Unlocked_Document.pdf", res.pdf_b64, ["PDF Document (*.pdf)", "All files (*.*)"]);
      if (saved.ok) alert(`${t("savedMsg")} (${saved.size_kb} KB): ${saved.path}`);
      else if (!saved.cancelled) alert(saved.error);
    }

    async function pickSplitPdf() {
      const files = await window.pywebview.api.pick_files(false, true, false);
      if (files && files.length > 0) { splitPdfPath = files[0]; document.getElementById("splitPathInfo").textContent = splitPdfPath; }
    }
    async function runExtractPdf() {
      const res = await window.pywebview.api.extract_pdf_pages(splitPdfPath, document.getElementById("splitRange").value);
      if (!res.ok) return alert(res.error);
      const saved = await window.pywebview.api.save_file("Extracted_Pages.pdf", res.pdf_b64, ["PDF Document (*.pdf)", "All files (*.*)"]);
      if (saved.ok) alert(`${t("savedMsg")} (${saved.size_kb} KB): ${saved.path}`);
      else if (!saved.cancelled) alert(saved.error);
    }

    // UTILITIES
    async function pickStrictJpgFiles() {
      const files = await window.pywebview.api.pick_files(true, false, true);
      if (files && files.length > 0) {
        strictJpgPaths = files;
        document.getElementById("strictJpgInfo").textContent = `${files.length}: ${files.map(f => f.split(/[\\/]/).pop()).join(", ")}`;
      }
    }
    async function runStrictJpg() {
      const res = await window.pywebview.api.strict_jpg_convert({
        paths: strictJpgPaths,
        target_kb: document.getElementById("strictKb").value,
        dpi: document.getElementById("strictDpi").value,
      });
      if (res.ok) alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      else if (!res.cancelled) alert(res.error);
    }

    function calcAge() {
      const dob = parseDDMMYYYY(document.getElementById("dobInput").value);
      const cut = parseDDMMYYYY(document.getElementById("cutoffInput").value);
      if (!dob || !cut) {
        alert(t("errBadDate"));
        return;
      }
      if (cut < dob) {
        alert(t("errCutBeforeDob"));
        return;
      }
      let y = cut.getFullYear() - dob.getFullYear();
      let m = cut.getMonth() - dob.getMonth();
      let d = cut.getDate() - dob.getDate();
      if (d < 0) {
        m -= 1;
        d += new Date(cut.getFullYear(), cut.getMonth(), 0).getDate();
      }
      if (m < 0) {
        y -= 1;
        m += 12;
      }
      document.getElementById("ageResult").textContent = t("ageFmt")(y, m, d);
    }

    function calcCgpa() {
      const cgpa = parseFloat(document.getElementById("cgpaInput").value);
      const mult = parseFloat(document.getElementById("cgpaMult").value);
      if (isNaN(cgpa) || isNaN(mult) || cgpa <= 0 || cgpa > 10) return;
      document.getElementById("cgpaResult").textContent = t("cgpaFmt")(Math.min(100, cgpa * mult).toFixed(2));
    }

    // ONE-CLICK DOCUMENTS KIT (PREVIEW + SELECT FILES)
    function collectAllKitEntries() {
      const entries = [];
      if (lastPhotoB64) {
        let fname = (document.getElementById("saveFileName").value || "document").trim().replace(/[<>:"/\\|?*]+/g, "_");
        if (!fname.toLowerCase().endsWith(".jpg")) fname += ".jpg";
        entries.push({ key: "photo", type: "gen", name: fname, b64: lastPhotoB64, thumb_b64: lastPhotoB64, checked: kitGenChecked.photo });
      }
      if (lastSheetPdfB64) {
        entries.push({ key: "sheet", type: "gen", name: "Passport_Print_Sheet.pdf", b64: lastSheetPdfB64, thumb_b64: lastSheetPrevB64, checked: kitGenChecked.sheet });
      }
      if (lastIdPdfB64) {
        entries.push({ key: "idcard", type: "gen", name: "ID_Card_Print_Sheet.pdf", b64: lastIdPdfB64, thumb_b64: lastIdPrevB64, checked: kitGenChecked.idcard });
      }
      if (lastPdfB64) {
        entries.push({ key: "pdf", type: "gen", name: "Combined_Documents.pdf", b64: lastPdfB64, thumb_b64: "", checked: kitGenChecked.pdf });
      }
      kitExtraItems.forEach((it, idx) => {
        entries.push({ key: "extra_" + idx, extraIdx: idx, type: "extra", name: it.name, path: it.path, thumb_b64: it.thumb_b64, checked: it.checked });
      });
      return entries;
    }

    function renderKitGrid(containerId) {
      const grid = document.getElementById(containerId);
      if (!grid) return;
      grid.textContent = "";
      const entries = collectAllKitEntries();
      if (entries.length === 0) {
        const msg = document.createElement("div");
        msg.className = "meta";
        msg.style.gridColumn = "1 / -1";
        msg.textContent = t("kitEmpty");
        grid.appendChild(msg);
        return;
      }

      entries.forEach((entry) => {
        const card = document.createElement("div");
        card.className = "kit-card";

        const top = document.createElement("div");
        top.className = "kit-card-top";
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = entry.checked;
        cb.onchange = () => {
          if (entry.type === "gen") kitGenChecked[entry.key] = cb.checked;
          else kitExtraItems[entry.extraIdx].checked = cb.checked;
        };
        top.appendChild(cb);

        if (entry.type === "extra") {
          const rm = document.createElement("button");
          rm.className = "btn danger sm";
          rm.textContent = "✕";
          rm.onclick = () => {
            kitExtraItems.splice(entry.extraIdx, 1);
            renderKitGrid("kitInlineGrid");
            renderKitGrid("kitModalGrid");
          };
          top.appendChild(rm);
        }

        const thumb = document.createElement("div");
        thumb.className = "kit-thumb";
        if (entry.thumb_b64) {
          const img = document.createElement("img");
          img.src = "data:image/jpeg;base64," + entry.thumb_b64;
          thumb.appendChild(img);
        } else {
          thumb.textContent = entry.name.toLowerCase().endsWith(".pdf") ? "PDF" : "FILE";
        }

        const lbl = document.createElement("div");
        lbl.className = "kit-name";
        lbl.textContent = entry.name;

        card.append(top, thumb, lbl);
        grid.appendChild(card);
      });
    }

    async function addKitExtraFiles() {
      const files = await window.pywebview.api.pick_files(true, false, false);
      if (!files || files.length === 0) return;
      const res = await window.pywebview.api.inspect_kit_files(files);
      if (res.ok && res.items) {
        res.items.forEach((it) => {
          it.checked = true;
          kitExtraItems.push(it);
        });
        renderKitGrid("kitInlineGrid");
      }
    }

    function openKitPreviewModal() {
      const entries = collectAllKitEntries();
      if (entries.length === 0) {
        alert(t("kitEmpty"));
        return;
      }
      renderKitGrid("kitModalGrid");
      document.getElementById("kitPreviewModal").classList.remove("hidden");
    }

    function closeKitModal() {
      document.getElementById("kitPreviewModal").classList.add("hidden");
      renderKitGrid("kitInlineGrid");
    }

    async function confirmExportKitZip() {
      const selected = collectAllKitEntries().filter((e) => e.checked);
      if (selected.length === 0) {
        alert(t("kitEmpty"));
        return;
      }
      const payloadItems = selected.map((e) => (
        e.type === "gen" ? { name: e.name, b64: e.b64 } : { name: e.name, path: e.path }
      ));
      const res = await window.pywebview.api.export_documents_kit_zip({ items: payloadItems });
      if (res.ok) {
        closeKitModal();
        alert(`${t("savedMsg")} (${res.size_kb} KB): ${res.path}`);
      } else if (!res.cancelled) {
        alert(res.error);
      }
    }
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    api = Api()
    win = webview.create_window(
        title="GovDoc Studio Pro",
        html=HTML_UI,
        width=1240,
        height=850,
        min_size=(980, 660),
        js_api=api,
    )
    api.set_window(win)
    webview.start(debug=False)
