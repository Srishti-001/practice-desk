from pathlib import Path
from uuid import uuid4
from app.extraction import extract_document

def test_actual_borderless_invoice_rows_and_currency_prefixed_total():
    path = Path(__file__).parents[2] / 'fixtures/04_OCR_And_Recovery/01_text_invoice.pdf'
    payload = extract_document(uuid4(), str(path), 'application/pdf')
    fields = payload['structured_fields']
    assert [row['description'] for row in fields['line_items']] == ['Dock labels', 'Cable trays', 'Safety tags']
    assert [row['amount'] for row in fields['line_items']] == ['3720.00','5950.00','1920.00']
    assert fields['reported_total'] == '11890.00'
    assert fields['computed_sum'] == '11590.00'
    assert fields['mismatch'] is True  # Handling is separate; preserve values.
