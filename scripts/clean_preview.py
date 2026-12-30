"""Copy an ordinary sRGB Blender PNG without private ancillary chunks.

This is for known, reviewed RGB/RGBA still renders. It does not inspect what is
visible in the pixels. Source images are never overwritten. No external packages.
"""
import argparse
import struct
from pathlib import Path
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
KEEP = {b"IHDR", b"sRGB", b"gAMA", b"cHRM", b"IDAT", b"IEND"}


def copy_chunks(source):
    if not source.startswith(SIGNATURE):
        raise ValueError("Expected a PNG image.")
    out = bytearray(SIGNATURE)
    pos = len(SIGNATURE)
    seen = set()
    while pos + 12 <= len(source):
        size, kind = struct.unpack_from(">I4s", source, pos)
        end = pos + 12 + size
        if end > len(source):
            raise ValueError("Truncated PNG chunk.")
        data = source[pos+8:end-4]
        if zlib.crc32(kind + data) != struct.unpack_from(">I", source, end-4)[0]:
            raise ValueError("Bad PNG CRC.")
        if not seen and kind != b"IHDR":
            raise ValueError("Missing IHDR.")
        if kind in (b"acTL", b"fcTL", b"fdAT", b"tRNS"):
            raise ValueError("Only ordinary RGB and RGBA stills are supported.")
        if kind == b"IHDR":
            if kind in seen or size != 13 or data[8] != 8 or data[9] not in (2,6):
                raise ValueError("Expected 8-bit RGB or RGBA.")
        if kind == b"IEND" and size:
            raise ValueError("Unexpected IEND data.")
        if kind in (b"sRGB", b"gAMA", b"cHRM"):
            if size != {b"sRGB":1, b"gAMA":4, b"cHRM":32}[kind] or kind in seen:
                raise ValueError("Unexpected color metadata.")
        if kind in KEEP:
            out.extend(source[pos:end])
        elif not (kind[0] & 32) and kind != b"PLTE":
            raise ValueError("Unknown critical PNG chunk.")
        seen.add(kind)
        pos = end
        if kind == b"IEND":
            break
    if not {b"IHDR", b"IDAT", b"IEND"}.issubset(seen) or pos != len(source):
        raise ValueError("Incomplete file or trailing bytes.")
    if (b"iCCP" in seen or b"cICP" in seen) and b"sRGB" not in seen:
        raise ValueError("Convert color-managed images to a known sRGB preview first.")
    return bytes(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.suffix.lower() != ".png":
        p.error("Choose a new PNG output.")
    cleaned = copy_chunks(args.input.read_bytes())
    with args.out.open("xb") as dest:
        dest.write(cleaned)
    print("Metadata minimized. Review the image itself before sharing.")


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError) as exc:
        raise SystemExit(str(exc))
