import sys
import os
import re

try:
    import fitz  # PyMuPDF
except Exception as import_error:
    print(f"Failed to import PyMuPDF (fitz): {import_error}")
    sys.exit(1)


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

    # 3) Scan words for adjacent token sequence 'payment' 'information'
    try:
        words = page.get_text("words") or []
        # Each word tuple: (x0, y0, x1, y1, word, block_no, line_no, word_no)
        words_sorted = sorted(words, key=lambda w: (w[6], w[5], w[1], w[0]))
        for i in range(len(words_sorted) - 1):
            w1 = words_sorted[i]
            w2 = words_sorted[i + 1]
            if _normalize_text(w1[4]) == "payment" and _normalize_text(w2[4]) in ("information", "info"):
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
        top_y = max(0, top_y - 1)  # small margin above header
        redact_rect = fitz.Rect(0, top_y, page_width, page_height)
        try:
            page.add_redact_annot(redact_rect, fill=(1, 1, 1))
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


def process_pdf(input_path: str, output_path: str) -> None:
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    # Ensure output directory exists
    out_dir = os.path.dirname(output_path) or "."
    os.makedirs(out_dir, exist_ok=True)

    print(f"Opening: {input_path}")
    doc = fitz.open(input_path)
    total_redactions = 0
    try:
        for page_index, page in enumerate(doc, start=1):
            added = redact_from_header_to_page_end(page, "Payment Information")
            print(f"Page {page_index}: redactions added = {added}")
            total_redactions += added

            # Additionally, remove green WhatsApp chat button on page 1
            if page_index == 1:
                whatsapp_added = 0
                try:
                    # Redact around the text label
                    hits = page.search_for("Chat via WhatsApp", flags=fitz.TEXT_IGNORECASE)
                    for r in hits:
                        # Expand the rectangle to cover the entire button area
                        pad_x = 12
                        pad_y = 6
                        rect = fitz.Rect(max(0, r.x0 - pad_x), max(0, r.y0 - pad_y), r.x1 + pad_x, r.y1 + pad_y)
                        page.add_redact_annot(rect, fill=(1, 1, 1))
                        whatsapp_added += 1

                    # Redact any WhatsApp link annotation regions too
                    annot = page.first_annot
                    while annot is not None:
                        try:
                            atype = annot.type[1] if annot.type else ""
                            if atype.lower() == "link":
                                uri = (annot.uri or annot.info.get("uri") or "") if hasattr(annot, "uri") else (annot.info.get("uri") if annot.info else "")
                                if isinstance(uri, str) and ("whatsapp" in uri.lower() or "wa.me" in uri.lower()):
                                    rect = annot.rect
                                    page.add_redact_annot(rect, fill=(1, 1, 1))
                                    whatsapp_added += 1
                        except Exception:
                            pass
                        finally:
                            annot = annot.next

                    if whatsapp_added > 0:
                        try:
                            page.apply_redactions()
                        except Exception:
                            pass
                except Exception:
                    pass

                # If text/link not found, try image/vector based detection of green button
                try:
                    def is_greenish(rgb_tuple: tuple[float, float, float]) -> bool:
                        r, g, b = rgb_tuple
                        return g > r * 1.2 and g > b * 1.2 and g > 60

                    # Check images placed on the page
                    images = page.get_images(full=True) or []
                    for img in images:
                        # img tuple layout (xref at index 0)
                        xref = img[0]
                        rects = page.get_image_rects(xref) or []
                        for rect in rects:
                            # Heuristic: reasonable button size
                            if rect.width < 40 or rect.height < 12:
                                continue
                            if rect.width > page.rect.width * 0.9 or rect.height > page.rect.height * 0.5:
                                continue

                            # Analyze average color of the image resource
                            try:
                                pix = fitz.Pixmap(doc, xref)
                                if pix.n >= 4:  # has alpha or CMYK, convert to RGB
                                    pix = fitz.Pixmap(fitz.csRGB, pix)
                                # Sample subset to avoid heavy loops
                                step = max(1, int((pix.width * pix.height) / 10000))
                                total_r = total_g = total_b = count = 0
                                samples = pix.samples
                                n = pix.n
                                for y in range(0, pix.height, max(1, int(step ** 0.5))):
                                    row_start = y * pix.stride
                                    for x in range(0, pix.width, step):
                                        idx = row_start + x * n
                                        r = samples[idx]
                                        g = samples[idx + 1]
                                        b = samples[idx + 2]
                                        total_r += r
                                        total_g += g
                                        total_b += b
                                        count += 1
                                if count > 0:
                                    avg_r = total_r / count
                                    avg_g = total_g / count
                                    avg_b = total_b / count
                                else:
                                    avg_r = avg_g = avg_b = 0
                                if is_greenish((avg_r, avg_g, avg_b)):
                                    pad_x = 4
                                    pad_y = 4
                                    cover = fitz.Rect(max(0, rect.x0 - pad_x), max(0, rect.y0 - pad_y), rect.x1 + pad_x, rect.y1 + pad_y)
                                    page.add_redact_annot(cover, fill=(1, 1, 1))
                                    whatsapp_added += 1
                            except Exception:
                                continue

                    # Check vector drawings (filled green rectangles/paths)
                    try:
                        drawings = page.get_drawings()
                    except Exception:
                        drawings = []
                    for dr in drawings:
                        fill = dr.get("fill")
                        if not fill:
                            continue
                        # fill is in floats 0..1 RGB
                        r = int(fill[0] * 255)
                        g = int(fill[1] * 255)
                        b = int(fill[2] * 255)
                        if not is_greenish((r, g, b)):
                            continue
                        # Get bounding box of this drawing
                        rect = fitz.Rect(dr.get("rect") or page.rect)
                        if rect.is_empty:
                            # Fallback from path's points
                            pts = []
                            for item in dr.get("items") or []:
                                # items are drawing instructions; attempt to collect points if present
                                if len(item) >= 2 and hasattr(item[1], "x"):
                                    pts.append((item[1].x, item[1].y))
                            if pts:
                                xs = [p[0] for p in pts]
                                ys = [p[1] for p in pts]
                                rect = fitz.Rect(min(xs), min(ys), max(xs), max(ys))
                        # Heuristic size bounds
                        if rect.width < 40 or rect.height < 12:
                            continue
                        if rect.width > page.rect.width * 0.95 or rect.height > page.rect.height * 0.5:
                            continue
                        pad_x = 6
                        pad_y = 3
                        cover = fitz.Rect(max(0, rect.x0 - pad_x), max(0, rect.y0 - pad_y), rect.x1 + pad_x, rect.y1 + pad_y)
                        try:
                            page.add_redact_annot(cover, fill=(1, 1, 1))
                            whatsapp_added += 1
                        except Exception:
                            pass

                    if whatsapp_added > 0:
                        try:
                            page.apply_redactions()
                        except Exception:
                            pass
                except Exception:
                    pass
                finally:
                    if whatsapp_added:
                        print(f"Page {page_index}: whatsapp button redactions = {whatsapp_added}")
                        total_redactions += whatsapp_added

        # Save regardless of whether redactions were applied (acts like a copy when none)
        doc.save(output_path, garbage=3, deflate=True)
    finally:
        doc.close()

    # Optional status output
    print(f"Redactions applied (total): {total_redactions}")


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


