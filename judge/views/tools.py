import io
import math
import os
import re
import secrets
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import ensure_csrf_cookie

import fitz
from PIL import Image

TOOLS_TEMP_DIR = getattr(settings, "TOOLS_TEMP_DIR", "/media/tools_temp")
PDF_CACHE_PREFIX = "tool_pdf:"
PDF_EXPIRY_SECONDS = 1800  # 30 minutes


def cleanup_expired_temp_files():
    """Remove files in TOOLS_TEMP_DIR older than 30 minutes."""
    try:
        if not os.path.exists(TOOLS_TEMP_DIR):
            return
        now = time.time()
        for fname in os.listdir(TOOLS_TEMP_DIR):
            fpath = os.path.join(TOOLS_TEMP_DIR, fname)
            if os.path.isfile(fpath):
                if now - os.path.getmtime(fpath) > PDF_EXPIRY_SECONDS:
                    try:
                        os.remove(fpath)
                    except OSError:
                        pass
    except Exception:
        pass


def format_size(bytes_val):
    if not bytes_val:
        return "0 B"
    val = float(bytes_val)
    for unit in ["B", "KB", "MB", "GB"]:
        if val < 1024:
            return f"{val:.1f} {unit}"
        val /= 1024
    return f"{val:.1f} TB"



@ensure_csrf_cookie
def tools_hub_view(request):
    """Tools Hub Dashboard hosting PDF Watermark & Graph Sketcher tools."""
    return render(
        request,
        "tools/hub.html",
        {
            "title": _("Tools Hub"),
            "active_tab": request.GET.get("tab", "pdf"),
        },
    )



def watermark_pdf_view(request):
    """
    Process an uploaded PDF and stamp ADTWALF watermark logo + website footer.
    Stores result for 30 minutes.
    """
    if request.method != "POST":
        return JsonResponse({"error": _("Phương thức không hợp lệ.")}, status=405)

    pdf_file = request.FILES.get("pdf_file")
    if not pdf_file:
        return JsonResponse({"error": _("Vui lòng tải lên một file PDF.")}, status=400)

    if not pdf_file.name.lower().endswith(".pdf"):
        return JsonResponse({"error": _("Chỉ chấp nhận định dạng file .pdf.")}, status=400)

    # Limit to 35 MB
    if pdf_file.size > 35 * 1024 * 1024:
        return JsonResponse({"error": _("Dung lượng file tối đa là 35MB.")}, status=400)

    # Run cleanup of expired temp files
    cleanup_expired_temp_files()

    try:
        # Opacity param
        try:
            opacity = float(request.POST.get("opacity", 0.22))
            opacity = max(0.05, min(0.85, opacity))
        except (ValueError, TypeError):
            opacity = 0.22

        # Rotation param: 0 (horizontal) or 30 (diagonal)
        try:
            rotation = int(request.POST.get("rotation", 30))
        except (ValueError, TypeError):
            rotation = 30

        # Text color param: 'black' (default) or 'white'
        text_color = request.POST.get("text_color", "black").strip().lower()
        if text_color != "white":
            text_color = "black"

        # Footer URL & Text
        footer_url = "https://oj.adtwalf.io.vn"
        footer_text = "ADTWALF Online Judge  •  https://oj.adtwalf.io.vn"
        footer_text_color = (0.0, 0.0, 0.0) if text_color == "black" else (0.9, 0.9, 0.9)

        # Locate logo file: prefer official ADTWALF logo
        if text_color == "black":
            candidates = [
                "/site/resources/icons/adtwalf_logo_black.png",
                os.path.join(settings.BASE_DIR, "resources/icons/adtwalf_logo_black.png"),
                "/site/resources/icons/logo_watermark_black.png",
                os.path.join(settings.BASE_DIR, "resources/icons/logo_watermark_black.png"),
            ]
        else:
            candidates = [
                "/site/resources/icons/adtwalf_logo_white.png",
                os.path.join(settings.BASE_DIR, "resources/icons/adtwalf_logo_white.png"),
                "/site/resources/icons/logo@2x.png",
                os.path.join(settings.BASE_DIR, "resources/icons/logo@2x.png"),
            ]

        logo_path = None
        for cand in candidates:
            if os.path.exists(cand):
                logo_path = cand
                break
        if not logo_path:
            logo_path = "/site/resources/icons/adtwalf_logo_black.png"

        # Prepare watermark image with Pillow
        base_logo = Image.open(logo_path).convert("RGBA")

        # Guarantee black text if text_color is black
        if text_color == "black":
            try:
                import numpy as np
                arr = np.array(base_logo)
                r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
                diff_rg = np.abs(r.astype(int) - g.astype(int))
                diff_gb = np.abs(g.astype(int) - b.astype(int))
                # Neutral pixels in text region (not colored brand icons)
                is_neutral = (diff_rg < 35) & (diff_gb < 35)
                text_mask = is_neutral & (a > 0)
                arr[text_mask, 0] = 0
                arr[text_mask, 1] = 0
                arr[text_mask, 2] = 0
                base_logo = Image.fromarray(arr)
            except Exception:
                pass

        r, g, b, a = base_logo.split()
        a = a.point(lambda p: int(p * opacity))
        base_logo.putalpha(a)

        if rotation != 0:
            base_logo = base_logo.rotate(rotation, expand=True, resample=Image.BICUBIC)

        logo_buf = io.BytesIO()
        base_logo.save(logo_buf, format="PNG")
        logo_bytes = logo_buf.getvalue()

        # Open and watermark PDF with PyMuPDF
        doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
        page_count = len(doc)
        if page_count == 0:
            return JsonResponse({"error": _("File PDF không có trang nào.")}, status=400)

        for page in doc:
            rect = page.rect
            pw, ph = rect.width, rect.height

            # Watermark sizing: ~68% width of page
            wm_w = min(pw * 0.70, 480)
            aspect = base_logo.height / base_logo.width
            wm_h = wm_w * aspect

            wm_x = (pw - wm_w) / 2
            wm_y = (ph - wm_h) / 2
            wm_rect = fitz.Rect(wm_x, wm_y, wm_x + wm_w, wm_y + wm_h)

            # Insert logo overlay
            page.insert_image(wm_rect, stream=logo_bytes, keep_proportion=True, overlay=True)

            # Insert bottom footer link
            font_size = 8.5
            text_w = fitz.get_text_length(footer_text, fontname="helv", fontsize=font_size)
            text_x = max(20, (pw - text_w) / 2)
            footer_y = ph - 16

            page.insert_text(
                (text_x, footer_y),
                footer_text,
                fontname="helv",
                fontsize=font_size,
                color=footer_text_color,
            )
            link_rect = fitz.Rect(text_x, footer_y - 10, text_x + text_w, footer_y + 4)
            page.insert_link({"kind": fitz.LINK_URI, "from": link_rect, "uri": footer_url})

        # Save to temp directory
        os.makedirs(TOOLS_TEMP_DIR, exist_ok=True)
        token = secrets.token_urlsafe(16)
        out_filename = f"wm_{token}.pdf"
        out_path = os.path.join(TOOLS_TEMP_DIR, out_filename)

        doc.save(out_path, deflate=True, garbage=3)

        # Generate a small thumbnail of page 1 for immediate preview
        thumb_base64 = ""
        try:
            pix = doc[0].get_pixmap(dpi=120)
            import base64
            thumb_base64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
        except Exception:
            pass

        doc.close()

        # Cache metadata with 30-min expiration (1800s)
        cache_data = {
            "path": out_path,
            "orig_name": pdf_file.name,
            "created_at": time.time(),
            "expires_at": time.time() + PDF_EXPIRY_SECONDS,
            "size": os.path.getsize(out_path),
            "pages": page_count,
        }
        cache.set(f"{PDF_CACHE_PREFIX}{token}", cache_data, timeout=PDF_EXPIRY_SECONDS)

        # Sanitize original name for download
        clean_name = re.sub(r"[^\w.-]", "_", pdf_file.name)
        if not clean_name.lower().endswith(".pdf"):
            clean_name += ".pdf"
        dl_filename = f"ADTWALF_{clean_name}"

        return JsonResponse({
            "success": True,
            "token": token,
            "filename": dl_filename,
            "pages": page_count,
            "size_str": format_size(cache_data["size"]),
            "preview_url": f"/tools/pdf/preview/{token}/",
            "download_url": f"/tools/pdf/download/{token}/",
            "thumbnail": thumb_base64,
            "expires_in": PDF_EXPIRY_SECONDS,
        })

    except Exception as e:
        return JsonResponse({"error": f"Lỗi xử lý PDF: {str(e)}"}, status=500)


def watermark_pdf_download_view(request, token):
    """Download watermarked PDF by token if within 30 minutes."""
    data = cache.get(f"{PDF_CACHE_PREFIX}{token}")
    file_path = os.path.join(TOOLS_TEMP_DIR, f"wm_{token}.pdf")

    if not data or not os.path.exists(file_path):
        raise Http404(_("File đã hết hạn lưu trữ (tối đa 30 phút) hoặc không tồn tại."))

    orig_name = data.get("orig_name", "document.pdf")
    clean_name = re.sub(r"[^\w.-]", "_", orig_name)
    dl_name = f"ADTWALF_{clean_name}"

    response = FileResponse(open(file_path, "rb"), as_attachment=True, filename=dl_name)
    return response


def watermark_pdf_preview_view(request, token):
    """Inline browser preview of watermarked PDF by token."""
    data = cache.get(f"{PDF_CACHE_PREFIX}{token}")
    file_path = os.path.join(TOOLS_TEMP_DIR, f"wm_{token}.pdf")

    if not data or not os.path.exists(file_path):
        raise Http404(_("File đã hết hạn lưu trữ (tối đa 30 phút) hoặc không tồn tại."))

    return FileResponse(open(file_path, "rb"), content_type="application/pdf")
