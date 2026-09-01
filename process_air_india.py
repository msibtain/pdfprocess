import sys
import os
import re

try:
    import fitz  # PyMuPDF
except Exception as import_error:
    print(f"Failed to import PyMuPDF (fitz): {import_error}")
    sys.exit(1)


# Redaction fill color (RGB in 0..1) -> rgba(199, 232, 241)
REDACTION_FILL = (199/255, 232/255, 241/255)


def _normalize_text(text: str) -> str:
    # Collapse whitespace and lowercase for robust matching
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _header_regex(header_text: str) -> re.Pattern:
    # Build a tolerant regex: allow arbitrary whitespace/punctuation between words
    parts = [re.escape(p) for p in header_text.split()]
    pattern = r"\b" + r"[\s:\-_/,.]*".join(parts) + r"\b[:]?"
    return re.compile(pattern, re.IGNORECASE)


def _find_header_y_positions(page: "fitz.Page", header_text: str) -> list[float]:
    """Return a list of Y positions where the header appears on the page."""
    y_positions: list[float] = []

    # 1) Try native search (fastest)
    try:
        hits = page.search_for(header_text, flags=fitz.TEXT_IGNORECASE)
        for r in hits:
            y_positions.append(r.y0)
    except Exception:
        pass

    # 2) Scan blocks for robust matching
    try:
        header_re = _header_regex(header_text)
        for block in page.get_text("blocks") or []:
            # block = (x0, y0, x1, y1, text, block_no, block_type)
            if len(block) >= 5:
                text = block[4] or ""
                if header_re.search(text):
                    y_positions.append(float(block[1]))
    except Exception:
        pass

    # 3) Scan words for adjacent token sequence 'fare' 'details'
    try:
        words = page.get_text("words") or []
        # Each word tuple: (x0, y0, x1, y1, word, block_no, line_no, word_no)
        words_sorted = sorted(words, key=lambda w: (w[6], w[5], w[1], w[0]))
        for i in range(len(words_sorted) - 1):
            w1 = words_sorted[i]
            w2 = words_sorted[i + 1]
            if _normalize_text(w1[4]) == "fare" and _normalize_text(w2[4]) in ("details", "info"):
                # Same line heuristic
                if abs(w1[1] - w2[1]) < 2.0:
                    y_positions.append(min(w1[1], w2[1]))
    except Exception:
        pass

    # Deduplicate and sort
    y_positions = sorted({round(y, 2) for y in y_positions})
    return y_positions


def redact_from_header_to_page_end(page: "fitz.Page", header_text: str) -> int:
    """
    Find occurrences of header_text on the page (case-insensitive) and add redactions
    from the header's top Y position down to the bottom of the page, spanning full width.

    Returns the number of redaction regions added on this page.
    """
    y_positions = _find_header_y_positions(page, header_text)

    if not y_positions:
        return 0

    added = 0
    page_width = page.rect.width
    page_height = page.rect.height

    for top_y in y_positions:
        top_y = max(0, top_y - 18)  # small margin above header
        redact_rect = fitz.Rect(0, top_y, page_width, page_height)
        try:
            page.add_redact_annot(redact_rect, fill=(1,1,1))
            added += 1
        except Exception:
            # Skip problematic regions but continue
            continue

    if added > 0:
        try:
            page.apply_redactions()
        except Exception as e:
            # If applying redactions fails, try to remove annots to avoid corrupt output
            try:
                for annot in list(page.annots() or []):
                    if annot.type[0] == fitz.PDF_ANNOT_REDACT:
                        annot.delete()
            except Exception:
                pass
            raise e

    return added


def _normalize_token(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (token or "").lower())


def redact_phrase_text(page: "fitz.Page", phrase: str) -> int:
    """
    Redact occurrences of a short phrase like 'Know more' using both
    native search and a word-sequence fallback for PDFs that split text.
    """
    total_added = 0

    # 1) Try native search across a few capitalization variants
    variants = {phrase, phrase.lower(), phrase.upper(), phrase.title()}
    try:
        for variant in variants:
            hits = page.search_for(variant, flags=fitz.TEXT_IGNORECASE)
            for r in hits:
                page.add_redact_annot(r, fill=(1,1,1))
                total_added += 1
    except Exception:
        pass

    # 2) Word-level matching fallback to catch split tokens or odd spacing
    try:
        target_tokens = [_normalize_token(t) for t in phrase.split() if t]
        if target_tokens:
            words = page.get_text("words") or []
            # word tuple: (x0, y0, x1, y1, word, block_no, line_no, word_no)
            words_sorted = sorted(words, key=lambda w: (w[6], w[5], w[7]))
            i = 0
            n = len(words_sorted)
            while i < n:
                w = words_sorted[i]
                token = _normalize_token(w[4])
                if token == target_tokens[0]:
                    # attempt to match subsequent tokens mostly on same line
                    j = i
                    matched_rect = fitz.Rect(w[0], w[1], w[2], w[3])
                    ok = True
                    for k in range(1, len(target_tokens)):
                        j += 1
                        if j >= n:
                            ok = False
                            break
                        wj = words_sorted[j]
                        tokj = _normalize_token(wj[4])
                        # same line (or nearly same y)
                        if abs(wj[1] - w[1]) > 2.0:
                            ok = False
                            break
                        if tokj != target_tokens[k]:
                            ok = False
                            break
                        matched_rect |= fitz.Rect(wj[0], wj[1], wj[2], wj[3])
                    if ok:
                        # small padding
                        pad_x = 2
                        pad_y = 0
                        cover = fitz.Rect(max(0, matched_rect.x0 - pad_x), max(0, matched_rect.y0 - pad_y), matched_rect.x1 + pad_x, matched_rect.y1 + pad_y)
                        try:
                            page.add_redact_annot(cover, fill=(1,1,1))
                            total_added += 1
                        except Exception:
                            pass
                        # move past this match
                        i = j
                i += 1
    except Exception:
        pass

    if total_added > 0:
        try:
            page.apply_redactions()
        except Exception:
            pass

    return total_added


def redact_line_starting_with(page: "fitz.Page", prefix: str) -> int:
    """
    Redact entire lines that start with the given prefix.
    Uses word-level matching to identify the line and redacts the entire line width.
    """
    total_added = 0
    
    try:
        # Normalize the target prefix tokens
        target_tokens = [_normalize_token(t) for t in prefix.split() if t]
        if not target_tokens:
            return 0
        
        words = page.get_text("words") or []
        # Group words by line (using y position)
        words_sorted = sorted(words, key=lambda w: (w[1], w[0]))  # sort by y, then x
        
        i = 0
        n = len(words_sorted)
        
        while i < n:
            w = words_sorted[i]
            token = _normalize_token(w[4])
            
            # Check if we start a match with the prefix
            if token == target_tokens[0]:
                # Try to match the entire prefix
                j = i
                matched_rect = fitz.Rect(w[0], w[1], w[2], w[3])
                match_ok = True
                
                for k in range(1, len(target_tokens)):
                    j += 1
                    if j >= n:
                        match_ok = False
                        break
                    wj = words_sorted[j]
                    tokj = _normalize_token(wj[4])
                    # Check if on same line (same y position)
                    if abs(wj[1] - w[1]) > 2.0:
                        match_ok = False
                        break
                    if tokj != target_tokens[k]:
                        match_ok = False
                        break
                    matched_rect |= fitz.Rect(wj[0], wj[1], wj[2], wj[3])
                
                if match_ok:
                    # We found the prefix on this line, now redact the entire line
                    line_y = w[1]
                    page_width = page.rect.width
                    
                    # Extend the redaction to cover the full line width
                    full_line_rect = fitz.Rect(0, line_y, page_width, line_y + 12)
                    
                    try:
                        page.add_redact_annot(full_line_rect, fill=(1,1,1))
                        total_added += 1
                    except Exception:
                        pass
                    
                    # Move past this match
                    i = j
                else:
                    i += 1
            else:
                i += 1
    
    except Exception:
        pass
    
    if total_added > 0:
        try:
            page.apply_redactions()
        except Exception:
            pass
    
    return total_added


def find_line_y_starting_with(page: "fitz.Page", prefix: str):
    """
    Return the Y position (top) of the first line that starts with the given prefix (case-insensitive).
    Uses word-level matching and a tolerant token comparison similar to redact_line_starting_with.
    Returns None if not found.
    """
    try:
        target_tokens = [_normalize_token(t) for t in prefix.split() if t]
        if not target_tokens:
            return None

        words = page.get_text("words") or []
        words_sorted = sorted(words, key=lambda w: (w[1], w[0]))

        i = 0
        n = len(words_sorted)
        while i < n:
            w = words_sorted[i]
            token = _normalize_token(w[4])
            if token == target_tokens[0]:
                j = i
                match_ok = True
                for k in range(1, len(target_tokens)):
                    j += 1
                    if j >= n:
                        match_ok = False
                        break
                    wj = words_sorted[j]
                    tokj = _normalize_token(wj[4])
                    if abs(wj[1] - w[1]) > 2.0:
                        match_ok = False
                        break
                    if tokj != target_tokens[k]:
                        match_ok = False
                        break
                if match_ok:
                    return float(w[1])
            i += 1
    except Exception:
        pass
    return None


def process_pdf(input_path: str, output_path: str) -> None:
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    # Ensure output directory exists
    out_dir = os.path.dirname(output_path) or "."
    os.makedirs(out_dir, exist_ok=True)

    print(f"Opening: {input_path}")
    doc = fitz.open(input_path)
    total_redactions = 0
    pages_with_fare_details: list[int] = []
    try:
        for page_index, page in enumerate(doc, start=1):
            added = redact_from_header_to_page_end(page, "Payment Details")
            print(f"Page {page_index}: redactions added = {added}")
            total_redactions += added
            if added > 0:
                pages_with_fare_details.append(page_index)
            
            # Remove lines starting with "We seek your attention"
            attention_added = redact_line_starting_with(page, "We seek your attention")
            if attention_added:
                print(f"Page {page_index}: 'We seek your attention' line redactions = {attention_added}")
                total_redactions += attention_added
            
            # Remove "Know more" text wherever it appears
            knowmore_added = redact_phrase_text(page, "Know more")
            if knowmore_added:
                print(f"Page {page_index}: 'Know more' redactions = {knowmore_added}")
                total_redactions += knowmore_added

            # Detect 'ELECTRONIC TICKET' section Y position (if present)
            eticket_y = find_line_y_starting_with(page, "ELECTRONIC TICKET")
            if eticket_y is None:
                # Try a few capitalization variants defensively
                for variant in ("Electronic Ticket", "electronic ticket"):
                    eticket_y = find_line_y_starting_with(page, variant)
                    if eticket_y is not None:
                        break
            if eticket_y is not None:
                # Machine-readable, one line per page where found
                print(f"ELECTRONIC_TICKET_Y:{{\"page\":{page_index},\"y\":{round(eticket_y, 2)} }}")

        # Save regardless of whether redactions were applied (acts like a copy when none)
        doc.save(output_path, garbage=3, deflate=True)
    finally:
        doc.close()

    # Optional status output
    print(f"Redactions applied (total): {total_redactions}")
    # Machine-readable output for integration
    print(f"FARE_DETAILS_PAGES:{pages_with_fare_details}")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: process_spicejet.py <input_pdf_path> <output_pdf_path>")
        return 2

    input_pdf = argv[1]
    output_pdf = argv[2]

    try:
        process_pdf(input_pdf, output_pdf)
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))


