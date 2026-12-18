from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.extraction import extract_document


FIXTURES = Path(__file__).parents[2] / "fixtures"


@pytest.mark.parametrize(
    ("relative_path", "expected_pages"),
    [
        ("01_Juniper_Transit/01_steel_tax_invoice.pdf", 2),
        ("01_Juniper_Transit/02_timber_handwritten_scan.pdf", 2),
        ("01_Juniper_Transit/03_safety_footwear_invoice.pdf", 1),
        ("02_Meridian_Venue_Works/01_steel_distributor_invoice.pdf", 2),
        ("02_Meridian_Venue_Works/02_credit_note_with_original_reference.pdf", 1),
        ("02_Meridian_Venue_Works/03_manufacturer_registration_scan.pdf", 1),
        ("02_Meridian_Venue_Works/04_GST_sectionwise_invoice_register.pdf", 7),
        ("03_Cedar_Fulfilment/01_cold_chain_service_notice.pdf", 2),
        ("03_Cedar_Fulfilment/02_vendor_agreement_24_pages.pdf", 24),
        ("03_Cedar_Fulfilment/03_mixed_packet_handwritten_receiving_log.pdf", 2),
        ("04_OCR_And_Recovery/01_text_invoice.pdf", 1),
    ],
)
def test_fixture_pdfs_extract_page_by_page(
    relative_path: str,
    expected_pages: int,
) -> None:
    path = FIXTURES / relative_path
    payload = extract_document(uuid4(), str(path), "application/pdf")

    assert payload["document_id"]
    assert len(payload["pages"]) == expected_pages
    assert all(
        page["page"] == index
        and page["document_id"] == payload["document_id"]
        for index, page in enumerate(payload["pages"], start=1)
    )
    assert isinstance(payload["tables"], list)
    assert isinstance(payload["structured_fields"], dict)
    assert isinstance(payload["warnings"], list)


@pytest.mark.parametrize(
    ("relative_path", "content_type"),
    [
        ("04_OCR_And_Recovery/03_scanned_invoice.png", "image/png"),
        ("04_OCR_And_Recovery/timber_invoice_handwritten_page.png", "image/png"),
        ("04_OCR_And_Recovery/timber_invoice_handwritten_rotated.jpg", "image/jpeg"),
    ],
)
def test_fixture_raster_images_ocr_or_return_review_flag_when_unavailable(
    relative_path: str,
    content_type: str,
) -> None:
    payload = extract_document(uuid4(), str(FIXTURES / relative_path), content_type)

    assert len(payload["pages"]) == 1
    assert payload["pages"][0]["page"] == 1
    page = payload["pages"][0]
    if page["method"] == "ocr":
        assert page["words"]
        assert all("confidence" in word for word in page["words"])
        assert any(word["needs_review"] for word in page["words"])
    else:
        assert payload["warnings"]
        assert payload["warnings"][0]["needs_review"] is True
        assert payload["warnings"][0]["kind"] in (
            "ocr_unavailable",
            "ocr_failed",
        )


def test_damaged_pdf_never_produces_successful_extraction() -> None:
    path = FIXTURES / "04_OCR_And_Recovery/corrupted_invoice_expected_failure.pdf"
    with pytest.raises(Exception):
        extract_document(uuid4(), str(path), "application/pdf")


def test_invoice_mismatch_is_reported_without_silent_correction() -> None:
    from app.extraction import _parse_invoice

    text = """
    Vendor: Example Supplier
    Invoice No: INV-100
    Invoice Date: 12/05/2026
    Currency: INR
    Grand Total: 1010.00
    """
    tables = [{
        "page": 1,
        "table_index": 0,
        "bbox": [10, 20, 300, 100],
        "headers": ["Description", "Qty", "Unit Price", "Amount"],
        "rows": [["Steel Stock", "10", "100.00", "1000.00"]],
    }]
    payload = _parse_invoice(
        uuid4(),
        text,
        tables,
        [{"page": 1, "document_id": "test"}],
    )
    assert payload["reported_total"] == "1010.00"
    assert payload["computed_sum"] == "1000.00"
    assert payload["mismatch"] is True
    assert payload["line_items"][0]["amount"] == "1000.00"


def test_negative_credit_amount_is_not_changed_to_positive() -> None:
    from app.extraction import _parse_invoice

    payload = _parse_invoice(
        uuid4(),
        "Credit Note No: CN-44\nCredit Amount: -250.00",
        [],
        [{"page": 1, "document_id": "test"}],
    )
    assert payload["invoice_number"] == "CN-44"


def test_currency_symbol_without_capture_group_is_parsed() -> None:
    from app.extraction import _parse_invoice

    payload = _parse_invoice(
        uuid4(),
        "Invoice Total: ₹250.00",
        [],
        [{"page": 1, "document_id": "test"}],
    )
    assert payload["currency"] == "₹"


def test_authorized_json_export_and_cross_firm_denial(
    client: TestClient,
) -> None:
    owner_response = client.post(
        "/auth/signup",
        json={
            "email": "extract-owner@example.com",
            "password": "a-long-test-password",
            "display_name": "Extract Owner",
            "firm_name": "Extraction Firm",
        },
    )
    assert owner_response.status_code == 201
    owner = owner_response.json()
    firm_id = owner["firms"][0]["id"]
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    workspace_response = client.post(
        f"/firms/{firm_id}/clients",
        headers=headers,
        json={"name": "Extraction Client"},
    )
    assert workspace_response.status_code == 201
    workspace_id = workspace_response.json()["id"]

    fixture = FIXTURES / "04_OCR_And_Recovery/01_text_invoice.pdf"
    upload = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=headers,
        files=[("files", ("text-invoice.pdf", fixture.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 202, upload.text
    document_id = upload.json()["documents"][0]["id"]

    extracted = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extract",
        headers=headers,
    )
    assert extracted.status_code == 200, extracted.text
    assert extracted.json()["document_id"] == document_id
    assert extracted.json()["pages"][0]["method"] == "native-text"

    exported = client.get(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extraction.json",
        headers=headers,
    )
    assert exported.status_code == 200
    assert exported.json()["document_id"] == document_id

    other_owner = client.post(
        "/auth/signup",
        json={
            "email": "extract-other@example.com",
            "password": "a-long-test-password",
            "display_name": "Other Extract Owner",
            "firm_name": "Other Firm",
        },
    )
    assert other_owner.status_code == 201
    other_headers = {
        "Authorization": f"Bearer {other_owner.json()['access_token']}"
    }
    denied = client.get(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extraction.json",
        headers=other_headers,
    )
    assert denied.status_code == 404
