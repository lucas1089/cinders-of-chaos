"""Pure-stdlib RGBA PNG codec, image blitting, and .obd v2 object serializer.

Zero required third-party dependencies so CI checks pass without Pillow/numpy.
Handles 8-bit PNG (gray, gray+alpha, RGB, RGBA, indexed/PLTE, filters 0-4) and
LZMA-compressed .obd v2 object bundles (client version 1098).
"""
from __future__ import annotations

import lzma
import struct
import zlib
from typing import Any, Dict, List, Tuple

PNG_SIG = b"\x89PNG\r\n\x1a\n"
OBD_V2_VERSION = 200
OBD_DEFAULT_CLIENT = 1098
VALID_OBD_CATEGORIES = ("outfit", "item", "effect", "missile")


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_rgba(data: bytes) -> Tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced PNG into (width, height, rgba_bytes)."""
    if not data.startswith(PNG_SIG):
        raise ValueError("Invalid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    palette: List[Tuple[int, int, int]] = []
    trns: bytes = b""
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk) - 2, 3)]
        elif ctype == b"tRNS":
            trns = bytes(chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if width <= 0 or height <= 0:
        raise ValueError("Invalid PNG dimensions")
    if interlace != 0:
        raise ValueError("Interlaced PNG not supported in stdlib decoder")
    if bit_depth != 8:
        raise ValueError(f"Unsupported PNG bit depth: {bit_depth}")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in channels:
        raise ValueError(f"Unsupported PNG color type: {color_type}")
    bpp = channels[color_type]
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) < (stride + 1) * height:
        raise ValueError("Truncated PNG scanline stream")

    prev = bytearray(stride)
    out = bytearray(width * height * 4)
    rpos = 0
    opos = 0
    for _y in range(height):
        ftype = raw[rpos]
        rpos += 1
        row = bytearray(raw[rpos : rpos + stride])
        rpos += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Invalid PNG filter: {ftype}")
        prev = row

        if color_type == 6:  # RGBA
            out[opos : opos + width * 4] = row
            opos += width * 4
        elif color_type == 2:  # RGB
            for i in range(0, stride, 3):
                out[opos] = row[i]
                out[opos + 1] = row[i + 1]
                out[opos + 2] = row[i + 2]
                out[opos + 3] = 255
                opos += 4
        elif color_type == 0:  # Gray
            for i in range(stride):
                g = row[i]
                out[opos] = g
                out[opos + 1] = g
                out[opos + 2] = g
                out[opos + 3] = 255
                opos += 4
        elif color_type == 4:  # Gray+Alpha
            for i in range(0, stride, 2):
                g = row[i]
                out[opos] = g
                out[opos + 1] = g
                out[opos + 2] = g
                out[opos + 3] = row[i + 1]
                opos += 4
        elif color_type == 3:  # Indexed
            for i in range(stride):
                idx = row[i]
                r, g, b = palette[idx] if idx < len(palette) else (0, 0, 0)
                a = trns[idx] if idx < len(trns) else 255
                out[opos] = r
                out[opos + 1] = g
                out[opos + 2] = b
                out[opos + 3] = a
                opos += 4
    return width, height, bytes(out)


def encode_png_rgba(width: int, height: int, rgba: bytes) -> bytes:
    """Encode raw RGBA bytes into a PNG byte buffer."""
    if width <= 0 or height <= 0:
        raise ValueError("Invalid dimensions")
    expected = width * height * 4
    if len(rgba) != expected:
        raise ValueError(f"Expected {expected} RGBA bytes, got {len(rgba)}")

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    stride = width * 4
    scanlines = bytearray((stride + 1) * height)
    for y in range(height):
        dst_off = y * (stride + 1)
        src_off = y * stride
        scanlines[dst_off] = 0
        scanlines[dst_off + 1 : dst_off + 1 + stride] = rgba[src_off : src_off + stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(scanlines), 6)) + _chunk(b"IEND", b"")


def crop_rgba(src_w: int, src_h: int, rgba: bytes, x0: int, y0: int, cw: int, ch: int) -> bytes:
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        sy = y0 + y
        if sy < 0 or sy >= src_h:
            continue
        for x in range(cw):
            sx = x0 + x
            if sx < 0 or sx >= src_w:
                continue
            si = (sy * src_w + sx) * 4
            di = (y * cw + x) * 4
            out[di : di + 4] = rgba[si : si + 4]
    return bytes(out)


def blit_rgba(
    dst_w: int,
    dst_h: int,
    dst: bytearray,
    src_w: int,
    src_h: int,
    src: bytes,
    ox: int,
    oy: int,
) -> None:
    """Copy RGBA image onto destination buffer using simple alpha-over compositing."""
    for y in range(src_h):
        dy = oy + y
        if dy < 0 or dy >= dst_h:
            continue
        for x in range(src_w):
            dx = ox + x
            if dx < 0 or dx >= dst_w:
                continue
            si = (y * src_w + x) * 4
            sa = src[si + 3]
            if sa == 0:
                continue
            di = (dy * dst_w + dx) * 4
            if sa == 255 or dst[di + 3] == 0:
                dst[di : di + 4] = src[si : si + 4]
            else:
                inv = 255 - sa
                dst[di] = (src[si] * sa + dst[di] * inv) // 255
                dst[di + 1] = (src[si + 1] * sa + dst[di + 1] * inv) // 255
                dst[di + 2] = (src[si + 2] * sa + dst[di + 2] * inv) // 255
                dst[di + 3] = min(255, sa + (dst[di + 3] * inv) // 255)


def resize_nearest_rgba(src_w: int, src_h: int, src: bytes, dst_w: int, dst_h: int) -> bytes:
    if src_w == dst_w and src_h == dst_h:
        return src
    out = bytearray(dst_w * dst_h * 4)
    for y in range(dst_h):
        sy = min(src_h - 1, (y * src_h) // max(1, dst_h))
        for x in range(dst_w):
            sx = min(src_w - 1, (x * src_w) // max(1, dst_w))
            si = (sy * src_w + sx) * 4
            di = (y * dst_w + x) * 4
            out[di : di + 4] = src[si : si + 4]
    return bytes(out)


def _write_str(buf: bytearray, text: str) -> None:
    enc = text.encode("utf-8")
    buf.extend(struct.pack("<H", len(enc)))
    buf.extend(enc)


def _rgba_to_bgra_32(tile_rgba: bytes) -> bytes:
    """Convert 32x32 RGBA bytes to ARGB/BGRA 32-bit pixel order used by .obd v2."""
    if len(tile_rgba) != 32 * 32 * 4:
        raise ValueError("Sprite tile must be 32x32 RGBA (4096 bytes)")
    out = bytearray(4096)
    for i in range(0, 4096, 4):
        out[i] = tile_rgba[i + 2]      # B
        out[i + 1] = tile_rgba[i + 1]  # G
        out[i + 2] = tile_rgba[i]      # R
        out[i + 3] = tile_rgba[i + 3]  # A
    return bytes(out)


def slice_frame_to_32_tiles(frame_w: int, frame_h: int, rgba: bytes) -> Tuple[int, int, List[bytes]]:
    """Slice an RGBA frame into bottom-right-aligned 32x32 tiles."""
    wt = max(1, (frame_w + 31) // 32)
    ht = max(1, (frame_h + 31) // 32)
    pad_w = wt * 32
    pad_h = ht * 32
    canvas = bytearray(pad_w * pad_h * 4)
    blit_rgba(pad_w, pad_h, canvas, frame_w, frame_h, rgba, pad_w - frame_w, pad_h - frame_h)
    tiles: List[bytes] = []
    # Reverse tile order matches engine draw order (bottom-right first).
    for cy in range(ht - 1, -1, -1):
        for cx in range(wt - 1, -1, -1):
            tiles.append(crop_rgba(pad_w, pad_h, bytes(canvas), cx * 32, cy * 32, 32, 32))
    return wt, ht, tiles


def build_obd_v2(
    width_tiles: int,
    height_tiles: int,
    layers: int,
    pattern_x: int,
    pattern_y: int,
    pattern_z: int,
    frames_rgba: List[Tuple[int, int, bytes]],
    category: str = "outfit",
    client_version: int = OBD_DEFAULT_CLIENT,
    frame_duration_ms: int = 150,
) -> bytes:
    """Serialize RGBA frames into an LZMA-compressed .obd v2 object bundle."""
    cat = category if category in VALID_OBD_CATEGORIES else "outfit"
    wt = max(1, int(width_tiles))
    ht = max(1, int(height_tiles))
    lay = max(1, int(layers))
    px = max(1, int(pattern_x))
    py = max(1, int(pattern_y))
    pz = max(1, int(pattern_z))
    n_frames = max(1, len(frames_rgba) // max(1, wt * ht * lay * px * py * pz) if frames_rgba else 1)
    if not frames_rgba:
        frames_rgba = [(wt * 32, ht * 32, bytes(wt * 32 * ht * 32 * 4))]
        n_frames = 1

    # Gather 32x32 tiles for every provided frame.
    sprite_tiles: List[bytes] = []
    for fw, fh, frgba in frames_rgba:
        if fw == 32 and fh == 32:
            sprite_tiles.append(frgba)
        else:
            _tw, _th, sub = slice_frame_to_32_tiles(fw, fh, frgba)
            sprite_tiles.extend(sub)

    payload = bytearray()
    payload.extend(struct.pack("<H", OBD_V2_VERSION))
    payload.extend(struct.pack("<H", int(client_version)))
    _write_str(payload, cat)
    # Minimal attribute terminator (no extra engine flags set).
    payload.append(0xFF)
    # Geometry block
    payload.append(wt & 0xFF)
    payload.append(ht & 0xFF)
    exact_size = max(wt, ht) * 32
    payload.append(min(255, exact_size) & 0xFF)
    payload.append(lay & 0xFF)
    payload.append(px & 0xFF)
    payload.append(py & 0xFF)
    payload.append(pz & 0xFF)
    payload.append(min(255, n_frames) & 0xFF)
    # Frame group durations (single group metadata for animated bundles).
    if n_frames > 1:
        payload.extend(struct.pack("<BI", 0, max(10, int(frame_duration_ms))))
    # Sprite list
    payload.extend(struct.pack("<I", len(sprite_tiles)))
    for idx, tile in enumerate(sprite_tiles, 1):
        bgra = _rgba_to_bgra_32(tile)
        payload.extend(struct.pack("<II", idx, len(bgra)))
        payload.extend(bgra)
    return lzma.compress(bytes(payload), format=lzma.FORMAT_ALONE)


def verify_obd_v2(blob: bytes) -> Dict[str, Any]:
    """Decompress and validate an .obd v2 binary bundle."""
    raw = lzma.decompress(blob, format=lzma.FORMAT_ALONE)
    p = 0
    obd_ver, client_ver = struct.unpack_from("<HH", raw, p)
    p += 4
    cat_len = struct.unpack_from("<H", raw, p)[0]
    p += 2
    cat = raw[p : p + cat_len].decode("utf-8")
    p += cat_len
    if raw[p] != 0xFF:
        raise ValueError("Missing flag terminator 0xFF in .obd v2")
    p += 1
    wt, ht, exact, lay, px, py, pz, n_frames = struct.unpack_from("<BBBBBBBB", raw, p)
    p += 8
    if n_frames > 1:
        p += 5
    sprite_count = struct.unpack_from("<I", raw, p)[0]
    p += 4
    for _ in range(sprite_count):
        _sid, plen = struct.unpack_from("<II", raw, p)
        p += 8 + plen
    if p != len(raw):
        raise ValueError(f"Trailing bytes in .obd v2 ({len(raw) - p})")
    return {
        "obd_version": obd_ver,
        "client_version": client_ver,
        "category": cat,
        "width_tiles": wt,
        "height_tiles": ht,
        "exact_size": exact,
        "layers": lay,
        "pattern_x": px,
        "pattern_y": py,
        "pattern_z": pz,
        "frames": n_frames,
        "sprite_count": sprite_count,
    }
