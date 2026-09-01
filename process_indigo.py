import argparse
import sys
from typing import Optional

import fitz  # PyMuPDF


def find_baggage_page(doc: fitz.Document) -> tuple[Optional[int], Optional[fitz.Rect]]:
    """Return (page_index, rect) of the first occurrence of 'Baggage Information'.

    If not found, returns (None, None).
    """
    query = "Baggage Information"
    for page_index in range(len(doc)):
        page = doc[page_index]
        rects = page.search_for(query)
        if rects:
            # Use the first occurrence on the page
            return page_index, rects[0]
    return None, None


def find_next_section_top(page: fitz.Page, after_y: float) -> Optional[float]:
    """Heuristically find the top Y coordinate of the next section following
    the 'Baggage Information' header on the same page.

    We look for common Indigo headings that typically follow the baggage section.
    Returns the Y position (top) of the next section if found; otherwise None.
    """
    candidate_headings = [
        "Fare Summary",
        "Fare Details",
        "Payment Details",
        "Passenger Details",
        "Important Information",
        "Terms and Conditions",
        "Contact Information",
        "Itinerary Details",
    ]

    next_tops: list[float] = []
    for heading in candidate_headings:
        rects = page.search_for(heading)
        for r in rects:
            # Consider only headings that appear after the baggage header
            if r.y0 > after_y:
                next_tops.append(r.y0)

    if not next_tops:
        return None

    return min(next_tops)


def _find_heading_rects_by_blocks(page: fitz.Page, headings_lower: list[str]) -> list[fitz.Rect]:
    """Find heading rectangles by scanning text blocks case-insensitively."""
    rects: list[fitz.Rect] = []
    blocks = page.get_text("blocks") or []
    for block in blocks:
        if len(block) < 5:
            continue
        x0, y0, x1, y1, text = block[:5]
        if not text:
            continue
        t = text.strip().lower()
        # heading match: startswith any heading or equals
        if any(t.startswith(h) or t == h for h in headings_lower):
            rects.append(fitz.Rect(x0, y0, x1, y1))
    return rects


def _find_next_section_top_by_blocks(page: fitz.Page, after_y: float, candidate_headings_lower: list[str]) -> Optional[float]:
    """Find the Y top of the next section heading after after_y using blocks."""
    blocks = page.get_text("blocks") or []
    candidates_y: list[float] = []
    for block in blocks:
        if len(block) < 5:
            continue
        x0, y0, x1, y1, text = block[:5]
        if not text:
            continue
        t = text.strip().lower()
        if y0 > after_y and any(t.startswith(h) or t == h for h in candidate_headings_lower):
            candidates_y.append(y0)
    if not candidates_y:
        return None
    return min(candidates_y)


def redact_sections(page: fitz.Page, headings_to_remove: list[str], all_section_headings: list[str]) -> int:
    """Redact full sections from heading down to the next heading (or page bottom)."""
    headings_lower = [h.lower() for h in headings_to_remove]
    all_headings_lower = [h.lower() for h in all_section_headings]

    rects = _find_heading_rects_by_blocks(page, headings_lower)
    count = 0
    for r in rects:
        next_top = _find_next_section_top_by_blocks(page, r.y1, all_headings_lower)
        y1 = next_top if next_top is not None else page.rect.y1
        band = fitz.Rect(page.rect.x0, r.y0, page.rect.x1, y1)
        page.add_redact_annot(band, fill=(1, 1, 1))
        count += 1
    if count:
        page.apply_redactions()
    return count


def truncate_after_baggage(input_pdf: str, output_pdf: str) -> bool:
    """Open input PDF, keep content up to and including the 'Baggage Information' section.

    - Deletes all pages after the page that contains 'Baggage Information'.
    - On that page, crops away content after the next detected section heading.

    Returns True on success, False if the marker wasn't found (outputs a copy of the original).
    """
    with fitz.open(input_pdf) as doc:
        page_index, baggage_rect = find_baggage_page(doc)

        if page_index is None or baggage_rect is None:
            # Marker not found; save original as-is to the output for safety
            doc.save(output_pdf)
            return False

        # Redact whole sections (Flight summary, Contact Details, Note) on all pages
        # up to and including the baggage page, by heading-to-next-heading bands.
        section_headings = [
            "Baggage Information",
            "Fare Summary",
            "Fare Details",
            "Payment Details",
            "Passenger Details",
            "Important Information",
            "Terms and Conditions",
            "Contact Information",
            "Itinerary Details",
            "Flight summary",
            "Contact Details",
            "Note",
        ]
        headings_to_remove = [
            "Flight summary",
            "Contact Details",
            "Note",
        ]

        for i in range(0, page_index + 1):
            try:
                redact_sections(doc[i], headings_to_remove, section_headings)
            except Exception:
                pass

        # Find what comes after "Baggage Information" on the baggage page and redact it
        page = doc[page_index]
        next_top_y = find_next_section_top(page, after_y=baggage_rect.y1)

        # Determine the vertical bottom of the baggage section
        cutoff_y: Optional[float] = None
        if next_top_y is not None:
            cutoff_y = next_top_y
        else:
            # Fallback: find the last line of text in the same column as the baggage header
            column_rect = fitz.Rect(
                max(page.rect.x0, baggage_rect.x0 - 10),
                baggage_rect.y0,
                min(page.rect.x1, baggage_rect.x1 + 10),
                page.rect.y1,
            )

            words = page.get_text("words")
            last_line_y = None
            for x0, y0, x1, y1, w, *_ in words:
                if y0 >= baggage_rect.y0 and y1 <= page.rect.y1:
                    if x1 >= column_rect.x0 and x0 <= column_rect.x1:
                        last_line_y = y1 if last_line_y is None else max(last_line_y, y1)

            if last_line_y is not None:
                # Add a small padding below the last line
                cutoff_y = min(page.rect.y1, last_line_y + 30)

        # Redact everything after the baggage section on this page (instead of cropping)
        if cutoff_y is not None and cutoff_y < page.rect.y1:
            redact_rect = fitz.Rect(page.rect.x0, cutoff_y, page.rect.x1, page.rect.y1)
            page.add_redact_annot(redact_rect, fill=(1, 1, 1))
            page.apply_redactions()

        # Delete all pages after the baggage page
        if page_index < len(doc) - 1:
            # delete_pages expects inclusive range
            doc.delete_pages(page_index + 1, len(doc) - 1)

        # Save the modified PDF
        doc.save(output_pdf)
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove everything after 'Baggage Information' in an Indigo itinerary PDF.")
    parser.add_argument(
        "input",
        nargs="?",
        default="/Applications/MAMP/htdocs/pdfprocess/PDF-Formats/Indigo/Itinerary.pdf",
        help="Path to input PDF (default: sample Indigo itinerary)",
    )
    parser.add_argument(
        "output",
        nargs="?",
        default="/Applications/MAMP/htdocs/pdfprocess/PDF-Formats/Indigo/Itinerary_trimmed.pdf",
        help="Path to output PDF (default: trimmed PDF alongside sample)",
    )
    args = parser.parse_args()

    found = truncate_after_baggage(args.input, args.output)

    if found:
        print(f"Success: Wrote trimmed PDF to {args.output}")
    else:
        print(
            "Warning: 'Baggage Information' not found. Copied original to output without trimming.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()


