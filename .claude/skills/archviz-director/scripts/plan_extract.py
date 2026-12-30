#!/usr/bin/env python3
"""Read an architectural drawing and report what can be measured from it.

One entry point for PDF, DXF and raster plans. Writes page renders you can look
at, a dump of every text label found (dimension strings included), and for
vector sources a bounding box and line-segment summary so scale can be derived.

Usage:
  python plan_extract.py PLAN.pdf --out workdir
  python plan_extract.py PLAN.dxf --out workdir
  python plan_extract.py sketch.png --out workdir
  python plan_extract.py PLAN.pdf --calibrate 412.5 5.40      # px -> metres
  python plan_extract.py PLAN.pdf --check 96.0 0.90           # verify scale

--calibrate takes a measured pixel/unit distance and the real metres it spans,
and prints metres-per-unit plus the implied overall building size. Always run
--check afterwards on a second, independent element: one measurement can be
wrong in a way that stays invisible until the model is finished.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

# Dimension strings as they actually appear on drawings: bare millimetres
# (5400), metres with a separator (5.40 / 5,40), and imperial feet-inches.
DIM_PATTERNS = [
    (re.compile(r"\b(\d{3,5})\b"), "bare number (mm?)"),
    (re.compile(r"\b(\d{1,2}[.,]\d{1,3})\s*m?\b"), "decimal (m?)"),
    (re.compile(r"(\d{1,3})['′]\s*-?\s*(\d{1,2})[\"″]"), "feet-inches"),
]
SCALE_RE = re.compile(r"\b1\s*[:/]\s*(\d{1,4})\b")

# Elements with dependable real-world sizes, usable as rulers on any plan.
KNOWN_RULERS_M = {
    "door leaf width": 0.90,
    "door head height": 2.10,
    "stair riser": 0.17,
    "stair tread": 0.28,
    "parking bay width": 2.50,
    "parking bay length": 5.00,
    "corridor min width": 1.20,
    "wc cubicle": 0.90,
}


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def harvest_dimensions(texts):
    """Pull plausible dimension strings out of a drawing's text layer."""
    found = []
    for t in texts:
        s = t.strip()
        if not s:
            continue
        for rx, kind in DIM_PATTERNS:
            for m in rx.finditer(s):
                found.append({"raw": m.group(0), "kind": kind, "context": s[:60]})
    return found


def read_pdf(path: str, outdir: str, dpi: int):
    try:
        import fitz  # PyMuPDF
    except ImportError:
        die("PyMuPDF not installed. Run: pip install pymupdf")

    doc = fitz.open(path)
    report = {"source": path, "type": "pdf", "pages": []}

    for i, page in enumerate(doc):
        png = os.path.join(outdir, f"page_{i + 1}.png")
        page.get_pixmap(dpi=dpi).save(png)

        words = [w[4] for w in page.get_text("words")]
        rect = page.rect
        drawings = page.get_drawings()

        # Vector segment extents tell you the drawn extent of the plan, which is
        # what a pixel measurement has to be related to.
        xs, ys = [], []
        seg_count = 0
        for d in drawings:
            for item in d.get("items", []):
                for pt in item[1:]:
                    if hasattr(pt, "x"):
                        xs.append(pt.x)
                        ys.append(pt.y)
                    elif hasattr(pt, "x0"):
                        xs.extend([pt.x0, pt.x1])
                        ys.extend([pt.y0, pt.y1])
                seg_count += 1

        page_info = {
            "page": i + 1,
            "render": png,
            "render_dpi": dpi,
            "page_size_pt": [round(rect.width, 1), round(rect.height, 1)],
            "text_items": len(words),
            "vector_segments": seg_count,
            "drawn_extent_pt": (
                [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]
                if xs else None
            ),
            "stated_scales": SCALE_RE.findall(" ".join(words)),
            "dimension_candidates": harvest_dimensions(words)[:80],
        }
        report["pages"].append(page_info)

        with open(os.path.join(outdir, f"page_{i + 1}_text.txt"), "w", encoding="utf-8") as fh:
            fh.write(page.get_text())

    doc.close()
    return report


def read_dxf(path: str, outdir: str):
    try:
        import ezdxf
    except ImportError:
        die("ezdxf not installed. Run: pip install ezdxf")

    doc = ezdxf.readfile(path)
    msp = doc.modelspace()

    # $INSUNITS: 1=inches 4=mm 5=cm 6=m. Drafters set this inconsistently, so it
    # is a hint to sanity-check, never a fact to trust blindly.
    units_code = doc.header.get("$INSUNITS", 0)
    units_map = {0: "unitless", 1: "inches", 4: "mm", 5: "cm", 6: "m"}

    xs, ys, kinds, texts = [], [], {}, []
    for e in msp:
        kinds[e.dxftype()] = kinds.get(e.dxftype(), 0) + 1
        try:
            if e.dxftype() == "LINE":
                xs.extend([e.dxf.start.x, e.dxf.end.x])
                ys.extend([e.dxf.start.y, e.dxf.end.y])
            elif e.dxftype() in ("TEXT", "MTEXT"):
                # MTEXT carries formatting codes; plain_text() strips them.
                # TEXT has no such method, so fall back to the raw attribute.
                get_plain = getattr(e, "plain_text", None)
                texts.append(get_plain() if callable(get_plain) else e.dxf.text)
            elif e.dxftype() == "LWPOLYLINE":
                for p in e.get_points():
                    xs.append(p[0])
                    ys.append(p[1])
        except Exception:
            continue

    bbox = [min(xs), min(ys), max(xs), max(ys)] if xs else None
    span = round(max(bbox[2] - bbox[0], bbox[3] - bbox[1]), 2) if bbox else None

    report = {
        "source": path,
        "type": "dxf",
        "declared_units": units_map.get(units_code, f"code {units_code}"),
        "entity_counts": kinds,
        "bounding_box": [round(v, 2) for v in bbox] if bbox else None,
        "largest_span_in_file_units": span,
        "dimension_candidates": harvest_dimensions(texts)[:80],
        "layers": sorted({l.dxf.name for l in doc.layers}),
    }

    # The unit sanity check that stops a 12 m wall becoming 12 km.
    if span:
        report["span_if_mm_metres"] = round(span / 1000.0, 2)
        report["span_if_cm_metres"] = round(span / 100.0, 2)
        report["span_if_m_metres"] = span
        report["unit_verdict"] = (
            "mm" if 3 <= span / 1000.0 <= 500 else
            "cm" if 3 <= span / 100.0 <= 500 else
            "m" if 3 <= span <= 500 else
            "AMBIGUOUS — ask the architect for the drawing units"
        )

    with open(os.path.join(outdir, "dxf_text.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(t for t in texts if t))
    return report


def read_image(path: str, outdir: str):
    try:
        from PIL import Image
    except ImportError:
        die("Pillow not installed. Run: pip install pillow")

    with Image.open(path) as im:
        w, h = im.size
        copy = os.path.join(outdir, "plan.png")
        im.convert("RGB").save(copy)

    return {
        "source": path,
        "type": "image",
        "size_px": [w, h],
        "render": copy,
        "note": (
            "Raster plan: no text or vector layer. Read the render visually, "
            "find a dimension string or a known element, and calibrate with "
            "--calibrate <pixel_distance> <real_metres>."
        ),
        "rulers_m": KNOWN_RULERS_M,
    }


def calibrate(px: float, metres: float, extent: float | None):
    mpu = metres / px
    out = {
        "measured_units": px,
        "real_metres": metres,
        "metres_per_unit": round(mpu, 6),
        "units_per_metre": round(1.0 / mpu, 4),
    }
    if extent:
        out["implied_drawing_extent_m"] = round(extent * mpu, 2)
    out["next"] = (
        "Verify with a second independent element: "
        "python plan_extract.py <plan> --check <px> <expected_m>"
    )
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", default="plan_out")
    ap.add_argument("--dpi", type=int, default=200,
                    help="render DPI for PDF pages (200 reads dimension text well)")
    ap.add_argument("--calibrate", nargs=2, type=float, metavar=("PX", "METRES"),
                    help="establish scale from one measured element")
    ap.add_argument("--check", nargs=2, type=float, metavar=("PX", "EXPECTED_M"),
                    help="verify an established scale against a second element")
    ap.add_argument("--extent", type=float, default=None,
                    help="drawing extent in the same units as --calibrate PX")
    args = ap.parse_args()

    if not os.path.exists(args.plan):
        die(f"no such file: {args.plan}")
    os.makedirs(args.out, exist_ok=True)

    ext = os.path.splitext(args.plan)[1].lower()
    if ext == ".pdf":
        report = read_pdf(args.plan, args.out, args.dpi)
    elif ext in (".dxf", ".dwg"):
        if ext == ".dwg":
            die("DWG is a closed binary format. Ask for a DXF or PDF export.")
        report = read_dxf(args.plan, args.out)
    elif ext in (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"):
        report = read_image(args.plan, args.out)
    else:
        die(f"unsupported format: {ext}")

    if args.calibrate:
        report["calibration"] = calibrate(args.calibrate[0], args.calibrate[1], args.extent)
    if args.check:
        px, expected = args.check
        cal = report.get("calibration")
        if not cal:
            report["check"] = "run --calibrate in the same invocation to check against it"
        else:
            got = px * cal["metres_per_unit"]
            err = abs(got - expected) / expected * 100
            report["check"] = {
                "measured_m": round(got, 3),
                "expected_m": expected,
                "error_pct": round(err, 1),
                "verdict": "PASS" if err < 5 else "FAIL — scale is wrong, recalibrate",
            }

    path = os.path.join(args.out, "plan_report.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    print(json.dumps(report, indent=2, ensure_ascii=False)[:4000])
    print(f"\nfull report: {path}")


if __name__ == "__main__":
    main()
