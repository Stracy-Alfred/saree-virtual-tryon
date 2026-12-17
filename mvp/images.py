"""Bounded image decoding and metadata-free re-encoding for the local MVP."""

import base64
import binascii
import io
import struct
import warnings
import zlib

from PIL import Image, ImageOps

MAX_UPLOAD_BYTES = 7_000_000
MAX_UPLOAD_ENCODED = 4 * ((MAX_UPLOAD_BYTES + 2) // 3)
MAX_RESULT_BYTES = 12_000_000
MAX_PIXELS = 12_000_000
MAX_EDGE = 4096
MIME_BY_FORMAT = {"PNG": "image/png", "JPEG": "image/jpeg"}
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PIXEL_CHUNKS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS"}
_ANIMATION_CHUNKS = {b"acTL", b"fcTL", b"fdAT"}
_MAX_PNG_CHUNKS = 4096


class ImageError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _decode_upload(value, label):
    if not isinstance(value, str) or not value:
        raise ImageError(f"Add a {label} JPG or PNG photo.")
    if len(value) > MAX_UPLOAD_ENCODED:
        raise ImageError(f"The {label} photo must be 7 MB or smaller.", 413)
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise ImageError(f"The {label} photo could not be read.") from None
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageError(f"The {label} photo must be 7 MB or smaller.", 413)
    return raw


def _screen_png(raw, label):
    """Remove ancillary metadata before handing PNG bytes to Pillow."""
    if not raw.startswith(_PNG_SIGNATURE):
        return raw
    bounded = bytearray(_PNG_SIGNATURE)
    view = memoryview(raw)
    offset = len(_PNG_SIGNATURE)
    for number in range(_MAX_PNG_CHUNKS):
        if offset + 12 > len(raw):
            break
        length, kind = struct.unpack_from(">I4s", raw, offset)
        end = offset + 12 + length
        if end > len(raw) or (number == 0 and (kind != b"IHDR" or length != 13)):
            break
        if kind in _ANIMATION_CHUNKS:
            raise ImageError(f"Use a single frame for the {label}.")
        checksum = struct.unpack_from(">I", raw, end - 4)[0]
        if zlib.crc32(view[offset + 4:end - 4]) != checksum:
            break
        if kind in _PIXEL_CHUNKS:
            bounded.extend(view[offset:end])
        elif (kind[0] & 0x20) == 0:  # Unknown critical chunk cannot safely be ignored.
            break
        if kind == b"IEND":
            if length == 0 and end == len(raw):
                return bytes(bounded)
            break
        offset = end
    raise ImageError(f"Use a valid single-frame PNG for the {label}.")


def _reencode(raw, *, label, max_bytes, expected_mime=None):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= max_bytes:
        raise ImageError(f"The {label} is empty or too large.", 413)
    raw = _screen_png(raw, label)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            warnings.simplefilter("ignore", UserWarning)
            with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as source:
                width, height = source.size
                if (not 0 < width <= MAX_EDGE or not 0 < height <= MAX_EDGE
                        or width * height > MAX_PIXELS):
                    raise ImageError(f"The {label} must fit within 4096 pixels per side and 12 megapixels.", 413)
                if getattr(source, "n_frames", 1) != 1:
                    raise ImageError(f"Use a single frame for the {label}.")
                fmt = source.format
                if expected_mime is not None and MIME_BY_FORMAT[fmt] != expected_mime:
                    raise ImageError(f"The {label} format could not be verified.")
                source.verify()
            with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as source:
                source.load()
                with ImageOps.exif_transpose(source) as oriented:
                    with Image.new("RGB", oriented.size, "white") as clean:
                        if "A" in oriented.getbands() or "transparency" in oriented.info:
                            with oriented.convert("RGBA") as rgba, rgba.getchannel("A") as alpha:
                                clean.paste(rgba, mask=alpha)
                        else:
                            with oriented.convert("RGB") as rgb:
                                clean.paste(rgb)
                        output_format = fmt if expected_mime is not None else "JPEG"
                        with io.BytesIO() as encoded:
                            if output_format == "JPEG":
                                clean.save(encoded, format="JPEG", quality=95, subsampling=0)
                            else:
                                clean.save(encoded, format="PNG")
                            if encoded.tell() > max_bytes:
                                raise ImageError(f"The {label} is too large after processing.", 413)
                            return encoded.getvalue(), MIME_BY_FORMAT[output_format]
    except ImageError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ImageError(f"The {label} exceeds the decoded size limit.", 413) from None
    except (OSError, ValueError, SyntaxError, TypeError, OverflowError, struct.error):
        raise ImageError(f"Use a valid JPG or PNG for the {label}.") from None


def normalize_upload(value, label):
    raw = _decode_upload(value, label)
    return _reencode(raw, label=f"{label} photo", max_bytes=MAX_UPLOAD_BYTES)[0]


def normalize_result(raw, mime):
    if mime not in MIME_BY_FORMAT.values():
        raise ImageError("The provider returned an unsupported image format.")
    return _reencode(raw, label="result image", max_bytes=MAX_RESULT_BYTES, expected_mime=mime)
