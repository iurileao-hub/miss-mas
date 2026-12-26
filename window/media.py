"""Uploads are checked by what they contain, never by the name or type the sender gives."""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from shared.contracts import MAX_PHOTO, MAX_VOICE

LONGEST_SIDE = 1600
MAX_PIXELS = 50_000_000


class BadUpload(ValueError):
    """`code` is a word the interface knows how to explain."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def clean_photo(data: bytes) -> bytes:
    """A new JPEG with the same picture and nothing else: no location, no thumbnail, no comments."""
    if len(data) > MAX_PHOTO:
        raise BadUpload("photo_too_big")
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as original:
            if original.width * original.height > MAX_PIXELS:
                raise BadUpload("photo_too_big")
            picture = ImageOps.exif_transpose(original).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise BadUpload("photo_unreadable") from error
    picture.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    out = io.BytesIO()
    fresh = Image.new("RGB", picture.size)
    fresh.paste(picture)
    fresh.save(out, "JPEG", quality=88)
    return out.getvalue()


def voice_type(data: bytes) -> str:
    """The media type of a recording, read from its first bytes."""
    if len(data) > MAX_VOICE:
        raise BadUpload("voice_too_long")
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm"
    if data[4:8] == b"ftyp":
        return "audio/mp4"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[:3] == b"ID3" or (len(data) > 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "audio/mpeg"
    raise BadUpload("voice_unreadable")
