# Demo fixture inventory

## Provenance and handling

The files in `fixtures/` were unpacked from the supplied
`UBI_SDE_Dense_Demo_Fixtures_Candidate.zip` without renaming or editing their
contents. The three numbered client folders preserve the ZIP's client mapping.
The `04_OCR_And_Recovery` folder contains cross-client test inputs; it is not a
fourth client workspace. Treat all fixture files as read-only.

The ZIP README describes the examples as fictional/synthetic and says their
sample identifiers are not valid for payment, taxation, or registry lookup.

## Inventory

| Folder / client mapping | File | Type, size | Pages / dimensions | Text vs. image evidence | Purpose and notable checks |
|---|---|---:|---|---|---|
| `README.txt` / archive-level | `README.txt` | Text, 1,401 bytes | N/A | N/A | Explains synthetic-data provenance, the three client mappings, the 173-row register, handwritten/scanned cases, and exact-byte dedup expectations. |
| `01_Juniper_Transit` / Juniper Transit | `01_steel_tax_invoice.pdf` | PDF, 49,995 bytes | 2 pages | Native text operators; no image XObjects found | Multi-page steel tax invoice; invoice and line-item extraction, evidence anchors, and supplier retrieval. |
| `01_Juniper_Transit` / Juniper Transit | `02_timber_handwritten_scan.pdf` | PDF, 627,351 bytes | 2 pages | Image-backed pages plus text operators (mixed/scan; verify visible text with OCR) | Timber invoice with handwritten notes and an intentional reconciliation discrepancy; OCR, review flags, and mismatch handling. |
| `01_Juniper_Transit` / Juniper Transit | `03_safety_footwear_invoice.pdf` | PDF, 46,319 bytes | 1 page | Native text operators; no image XObjects found | Safety-footwear supplier invoice; supplier and invoice extraction. |
| `02_Meridian_Venue_Works` / Meridian Venue Works | `01_steel_distributor_invoice.pdf` | PDF, 49,797 bytes | 2 pages | Native text operators; no image XObjects found | Steel distributor invoice; distinguish seller from manufacturer and cite supplier bill. |
| `02_Meridian_Venue_Works` / Meridian Venue Works | `02_credit_note_with_original_reference.pdf` | PDF, 46,178 bytes | 1 page | Native text operators; no image XObjects found | Credit note referencing its original invoice; preserve negative amounts and reference. |
| `02_Meridian_Venue_Works` / Meridian Venue Works | `03_manufacturer_registration_scan.pdf` | PDF, 157,703 bytes | 1 page | Image-backed with text operators (mixed/scan; OCR/visual review required) | Scanned manufacturer registration; read registration evidence separately from the supplier invoice. |
| `02_Meridian_Venue_Works` / Meridian Venue Works | `04_GST_sectionwise_invoice_register.pdf` | PDF, 72,250 bytes | 7 pages | Native text operators; no image XObjects found | Dense GST-style register described by the archive README as containing 173 rows, multiple tax lines, credit/amendment sections, and cross-page structure. |
| `03_Cedar_Fulfilment` / Cedar Fulfilment | `01_cold_chain_service_notice.pdf` | PDF, 68,032 bytes | 2 pages | Native text operators; no image XObjects found | Service notice and incident details; compare its stated deadline with the agreement. |
| `03_Cedar_Fulfilment` / Cedar Fulfilment | `02_vendor_agreement_24_pages.pdf` | PDF, 110,043 bytes | 24 pages | Native text operators; no image XObjects found | Long agreement for clause-level retrieval, exact page citations, and a supported no-answer query. |
| `03_Cedar_Fulfilment` / Cedar Fulfilment | `03_mixed_packet_handwritten_receiving_log.pdf` | PDF, 253,202 bytes | 2 pages | Mixed: text operators and an image; archive README describes a digital cover and fully handwritten register | Mixed-format and handwritten receiving-log case; preserve page anchors and flag uncertain handwriting for review. |
| `04_OCR_And_Recovery` / cross-client test inputs | `01_text_invoice.pdf` | PDF, 2,167 bytes | 1 page | Native text operators; no image XObjects found | Small selectable-text invoice for baseline extraction. |
| `04_OCR_And_Recovery` / cross-client test inputs | `03_scanned_invoice.png` | PNG, 86,847 bytes | 1080 × 1400 px | Raster image; OCR required | Scanned invoice for image OCR, confidence, and row extraction. |
| `04_OCR_And_Recovery` / cross-client test inputs | `timber_invoice_handwritten_page.png` | PNG, 637,055 bytes | 1191 × 1684 px | Raster image; OCR required | Handwritten timber-invoice page; confidence and needs-review behavior. |
| `04_OCR_And_Recovery` / cross-client test inputs | `timber_invoice_handwritten_rotated.jpg` | JPEG, 306,953 bytes | 1684 × 1191 px | Raster image; OCR required; rotated orientation | Rotation/preprocessing and OCR comparison against the related timber example. |
| `04_OCR_And_Recovery` / cross-client test inputs | `corrupted_invoice_expected_failure.pdf` | PDF, 59 bytes | 0 parseable pages | No page objects or text operators detected; intentionally damaged | Must fail clearly at extraction, record the failure stage, and not block other jobs. |

## Inventory method and limits

- File sizes and relative paths were read from the archive and checked after
  unpacking. PDF page counts were counted from page dictionaries; content
  streams were decoded for ASCII85 and Flate filters to detect text operators.
  Image XObject presence and raster image dimensions were also inspected.
- These structural checks distinguish obvious native-text and image-backed
  inputs, but they do **not** prove that every glyph is readable, correctly
  ordered, or correctly associated with a row. In particular, text operators
  in an image-backed PDF do not establish that its visible text is selectable
  or accurate. Runtime extraction must still inspect page text and invoke OCR
  when the usable text layer is absent or insufficient.
- No OCR, invoice extraction, or retrieval result has been run or claimed in
  M0. Those are later implementation and evaluation milestones.
- Count: 16 files total (15 demo inputs plus this README), including 12 PDFs
  (11 structurally parseable PDFs totaling 45 pages and one intentionally
  damaged PDF) and 3 standalone raster images.
