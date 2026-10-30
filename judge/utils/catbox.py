"""
Catbox.moe image hosting integration.

All images uploaded through the web UI (pagedown editor images, profile
avatars/backgrounds, organization/course images) are stored on catbox.moe
instead of local storage. Existing images are migrated by a one-off script
that rewrites `/media/...` references to catbox URLs.
"""

import logging
import mimetypes
import os

import requests
from django.conf import settings

logger = logging.getLogger("judge.catbox")

CATBOX_API_URL = "https://catbox.moe/user/api.php"
DEFAULT_CATBOX_USERHASH = "18cd2e188a6ef7216aa47bccb"
CATBOX_TIMEOUT = 90
CATBOX_ATTEMPTS = 2

EXTERNAL_URL_PREFIXES = ("http://", "https://")

IMAGE_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".jfif", ".pjpeg", ".pjpg",
    ".bmp", ".avif", ".svg", ".ico", ".tiff", ".heic", ".heif",
)


class CatboxError(Exception):
    """Raised when an upload to catbox.moe fails."""


def get_catbox_userhash():
    return getattr(settings, "CATBOX_USERHASH", DEFAULT_CATBOX_USERHASH)


def is_external_url(value):
    """True if the stored value already points to an external host."""
    if not value:
        return False
    value = str(value).strip()
    return value.startswith(EXTERNAL_URL_PREFIXES)


def is_image_name(name):
    """True if a filename looks like an image by extension."""
    if not name:
        return False
    return os.path.splitext(str(name).lower())[1] in IMAGE_EXTENSIONS


def file_public_url(field_file):
    """
    Public URL for a FileField/ImageField value that may be either:
      - a full external URL (e.g. https://files.catbox.moe/x.jpg) — passed through
      - a local storage name — resolved through storage.url()
      - empty — returns None
    """
    if not field_file:
        return None
    name = getattr(field_file, "name", "") or ""
    if is_external_url(name):
        return name
    try:
        return field_file.url
    except Exception:
        return name


def upload_to_catbox(file_obj, filename=None, timeout=CATBOX_TIMEOUT):
    """
    Upload a file to catbox.moe and return the public URL.

    Args:
        file_obj: file-like object, bytes, or a filesystem path.
        filename: name used for the upload (extension decides the served type).

    Returns:
        str: URL like https://files.catbox.moe/abc123.jpg

    Raises:
        CatboxError: on network failure or invalid catbox response.
    """
    userhash = get_catbox_userhash()
    if not userhash:
        raise CatboxError("Catbox userhash is not configured")

    if isinstance(file_obj, (bytes, bytearray)):
        payload = bytes(file_obj)
    elif isinstance(file_obj, str):
        with open(file_obj, "rb") as fh:
            payload = fh.read()
    else:
        payload = file_obj.read()

    if not payload:
        raise CatboxError("Empty file")

    if not filename:
        filename = "upload.bin"

    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    data = {"reqtype": "fileupload", "userhash": userhash}
    files = {"fileToUpload": (os.path.basename(filename), payload, content_type)}

    last_error = None
    for attempt in range(CATBOX_ATTEMPTS):
        try:
            response = requests.post(
                CATBOX_API_URL, data=data, files=files, timeout=timeout,
                headers={"User-Agent": "ADTWALF-OJ/1.0"},
            )
            body = (response.text or "").strip()
            # Catbox occasionally returns HTTP 500 while still providing the
            # successful URL in the body (e.g. when deduplicating identical
            # content). Trust the body when it is a valid catbox URL.
            if _is_catbox_url(body):
                return body
            last_error = CatboxError(
                "Catbox upload failed (HTTP %s): %s"
                % (response.status_code, body[:200])
            )
        except requests.RequestException as e:
            last_error = CatboxError("Catbox upload network error: %s" % e)
        logger.warning("Catbox upload attempt %d failed: %s", attempt + 1, last_error)

    raise last_error or CatboxError("Catbox upload failed")


def _is_catbox_url(text):
    return text.startswith("https://files.catbox.moe/") and len(text) < 200 and " " not in text
