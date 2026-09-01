#!/usr/bin/env python3
import argparse
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

try:
    import fitz  # PyMuPDF
except Exception as e:
    print(f"Error: PyMuPDF not available: {e}", file=sys.stderr)
    sys.exit(1)


# ------------------------ Text utils ------------------------

def normalize_text(s: str) -> str:
    t = s.strip().lower()
    # Unify ampersand variations to 'and'
    t = t.replace("&", "and")
    # Remove non-letters to be resilient to spacing and punctuation
    t = "".join(ch for ch in t if ("a" <= ch <= "z") or ch.isspace())
    # Collapse spaces
    t = " ".join(t.split())
    return t


def compact_key(s: str) -> str:
    # For equality checks independent of spacing
    return normalize_text(s).replace(" ", "")


# Headings we want removed and a broad set of headings to help delimit sections
REMOVE_TARGETS_RAW = [
    "Fare Details",
    "Terms & Conditions",
    "Terms and Conditions",
]

ALL_SECTION_HEADINGS_RAW = [
    # Primary
    "Fare Details",
    "Fare Summary",
    "Payment Details",
    "Passenger Details",
    "Important Information",
    "Terms & Conditions",
    "Terms and Conditions",
    "Contact Details",
    "Contact Information",
    "Itinerary Details",
    "Flight summary",
    "Note",
    "Baggage Information",
    # Extras just in case the template varies
    "Travel Details",
    "Flight Details",
    "Booking Details",
    "Customer Details",
]

REMOVE_TARGETS = {compact_key(h) for h in REMOVE_TARGETS_RAW}
ALL_SECTION_HEADINGS = {compact_key(h) for h in ALL_SECTION_HEADINGS_RAW}


# ------------------------ Data structures ------------------------

@dataclass
class Heading:
    page_index: int
    y_top: float
    rect: fitz.Rect
    key: str  # normalized compact key


# ------------------------ Detection ------------------------

def iter_line_rects(page: "fitz.Page") -> List[Tuple[str, fitz.Rect, float]]:
    lines: List[Tuple[str, fitz.Rect, float]] = []
    d = page.get_text("dict") or {}
    for block in d.get("blocks", []):
        for line in block.get("lines", []):
            line_text = "".join(span.get("text", "") for span in line.get("spans", []))
            # Compute union bbox for the line
            union: Optional[fitz.Rect] = None
            max_size: float = 0.0
            for span in line.get("spans", []):
                bbox = span.get("bbox")
                size = float(span.get("size", 0))
                if bbox:
                    r = fitz.Rect(bbox)
                    union = r if union is None else (union | r)
                if size > max_size:
                    max_size = size
            if union is None:
                continue
            t = line_text.strip()
            if not t:
                continue
            lines.append((t, union, max_size))
    return lines


def detect_headings(doc: "fitz.Document") -> List[Heading]:
    headings: List[Heading] = []
    for page_index in range(len(doc)):
        page = doc[page_index]
        for text, rect, _fontsize in iter_line_rects(page):
            key = compact_key(text)
            if key in ALL_SECTION_HEADINGS:
                headings.append(Heading(page_index=page_index, y_top=rect.y0, rect=rect, key=key))
    # Sort by location in document
    headings.sort(key=lambda h: (h.page_index, h.y_top))
    return headings


# ------------------------ Redaction logic ------------------------

def add_redaction_band(page: "fitz.Page", y0: float, y1: float) -> None:
    y0c = max(page.rect.y0, y0)
    y1c = min(page.rect.y1, y1)
    if y1c <= y0c:
        return
    band = fitz.Rect(page.rect.x0, y0c, page.rect.x1, y1c)
    page.add_redact_annot(band, fill=(1, 1, 1))


def remove_sections(doc: "fitz.Document") -> int:
    headings = detect_headings(doc)
    if not headings:
        return 0

    # Identify indices of headings to remove
    remove_indices = [i for i, h in enumerate(headings) if h.key in REMOVE_TARGETS]
    if not remove_indices:
        return 0

    removed_count = 0

    for idx in remove_indices:
        start = headings[idx]
        # Find the next heading after this start (any heading)
        if idx + 1 < len(headings):
            end = headings[idx + 1]
            end_page, end_y = end.page_index, end.rect.y0
        else:
            end = None
            end_page, end_y = len(doc) - 1, doc[-1].rect.y1

        start_page, start_y = start.page_index, start.rect.y0

        if start_page == end_page:
            page = doc[start_page]
            add_redaction_band(page, start_y, end_y)
            if page.has_redactions():
                page.apply_redactions()
            removed_count += 1
        else:
            # Redact from start heading to bottom of its page
            sp = doc[start_page]
            add_redaction_band(sp, start_y, sp.rect.y1)
            if sp.has_redactions():
                sp.apply_redactions()

            # Redact full pages in between
            for pidx in range(start_page + 1, end_page):
                p = doc[pidx]
                add_redaction_band(p, p.rect.y0, p.rect.y1)
                if p.has_redactions():
                    p.apply_redactions()

            # Redact from top of end page up to end heading top
            ep = doc[end_page]
            add_redaction_band(ep, ep.rect.y0, end_y)
            if ep.has_redactions():
                ep.apply_redactions()

            removed_count += 1

    return removed_count


# ------------------------ Orchestration ------------------------

def process_pdf(input_pdf: str, output_pdf: str) -> int:
    input_path = Path(input_pdf)
    output_path = Path(output_pdf)

    if not input_path.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    with fitz.open(str(input_path)) as doc:
        removed = remove_sections(doc)

        # Safe save if overwriting same file
        same_target = input_path.resolve() == output_path.resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if same_target:
            tmp_path = output_path.with_suffix(output_path.suffix + f".tmp.{uuid.uuid4().hex}.pdf")
            doc.save(tmp_path, deflate=True, garbage=3)
            shutil.move(str(tmp_path), str(output_path))
        else:
            doc.save(str(output_path), deflate=True, garbage=3)

    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove 'Fare Details' and 'Terms & Conditions' sections from a Top Travel Trip PDF.")
    parser.add_argument("input", nargs="?", default="/Applications/MAMP/htdocs/pdfprocess/PDF-Formats/Top-Travel-Trip/Top Travel Trip Email (6).pdf", help="Path to input PDF")
    parser.add_argument("output", nargs="?", default="/Applications/MAMP/htdocs/pdfprocess/PDF-Formats/Top-Travel-Trip/Top Travel Trip Email (6)_cleaned.pdf", help="Path to output PDF (can be same as input)")
    args = parser.parse_args()

    try:
        removed = process_pdf(args.input, args.output)
        print(f"Removed sections count: {removed}")
        sys.exit(0)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
