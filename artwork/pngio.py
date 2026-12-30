#!/usr/bin/env python3
"""Reads the PNGs this repository ships, with nothing but the standard library.

Split out of check-assets.py because the boot splash is now measured twice: once as a file
on disk, and once as pixels on a panel in a booted guest. A measurement that cannot read
the master it is comparing against cannot check anything, and the CI container and the
test host have python3 and no imaging library - which is the same reason the decoder is
here rather than a call into ImageMagick.

Only what the artwork actually is gets decoded: 8-bit, non-interlaced, one of grey, grey +
alpha, palette, RGB or RGBA. Anything else returns None rather than guessing.
"""

import struct
import zlib


def png_size(path):
    """(width, height) from the IHDR, or None if this is not a PNG."""
    with open(path, "rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if header[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", header[16:24])


def png_pixels(path):
    """[(r, g, b, a), ...] for an 8-bit non-interlaced RGBA/RGB/grey PNG.

    stdlib only, on purpose: the CI container has librsvg, ImageMagick and python3, and
    no imaging library a check can be written against. Sizes alone were not enough - the
    mark that shipped invisible through the whole of 1.4 was the right size, in the right
    file, referenced by the right name, and black.
    """
    import zlib

    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, chunks, palette, interlace, depth, colour = 8, b"", None, 8, None, None
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour, compression, filtering, interlace = \
                struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"IDAT":
            chunks += body
        elif kind == b"IEND":
            break
        pos += 12 + length
    if depth != 8 or interlace != 0 or colour not in (0, 2, 3, 4, 6):
        return None
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    raw = zlib.decompress(chunks)
    stride = width * channels
    previous = bytearray(stride)
    out = []
    at = 0
    for _ in range(height):
        kind = raw[at]
        at += 1
        line = bytearray(raw[at:at + stride])
        at += stride
        for index in range(stride):
            left = line[index - channels] if index >= channels else 0
            up = previous[index]
            upper_left = previous[index - channels] if index >= channels else 0
            if kind == 1:
                line[index] = (line[index] + left) & 0xFF
            elif kind == 2:
                line[index] = (line[index] + up) & 0xFF
            elif kind == 3:
                line[index] = (line[index] + ((left + up) >> 1)) & 0xFF
            elif kind == 4:
                p_ = left + up - upper_left
                pa, pb, pc = abs(p_ - left), abs(p_ - up), abs(p_ - upper_left)
                predictor = left if (pa <= pb and pa <= pc) else (up if pb <= pc else upper_left)
                line[index] = (line[index] + predictor) & 0xFF
        previous = line
        for index in range(0, stride, channels):
            if colour == 6:
                out.append(tuple(line[index:index + 4]))
            elif colour == 2:
                out.append((line[index], line[index + 1], line[index + 2], 255))
            elif colour == 0:
                out.append((line[index],) * 3 + (255,))
            elif colour == 4:
                out.append((line[index],) * 3 + (line[index + 1],))
            else:
                pick = palette[line[index] * 3:line[index] * 3 + 3]
                out.append((pick[0], pick[1], pick[2], 255))
    return out


