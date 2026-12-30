"""Compare aligned binary silhouettes or camera normals. Local files only."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image


def mask(path):
    with Image.open(path) as im:
        if im.mode not in ("1", "L"):
            raise ValueError("Supply an explicit 1-bit or 8-bit grayscale mask, white = included.")
        m = np.asarray(im.convert("L")) >= 128
    if not m.any():
        raise ValueError("Empty mask.")
    return m


def stats(data):
    return dict(median=float(np.median(data)), p90=float(np.percentile(data, 90)),
                maximum=float(np.max(data)))


def silhouette(a, b):
    if a.shape != b.shape:
        raise ValueError("Align both masks to the same image size first.")
    rows = a.any(axis=1) & b.any(axis=1)
    if not rows.any():
        raise ValueError("No overlapping scanlines. Check framing.")
    def ends(m):
        sub = m[rows]
        return sub.argmax(axis=1), m.shape[1]-1-sub[:, ::-1].argmax(axis=1)
    al, ar = ends(a)
    bl, br = ends(b)
    dl, dr = bl-al, br-ar
    result = dict(height=a.shape[0], width=a.shape[1], shared_rows=int(rows.sum()),
                  reference_only_rows=int((a.any(axis=1) & ~b.any(axis=1)).sum()),
                  candidate_only_rows=int((b.any(axis=1) & ~a.any(axis=1)).sum()),
                  iou=float((a & b).sum()/(a | b).sum()),
                  left_abs_px=stats(abs(dl)), right_abs_px=stats(abs(dr)),
                  median_left_shift_px=float(np.median(dl)),
                  median_right_shift_px=float(np.median(dr)),
                  median_width_change_px=float(np.median(dr-dl)))
    rgb = np.zeros((*a.shape, 3), dtype=np.uint8)
    rgb[a & b] = (190, 190, 190)
    rgb[a & ~b] = (13, 168, 232)
    rgb[~a & b] = (242, 111, 39)
    return result, rgb


def normals(a, b, keep):
    if a.ndim != 3 or a.shape[-1] != 3 or a.shape != b.shape or a.shape[:2] != keep.shape:
        raise ValueError("Expected matching H x W x 3 arrays and an H x W mask.")
    if any(x.dtype.kind != "f" for x in (a,b)):
        raise ValueError("Decode normals to signed floating-point XYZ first.")
    a, b = a.astype(np.float64), b.astype(np.float64)
    u, v = np.linalg.norm(a, axis=-1), np.linalg.norm(b, axis=-1)
    ok = keep & np.isfinite(u) & np.isfinite(v) & (u > 1e-8) & (v > 1e-8)
    if not ok.any():
        raise ValueError("No valid normal pairs.")
    aa, bb = a[ok]/u[ok, None], b[ok]/v[ok, None]
    dot = np.einsum("ij,ij->i", aa, bb)
    angles = np.degrees(np.arccos(np.clip(dot, -1.0, 1.0)))
    result = dict(selected=int(keep.sum()), valid=int(ok.sum()), excluded=int((keep & ~ok).sum()),
                  angle_degrees=stats(angles))
    rgb = np.zeros((*keep.shape, 3), dtype=np.uint8)
    t = np.clip(angles/90.0, 0, 1)
    rgb[ok] = np.column_stack((245*t, 95+55*t, 220*(1-t))).astype(np.uint8)
    return result, rgb


def save(folder, result, rgb):
    folder.mkdir(parents=True, exist_ok=False)
    Image.fromarray(rgb).save(folder/"preview.png")
    (folder/"report.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(result, allow_nan=False))


def demo(folder):
    folder.mkdir(parents=True, exist_ok=False)
    y,x = np.ogrid[:96,:120]
    a = (x>=24)&(x<96)&(y>=18)&(y<78)
    b = np.roll(a,3,axis=1)
    n = np.zeros((*a.shape,3),dtype=np.float32)
    n[...,2] = 1.0
    m = n.copy()
    m[...,0] = 0.5
    m[...,2] = np.sqrt(0.75)
    for tag, shape, field in (("a",a,n),("b",b,m)):
        Image.fromarray(shape.astype(np.uint8)*255).save(folder/(tag+".png"))
        np.save(folder/(tag+".npy"),field,allow_pickle=False)
    save(folder/"outline", *silhouette(a,b))
    save(folder/"angle", *normals(n,m,a))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="mode", required=True)
    for mode in ("demo","outline","normal"):
        s = subs.add_parser(mode)
        if mode != "demo":
            s.add_argument("reference",type=Path)
            s.add_argument("candidate",type=Path)
        if mode == "normal":
            s.add_argument("--mask",type=Path,required=True)
        s.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Output already exists. Choose another directory.")
    if args.mode == "demo":
        demo(args.out)
    elif args.mode == "outline":
        save(args.out, *silhouette(mask(args.reference), mask(args.candidate)))
    else:
        a = np.load(args.reference, allow_pickle=False)
        b = np.load(args.candidate, allow_pickle=False)
        save(args.out, *normals(a,b,mask(args.mask)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
