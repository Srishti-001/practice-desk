from __future__ import annotations

import io
import os
import re
import shutil
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID

import fitz
import pdfplumber
import pytesseract
from PIL import Image


def extract_document(
    document_id: UUID,
    stored_path: str,
    content_type: str,
) -> dict:
    if content_type == "application/pdf":
        return _extract_pdf(document_id, stored_path)
    return _extract_image(document_id, stored_path)


def _page_anchor(document_id: UUID, page_number: int, bbox: list[float] | None = None) -> dict:
    return {
        "document_id": str(document_id),
        "page": page_number,
        "bbox": bbox,
        "text_anchor": None,
    }


def _extract_pdf(document_id: UUID, path: str) -> dict:
    pages: list[dict] = []
    tables: list[dict] = []
    warnings: list[dict] = []

    with fitz.open(path) as pdf:
        if pdf.page_count < 1:
            raise ValueError("PDF contains no pages")
        for page_index in range(pdf.page_count):
            page = pdf[page_index]
            page_number = page_index + 1
            blocks = page.get_text("blocks")
            readable = "\n".join(str(block[4]) for block in blocks if len(block) > 4)
            method = "native-text"
            words: list[dict] = []

            if len(readable.strip()) < 40:
                ocr = _ocr_pdf_page(page, page_number)
                if ocr is not None:
                    readable = ocr["text"]
                    words = ocr["words"]
                    method = "ocr"
                else:
                    warnings.append({
                        **_page_anchor(document_id, page_number),
                        "kind": "ocr_unavailable",
                        "needs_review": True,
                        "confidence": None,
                        "message": "No usable text layer and Tesseract OCR is unavailable.",
                    })

            pages.append({
                "page": page_number,
                **_page_anchor(document_id, page_number),
                "method": method,
                "transcription": readable,
                "words": words,
            })

            layout_words = words if method == 'ocr' else [
                {'text': word[4], 'bbox': list(word[:4])} for word in page.get_text('words')]
            layout_table = _aligned_invoice_table(layout_words, document_id, page_number)
            if layout_table:
                tables.append(layout_table)

    with pdfplumber.open(path) as pdf:
        for page_index, page in enumerate(pdf.pages):
            page_number = page_index + 1
            for table_index, table in enumerate(page.extract_tables() or []):
                if any(item['page'] == page_number for item in tables):
                    break
                if not table:
                    continue
                bbox = None
                if hasattr(page, "find_tables"):
                    found = page.find_tables()
                    if table_index < len(found):
                        bbox = list(found[table_index].bbox)
                tables.append({
                    "document_id": str(document_id),
                    "page": page_number,
                    "table_index": table_index,
                    "bbox": bbox,
                    "headers": table[0] if table else [],
                    "rows": table[1:] if len(table) > 1 else [],
                })

    text = "\n".join(page["transcription"] for page in pages)
    structured_fields = _parse_invoice(document_id, text, tables, pages)
    return {
        "document_id": str(document_id),
        "pages": pages,
        "tables": tables,
        "structured_fields": structured_fields,
        "warnings": warnings,
    }


def _extract_image(document_id: UUID, path: str) -> dict:
    with Image.open(path) as image:
        image = image.convert("RGB")
        ocr = _ocr_image(document_id, 1, image)
    text = ocr["text"] if ocr else ""
    warnings = []
    if ocr is None:
        warnings.append({
            **_page_anchor(document_id, 1),
            "kind": "ocr_unavailable",
            "needs_review": True,
            "confidence": None,
            "message": "Tesseract OCR is unavailable.",
        })
    pages = [{
        "page": 1,
        **_page_anchor(document_id, 1),
        "method": "ocr" if ocr else "ocr-unavailable",
        "transcription": text,
        "words": ocr["words"] if ocr else [],
    }]
    table = _aligned_invoice_table(ocr['words'], document_id, 1) if ocr else None
    tables = [table] if table else []
    structured_fields = _parse_invoice(document_id, text, tables, pages)
    return {
        "document_id": str(document_id),
        "pages": pages,
        "tables": tables,
        "structured_fields": structured_fields,
        "warnings": warnings,
    }


def _ocr_pdf_page(page: fitz.Page, page_number: int) -> dict | None:
    tesseract = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if tesseract is None:
        return None
    pytesseract.pytesseract.tesseract_cmd = tesseract
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    return _ocr_image_result(image, page_number)


def _ocr_image(document_id: UUID, page_number: int, image: Image.Image) -> dict | None:
    tesseract = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if tesseract is None:
        return None
    pytesseract.pytesseract.tesseract_cmd = tesseract
    return _ocr_image_result(image, page_number)


def _ocr_image_result(image: Image.Image, page_number: int) -> dict:
    data = pytesseract.image_to_data(
        image,
        output_type=pytesseract.Output.DICT,
        config="--psm 6",
    )
    words: list[dict] = []
    text_lines: list[str] = []
    confidences: list[float] = []
    last_line = None
    line_text: list[str] = []

    width, height = image.size
    for index, text in enumerate(data["text"]):
        if not text or not text.strip():
            continue
        confidence = _safe_confidence(data["conf"][index])
        if confidence is not None:
            confidences.append(confidence)
        left = int(data["left"][index])
        top = int(data["top"][index])
        word_width = int(data["width"][index])
        word_height = int(data["height"][index])
        bbox = [
            left / max(width, 1),
            top / max(height, 1),
            (left + word_width) / max(width, 1),
            (top + word_height) / max(height, 1),
        ]
        needs_review = confidence is not None and confidence < 70
        words.append({
            "text": text,
            "confidence": confidence,
            "needs_review": needs_review,
            "bbox": bbox,
            "page": page_number,
        })

        line_key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        if line_key != last_line:
            if line_text:
                text_lines.append(" ".join(line_text))
            line_text = []
            last_line = line_key
        line_text.append(text)
    if line_text:
        text_lines.append(" ".join(line_text))

    return {
        "text": "\n".join(text_lines),
        "words": words,
        "confidence": sum(confidences) / len(confidences) if confidences else None,
    }


def _safe_confidence(value) -> float | None:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return None
    if confidence < 0:
        return None
    return round(confidence, 2)


def _parse_invoice(
    document_id: UUID,
    text: str,
    tables: list[dict],
    pages: list[dict],
) -> dict:
    invoice_number = _first_match(text, [
        r"(?i)\binvoice(?:\s*(?:no\.?|number|#))\s*[:#]?\s*([A-Z0-9][A-Z0-9\-\/]{2,})",
        r"(?i)\bcredit\s*note(?:\s*(?:no\.?|number|#))\s*[:#]?\s*([A-Z0-9][A-Z0-9\-\/]{2,})",
    ])
    date = _first_match(text, [
        r"(?i)\b(?:invoice|bill|credit\s*note)?\s*date\s*[:\-]\s*([0-3]?\d[\-/][0-3]?\d[\-/]\d{2,4})",
        r"\b([0-3]?\d[\-/][0-3]?\d[\-/]\d{2,4})\b",
    ])
    currency = _first_match(text, [r"(?i)\b(INR|USD|EUR|GBP|AUD)\b", r"[₹$€£]"])
    vendor = _infer_vendor(text)
    reported_total = _parse_reported_total(text)

    line_items: list[dict] = []
    for table in tables:
        headers = [str(value).strip().lower() if value else "" for value in table["headers"]]
        description_index = _find_column(headers, ("description", "item", "particular", "product"))
        qty_index = _find_column(headers, ("qty", "quantity"))
        price_index = _find_column(headers, ("unit price", "rate", "price"))
        amount_index = _find_column(headers, ("amount", "total", "line total"))

        for row_index, row in enumerate(table["rows"], start=1):
            if not row:
                continue
            amount = _parse_decimal(row[amount_index]) if amount_index is not None else None
            qty = _parse_decimal(row[qty_index]) if qty_index is not None else None
            unit_price = _parse_decimal(row[price_index]) if price_index is not None else None
            description = str(row[description_index]).strip() if description_index is not None and row[description_index] else None
            if description is None and amount is None:
                continue
            line_items.append({
                "description": description,
                "qty": qty,
                "unit_price": unit_price,
                "amount": amount,
                "anchor": {
                    "document_id": str(document_id),
                    "page": table["page"],
                    "bbox": table["bbox"],
                    "text_anchor": f"table:{table['table_index']}:row:{row_index}",
                },
            })

    computed_sum = None
    if line_items:
        amounts = [item["amount"] for item in line_items if item["amount"] is not None]
        if amounts:
            computed_sum = sum(amounts, Decimal("0"))
    mismatch = (
        reported_total is not None
        and computed_sum is not None
        and reported_total != computed_sum
    )

    warnings = []
    if mismatch:
        warnings.append({
            "document_id": str(document_id),
            "page": pages[0]["page"] if pages else 1,
            "bbox": None,
            "text_anchor": "reported_total_vs_line_items",
            "kind": "invoice_total_mismatch",
            "needs_review": True,
            "reported_total": str(reported_total),
            "computed_sum": str(computed_sum),
            "message": "Reported total differs from the extracted line-item sum; no value was corrected.",
        })

    return {
        "vendor": vendor,
        "invoice_number": invoice_number,
        "date": date,
        "currency": currency,
        "line_items": [
            {**item, "qty": str(item["qty"]) if item["qty"] is not None else None,
             "unit_price": str(item["unit_price"]) if item["unit_price"] is not None else None,
             "amount": str(item["amount"]) if item["amount"] is not None else None}
            for item in line_items
        ],
        "reported_total": str(reported_total) if reported_total is not None else None,
        "computed_sum": str(computed_sum) if computed_sum is not None else None,
        "mismatch": mismatch,
        "warnings": warnings,
    }


def _first_match(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return (match.group(1) if match.lastindex else match.group(0)).strip()
    return None


def _aligned_invoice_table(words, document_id, page_number):
    """Recover borderless invoice rows from actual word positions, never guesses."""
    if not words:
        return None
    height = max(word['bbox'][3] for word in words)
    tolerance = .006 if height <= 1 else 3
    lines = []
    for word in sorted(words, key=lambda w: (w['bbox'][1], w['bbox'][0])):
        if not lines or abs(word['bbox'][1] - lines[-1][0]['bbox'][1]) > tolerance:
            lines.append([])
        lines[-1].append(word)
    for index, line in enumerate(lines):
        line.sort(key=lambda w: w['bbox'][0])
        labels = [re.sub(r'[^a-z]', '', w['text'].lower()) for w in line]
        def find(choices):
            return next((i for i, value in enumerate(labels) if value in choices), None)
        columns = [find({'description','item','particulars'}), find({'qty','quantity'}),
                   find({'unit','rate','price'}), find({'amount','total'})]
        if any(column is None for column in columns):
            continue
        starts = [line[column]['bbox'][0] for column in columns]
        if starts != sorted(starts):
            continue
        rows = []
        for candidate in lines[index+1:]:
            joined = ' '.join(w['text'] for w in candidate).casefold()
            if re.search(r'\b(subtotal|handling|amount due|grand total|total payable)\b', joined):
                break
            cells = [[],[],[],[]]
            for word in sorted(candidate,key=lambda w:w['bbox'][0]):
                column = max((i for i,start in enumerate(starts) if word['bbox'][0] >= start-tolerance), default=0)
                cells[column].append(word['text'])
            row = [' '.join(cell) for cell in cells]
            if row[0] and _parse_decimal(row[1]) is not None and _parse_decimal(row[3]) is not None:
                rows.append(row)
        if rows:
            return {'document_id':str(document_id),'page':page_number,'table_index':0,
                    'bbox':None,'headers':['Description','Qty','Unit price','Amount'],'rows':rows}
    return None


def _infer_vendor(text: str) -> dict | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    for line in lines[:10]:
        if re.search(r"(?i)\b(vendor|supplier|from|seller)\b", line):
            match = re.split(r"(?i)\b(?:vendor|supplier|from|seller)\b\s*[:\-]?\s*", line, maxsplit=1)
            if len(match) > 1 and match[1].strip():
                return {"value": match[1].strip(), "anchor": None}
    return None


def _parse_reported_total(text: str) -> Decimal | None:
    matches = re.findall(
        r"(?i)(?:grand\s*total|invoice\s*total|total\s*amount|amount\s*due|total)\s*[:\-]?\s*(?:(?:INR|USD|EUR|GBP|AUD)\s*)?[₹$€£]?\s*([+\-]?\d[\d,]*(?:\.\d+)?)",
        text,
    )
    if not matches:
        return None
    return _parse_decimal(matches[-1])


def _parse_decimal(value) -> Decimal | None:
    if value is None:
        return None
    cleaned = re.sub(r"[^\d,\.\-\+]", "", str(value)).replace(",", "")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _find_column(headers: list[str], names: tuple[str, ...]) -> int | None:
    for index, header in enumerate(headers):
        for name in names:
            if name in header:
                return index
    return None
