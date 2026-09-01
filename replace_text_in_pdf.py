#!/usr/bin/env python3
"""
Replace text in a PDF by redacting matching areas and drawing replacement text.

Usage:
  python replace_text_in_pdf.py INPUT_PDF OUTPUT_PDF --find "Old" --replace "New" [--case-sensitive] [--debug]

Notes:
  - This performs a visual replacement (redact + write new text). It does not edit
    original PDF text objects. This is reliable for receipts/itineraries.
  - The replacement text is placed within the found rectangle using a reasonable font size.
"""

import argparse
import json
import sys
import shutil
import uuid
from pathlib import Path

try:
    import fitz  # PyMuPDF
except Exception as e:  # pragma: no cover
    print(json.dumps({
        "success": False,
        "message": "PyMuPDF (fitz) not available",
        "error": str(e)
    }))
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Find and replace text in a PDF (visual redaction + draw)")
    parser.add_argument("input_pdf", help="Path to input PDF")
    parser.add_argument("output_pdf", help="Path to output PDF")
    parser.add_argument("--find", dest="find_text", default=None, help="Text to find")
    parser.add_argument("--replace", dest="replace_text", default=None, help="Replacement text")
    parser.add_argument("--case-sensitive", dest="case_sensitive", action="store_true", help="Match case sensitively")
    parser.add_argument("--remove-line-prefix", dest="remove_line_prefix", default=None, help="Remove any text line starting with this prefix")
    parser.add_argument("--debug", action="store_true", help="Include debug output in JSON")
    return parser.parse_args()


def choose_font_size(rect_height: float, text: str) -> float:
    # Simple heuristic to fit text within the rectangle.
    # Start from rectangle height - small padding, clamp between 6 and 18pt.
    base = max(6.0, min(18.0, rect_height - 1.0))
    return base


def replace_text_visual(doc: "fitz.Document", find_text: str, replace_text: str, case_sensitive: bool, debug: bool):
    total_found = 0
    total_replaced = 0
    page_summaries = []

    for page_index in range(len(doc)):
        page = doc[page_index]

        # Use compatible signature for search_for across PyMuPDF versions
        # Older versions do not support the case_sensitive kwarg.
        # We default to case-sensitive matching for broad compatibility.
        rects = page.search_for(find_text, quads=False)
        total_found += len(rects)

        # Stash rects to draw replacement after redaction
        draw_rects = []

        # Add redaction annotations for each rect
        for rect in rects:
            # White fill redaction box
            page.add_redact_annot(rect, fill=(1, 1, 1))
            draw_rects.append(rect)

        # Apply redactions for the page
        if rects:
            page.apply_redactions()

            # Now draw replacement text inside prior rectangles
            for rect in draw_rects:
                # Expand the rect a bit horizontally to accommodate replacement text
                extra_w = max(rect.width * 0.5, 40)
                draw_rect = fitz.Rect(rect.x0, rect.y0, rect.x1 + extra_w, rect.y1)

                # Try to fit text by reducing font size until it fits
                fontsize = choose_font_size(draw_rect.height, replace_text)
                remaining = page.insert_textbox(
                    draw_rect,
                    replace_text,
                    fontsize=fontsize,
                    color=(0, 0, 0),
                    align=0,
                    overlay=True,
                )

                while remaining and fontsize > 6:
                    fontsize -= 1
                    remaining = page.insert_textbox(
                        draw_rect,
                        replace_text,
                        fontsize=fontsize,
                        color=(0, 0, 0),
                        align=0,
                        overlay=True,
                    )

                total_replaced += 1

        if debug:
            page_summaries.append({
                "page": page_index + 1,
                "found": len(rects),
                "rects": [
                    {"x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1}
                    for r in rects
                ]
            })

    return {
        "found": total_found,
        "replaced": total_replaced,
        "pages": page_summaries if debug else None,
    }


def remove_lines_with_prefix(doc: "fitz.Document", prefix: str, debug: bool):
    removed = 0
    pages = []
    for page_index in range(len(doc)):
        page = doc[page_index]
        info = []
        # Use dict structure to access line-level bboxes
        text_dict = page.get_text("dict")
        page_had = 0
        for block in text_dict.get("blocks", []):
            for line in block.get("lines", []):
                # Concatenate span texts to reconstruct the line
                line_text = "".join(span.get("text", "") for span in line.get("spans", []))
                if line_text.strip().startswith(prefix):
                    # Compute union bbox of all spans in this line
                    rect = None
                    for span in line.get("spans", []):
                        bbox = span.get("bbox")
                        if not bbox:
                            continue
                        r = fitz.Rect(bbox)
                        rect = r if rect is None else rect | r
                    if rect is not None:
                        # Add redaction for the line area with white fill
                        page.add_redact_annot(rect, fill=(1, 1, 1))
                        page_had += 1
                        removed += 1
                        if debug:
                            info.append({
                                "text": line_text,
                                "rect": {"x0": rect.x0, "y0": rect.y0, "x1": rect.x1, "y1": rect.y1}
                            })

        if page_had:
            page.apply_redactions()
        if debug and info:
            pages.append({"page": page_index + 1, "removed": page_had, "lines": info})

    return {"removed": removed, "pages": pages if debug else None}


def main():
    args = parse_args()
    input_path = Path(args.input_pdf)
    output_path = Path(args.output_pdf)

    try:
        if not input_path.exists():
            raise FileNotFoundError(f"Input PDF not found: {input_path}")

        # Load and work in memory; then save to output path
        with fitz.open(input_path) as doc:
            overall = {"occurrences_found": 0, "occurrences_replaced": 0, "lines_removed": 0}
            debug_info = {}

            # Validate operation modes
            if (args.find_text is None) ^ (args.replace_text is None):
                raise ValueError("Both --find and --replace must be provided together, or neither.")
            if not args.remove_line_prefix and args.find_text is None and args.replace_text is None:
                raise ValueError("No operation specified. Use --remove-line-prefix or --find with --replace.")

            # Perform find/replace if requested
            if args.find_text is not None and args.replace_text is not None:
                summary = replace_text_visual(
                    doc,
                    find_text=args.find_text,
                    replace_text=args.replace_text,
                    case_sensitive=args.case_sensitive,
                    debug=args.debug,
                )
                overall["occurrences_found"] = summary["found"]
                overall["occurrences_replaced"] = summary["replaced"]
                if args.debug:
                    debug_info["replace"] = summary["pages"]

            # Remove lines with given prefix if requested
            if args.remove_line_prefix:
                rem = remove_lines_with_prefix(doc, args.remove_line_prefix, args.debug)
                overall["lines_removed"] = rem["removed"]
                if args.debug:
                    debug_info["removed_lines"] = rem["pages"]

            # Ensure parent exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # If writing back to the same file, save to a temp and then replace
            same_target = input_path.resolve() == output_path.resolve()
            if same_target:
                tmp_path = output_path.with_suffix(output_path.suffix + f".tmp.{uuid.uuid4().hex}.pdf")
                doc.save(tmp_path, deflate=True, garbage=3)
                # Replace original atomically
                shutil.move(str(tmp_path), str(output_path))
            else:
                # Save a clean copy
                doc.save(output_path, deflate=True, garbage=3)

        result = {
            "success": True,
            "message": "PDF text operations completed",
            "occurrences_found": overall.get("occurrences_found", 0),
            "occurrences_replaced": overall.get("occurrences_replaced", 0),
            "lines_removed": overall.get("lines_removed", 0),
        }
        if args.debug:
            result["debug_info"] = {
                "input": str(input_path),
                "output": str(output_path),
                "case_sensitive": args.case_sensitive,
                **debug_info,
            }

        print(json.dumps(result))
        sys.exit(0)

    except Exception as exc:  # pragma: no cover
        print(json.dumps({
            "success": False,
            "message": "Failed to replace text in PDF",
            "error": str(exc),
            "traceback": getattr(exc, "__traceback__", None).__class__.__name__ if getattr(exc, "__traceback__", None) else None,
        }))
        sys.exit(1)


if __name__ == "__main__":
    main()


