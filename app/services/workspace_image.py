"""Turn an untrusted research upload into a fresh, metadata-free image in memory."""
from io import BytesIO
from struct import error as StructError

from fastapi import HTTPException
from PIL import Image, JpegImagePlugin

MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 12_000_000

_FORMATS = {'image/png': 'PNG', 'image/jpeg': 'JPEG'}
_TEXT_REJECTION = 'Remove embedded text, comments or XMP before uploading.'
_TRANSPOSE = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


class _BoundedOutput(BytesIO):
    def __init__(self, limit: int):
        super().__init__()
        self.limit = limit

    def write(self, data: bytes) -> int:
        if len(data) > self.limit - self.tell():
            raise HTTPException(413, 'Sanitized image exceeds the workspace byte limit.')
        return super().write(data)


def _check_png_chunks(data: bytes) -> None:
    # Pillow verifies the preceding chunk CRCs but stops at the IEND type,
    # before verifying its length/CRC. Bytes after the real IEND are never used.
    if data[8:16] != b'\x00\x00\x00\rIHDR':
        raise ValueError('Missing PNG header')
    pos = 8
    while pos + 12 <= len(data):
        kind = data[pos + 4:pos + 8]
        if kind == b'IHDR' and pos != 8:
            raise ValueError('Ambiguous PNG dimensions')
        if kind in (b'iTXt', b'tEXt', b'zTXt'):
            raise HTTPException(422, _TEXT_REJECTION)
        if kind == b'IEND':
            if data[pos:pos + 12] == b'\x00\x00\x00\x00IEND\xaeB`\x82':
                return
            break
        pos += 12 + int.from_bytes(data[pos:pos + 4], 'big')
    raise ValueError('Incomplete PNG')


def _encode(pixels: Image.Image, fmt: str, max_bytes: int, **options) -> bytes:
    with _BoundedOutput(max_bytes) as out:
        pixels.save(out, format=fmt, **options)
        return out.getvalue()


def _clean_palette(pixels: Image.Image, alpha: bytes | int | None) -> bytes | int | None:
    # Unused palette/alpha slots may contain arbitrary bytes, not actual colors
    # in the raster. Keep the used indices and samples without expanding to RGBA.
    counts = pixels.histogram()
    palette = bytearray(pixels.getpalette())
    for i in range(len(palette) // 3):
        if not counts[i]:
            palette[3*i:3*i+3] = b'\x00\x00\x00'
    pixels.putpalette(palette)
    if isinstance(alpha, bytes):
        return bytes(a if counts[i] else 255 for i, a in enumerate(alpha[:256]))
    return alpha if alpha is not None and counts[alpha] else None


def _png16(data: bytes, size: tuple[int, int], orientation: int, max_bytes: int) -> bytes:
    # Pillow decodes multichannel 16-bit PNGs to 8-bit. OpenCV's unchanged mode
    # keeps the native samples (and alpha) and does not auto-apply orientation.
    import cv2
    import numpy as np

    try:
        pixels = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
        if pixels is None or pixels.dtype != np.uint16 or pixels.shape[:2] != size[::-1]:
            raise ValueError('Invalid 16-bit PNG')
        if orientation in (5, 6, 7, 8):
            pixels = pixels.swapaxes(0, 1)
        if orientation in (3, 4, 7, 8):
            pixels = pixels[::-1]
        if orientation in (2, 3, 6, 7):
            pixels = pixels[:, ::-1]
        ok, encoded = cv2.imencode('.png', pixels, [cv2.IMWRITE_PNG_COMPRESSION, 6])
        if not ok:
            raise ValueError('Could not encode 16-bit PNG')
    except cv2.error:
        raise ValueError('Invalid 16-bit PNG') from None
    if encoded.nbytes > max_bytes:
        raise HTTPException(413, 'Sanitized image exceeds the workspace byte limit.')
    return encoded.tobytes()


def sanitize_image(data: bytes, content_type: str, *, max_pixels: int = MAX_PIXELS,
                   max_bytes: int = MAX_BYTES) -> bytes:
    """Return oriented pixels encoded in the declared format, or raise 413/415/422.

    No original container, EXIF, ICC profile, comments, thumbnail or file trailer
    is passed through. This is not a detector for identifiers burned into pixels.
    """
    fmt = _FORMATS.get(content_type)
    if not fmt:
        raise HTTPException(415, 'Use a single PNG or JPEG, not DICOM.')
    if len(data) > max_bytes:
        raise HTTPException(413, 'Image exceeds the workspace byte limit.')
    try:
        with Image.open(BytesIO(data)) as image:
            if image.format != fmt or getattr(image, 'n_frames', 1) != 1:
                raise HTTPException(415, 'Image must match the declared single-frame PNG or JPEG format.')
            if image.width * image.height > max_pixels:
                raise HTTPException(413, 'Image exceeds the workspace pixel limit.')
            if fmt == 'PNG':
                _check_png_chunks(data)
            image.verify()  # including PNG chunk checksums; reopen afterwards for a full decode

        with Image.open(BytesIO(data)) as image:
            image.load()  # also discovers PNG text/eXIf chunks *after* the pixel data
            if any(k in image.info for k in ('xmp', 'comment', 'XML:com.adobe.xmp')):
                raise HTTPException(422, _TEXT_REJECTION)
            orientation = image.getexif().get(274, 1)
            if not isinstance(orientation, int):
                orientation = 1
            options = {}
            if fmt == 'PNG':
                depth, color = data[24:26]  # IHDR bit depth and color type
                if depth == 16 and color != 0:
                    size = image.size
                    image.close()  # the secondary native-depth decode does not need this 8-bit raster
                    return _png16(data, size, orientation, max_bytes)
                # tRNS is pixel transparency, not identifying metadata. Pillow
                # unpacks low-bit grayscale into display samples on read.
                alpha = image.info.get('transparency')
                if alpha is not None:
                    if color == 0 and depth == 1:
                        alpha = int(bool(alpha))
                    elif color == 0 and depth in (2, 4):
                        alpha *= 255 // ((1 << depth) - 1)
                    options['transparency'] = alpha
            else:
                # A fresh encode, rather than editing JPEG headers, also discards
                # unknown payloads and scan/file trailers. Minimize generation loss.
                options.update(quality=100, subsampling=0)

            method = _TRANSPOSE.get(orientation)
            with (image.transpose(method) if method is not None else image.copy()) as pixels:
                pixels.info.clear()  # do not let an encoder implicitly inherit e.g. ICC/EXIF
                if pixels.mode == 'P':
                    options['transparency'] = _clean_palette(pixels, options.get('transparency'))
                try:
                    return _encode(pixels, fmt, max_bytes, **options)
                except HTTPException:
                    if fmt != 'JPEG':
                        raise
                    # A high-fidelity 4:4:4 encode can exceed the limit even for a
                    # small upload. Retry once with its original codec settings,
                    # still from clean pixels and still enforcing the output cap.
                    return _encode(pixels, fmt, max_bytes, qtables=image.quantization,
                                   subsampling=JpegImagePlugin.get_sampling(image))
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(413, 'Image dimensions are too large.') from None
    except (OSError, ValueError, SyntaxError, TypeError, IndexError, OverflowError, StructError):
        raise HTTPException(422, 'This file could not be decoded as an image.') from None
