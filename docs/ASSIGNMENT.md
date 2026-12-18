# UBI SDE Take-Home Assignment

## Practice Desk: Document Intelligence for Accountants

**Time allowed:** 48 hours from when the assignment is shared  
**Submission:** Use the submission form linked in your invitation.  
**Company:** Unified Business Interface Private Limited

## The problem

It’s filing week. An accountant at a small practice needs to verify a supplier’s GSTIN from a scanned bill. At another firm, two colleagues are untangling a manufacturer from its distributor, while a client uploads another batch of invoices. A third accountant is looking for a deadline buried in an agreement, not the generic deadline on the first page. Their work shouldn’t stop just because new files are being processed.

Build Practice Desk, a self-serve SaaS for accounting practices. Independent accountants and firms can sign up, set up their practice, create client workspaces, and invite or assign people. Accountants should be able to review a client’s paperwork and ask evidence-backed questions without mixing up clients or firms. The supplied files are demo fixtures, not the only accepted inputs; firms must be able to onboard additional clients and vendors without code changes.

## Firms, users and client workspaces

- An accounting practice is a tenant: a firm and its members must be isolated from other firms. A solo accountant can create a one-person practice. A firm owner or admin can create client workspaces and assign accountants. Accountants can switch among assigned clients; client users, when granted access, can upload and chat only inside their own client workspace. Seeded memberships are fine for the demo. Signing up must not grant access to someone else’s firm.
- Support batches and up to 50 PDFs per client workspace, plus PNG and JPEG. Make the active firm and client clear in the UI. Enforce both boundaries on the server for files, status, extracted data, chat history, search, exports and citation links. Switching clients must not reuse the previous client’s chat context.

## Example questions

- Juniper Transit: Who supplied our steel stock, timber and safety shoes? What GSTIN is listed for the timber supplier?
- Meridian Venue Works: Who supplied our steel, who manufactured it, and what GSTIN belongs to the manufacturer? Cite the supplier’s bill and the manufacturer’s registration separately.
- Cedar Fulfilment: What is the claim deadline for a delayed temperature-controlled shipment? Does the service notice state a different deadline, or does the agreement supply it?

## 1. Extract the document without losing its structure

- Accept PDF, PNG and JPEG. Support the demo files, including a 24-page agreement. Do not assume every document follows a demo layout. Document your input limits and reject unsupported, oversized or unreadable files clearly.
- Produce a page-by-page transcription in reading order. Preserve meaningful column order and the relationship between table headers, rows and totals. Recognize legible text on scanned pages and mixed-format pages, including a readable handwritten annotation. If a region is ambiguous or illegible, flag it for review; do not guess.
- For invoices, return vendor, invoice number, date, currency, line items and total. Each line item should preserve description, quantity, unit price and amount when present. Keep missing values distinct from zero. Report any mismatch between the displayed total and the extracted rows rather than silently correcting it.
- Each extracted field, row or flagged region must point back to the source. Include a document ID and 1-based page number, plus a bounding box, highlighted crop or verifiable text anchor, as appropriate. Make the page transcription, structured data and warnings inspectable, and provide a JSON export or documented API response.
- Explain how you handle clean text, dense tables and difficult images differently, or why one pipeline is suitable for all three. If you use an external or resource-intensive step, make it clear when it is invoked and how failures are handled. The extraction and inference approach is your choice.

## 2. Process uploads in the background and recover cleanly

- Acknowledge a valid upload with a stable job or document ID without waiting for transcription or indexing. Show status: Queued, Processing, Ready, Failed, or clearly documented equivalents. Make it possible to tell whether the failure was in extraction or indexing.
- Keep previously indexed documents searchable while a new file is processing. A new document must become searchable when it is ready. Do not serve an incomplete index as a complete result.
- Uploading the same bytes again within a workspace must not create duplicate searchable records. A new file with the same filename must not be mistaken for the same document. Make a retry safe so it does not duplicate output, even if some work was already written.
- Handle a broken file or a failed processing step without blocking other jobs. Demonstrate one safe recovery path, such as retrying a failed step after a simulated transient error. Document persistence, retry limits, and what survives a restart. Do not rely on an infinite retry loop.

## Architecture for thousands of accountants

Design for thousands of accountants across independent firms. In your HLD, state assumptions for active users, document inflow and query traffic. Show what you would scale separately, how you would detect a growing backlog or slower queries, how you would bound OCR work so one busy firm does not starve others, and what happens when an OCR or model dependency is slow or unavailable. Explain storage, indexing and cost trade-offs. Deploy a working prototype; you do not need to provision production-scale infrastructure.

## 3. Search long documents and show the evidence

- Provide a chat interface for plain-language questions and retrieve ranked evidence only from Ready documents in the selected client workspace within the authorised accounting firm. Return an answer with the supporting passage, its parent section or surrounding context, and a navigable document and page citation. Support asking about one document or all ready documents in the workspace. Separate the bill-to party, seller, manufacturer and GST registrant. If the documents do not establish a relationship or GSTIN, say so rather than infer it.
- Your search must find a clause buried in the middle of a long agreement, even when an early section uses similar terms. Match at the level of a specific line or clause, then return enough surrounding context to explain it. Do not send the whole agreement as the context for every question.
- Where the supplied evidence does not support the answer, say “Not found in the indexed documents” or equivalent. If passages conflict or one amends the other, present the relevant citations and show why the distinction matters; do not hide the conflict.
- Reuse one repeatable piece of work on the search path, such as preparing a repeated query or assembling cited context. Show how you tell a reuse from a fresh computation. Explain how reuse is scoped to the firm and client workspace, the cache key, size or lifetime limit, and when an index update, changed filter or model change must invalidate or bypass it. Do not return stale evidence after a document becomes searchable.
- Give the reviewer a simple way to open the original evidence. A clean, functional interface is enough: upload, job status, inspect extraction, search and view cited evidence.

## What to demonstrate

Use the accompanying demo fixtures ZIP as a starting point. It contains multi-page invoices and a credit note, a GST registration and a 173-row register PDF, a service notice, a 24-page agreement, synthetic handwritten scans, and a damaged PDF. The demo files are not the only accepted inputs. You can bring additional invoices, bills, notices or agreements to exercise your solution on different layouts. Use synthetic or publicly shareable files, or properly redacted samples you have permission to share. The ZIP’s folders show which examples belong to each fictional client.

1. Upload a selectable-text invoice and a scanned invoice. Show structured rows, the reported total, and how a handwritten or ambiguous note is represented.
2. Ask the long agreement an evidence question whose answer is not in the opening pages. Show the exact clause and its source page. Also show one query you correctly leave unanswered.
3. Start one upload while querying a document that’s already indexed. Show the new document becoming searchable after processing, a duplicate upload resulting in no duplicate search hit, and a bad file failing without disrupting the other work.
4. Include a short evaluation with at least six repeatable checks across extraction, retrieval and recovery. For each, show the input, expected result, observed result and a brief note on any failure. Include one limitation you would address next. Include a repeat-query reuse check and explain how outdated results are avoided. Automated tests are encouraged, especially for deduplication, status transitions and output validation.
5. Set up two independent firms and at least two client workspaces in one firm. Use separate sessions to ask the steel question in the Juniper and Meridian workspaces, and show why the answers differ. Confirm that a client link is denied both to an unassigned member of the same firm and to a member of another firm. Show that one firm can query ready documents while another firm’s upload is processing.

## Submit these items

| Deliverable | What we need |
|---|---|
| Live demo link | A working URL reviewers can open without installing anything or requesting access. If a demo login is required, include temporary test credentials in the private submission form. A video alone is not a deployed demo. |
| Public GitHub repository | Private repositories are not accepted. Include the full source code, dependency setup, a configuration example without secrets, README, API or output contract, test instructions, and commands to run locally. Submit the public repository URL and exact commit SHA or release tag. |
| HLD | Create a top-level `HLD/` folder in the same GitHub repository. Put all high-level design documents and diagrams there. Include a system diagram for upload, processing, indexing and chat, with firm and client boundaries. Include the production-scale assumptions, backlog and query signals, capacity plan, shared-resource limits and cost trade-offs described above. |
| LLD | Create a top-level `LLD/` folder in the same GitHub repository. Put all low-level design documents and diagrams there, including API contracts, the data model, access checks, job states, retry and deduplication rules, citation mapping, and an upload-to-search sequence diagram. |
| Evidence and evaluation | Your repeatable checks and a brief implementation note explaining extraction, search and failure-handling decisions. If anything is incomplete, state what works and how a reviewer can reproduce it. |

Keep the live demo and repository available for review after submission. Free-tier hosting is fine. A free notebook environment can be useful for experiments; the submitted demo should be independently usable. Choose your own languages, frameworks, extraction pipeline, storage and models. No paid account or GPU is required. Billing and subscriptions are out of scope. Do not commit credentials or expose personal or confidential data in the repository, demo or logs. Redact private information before uploading any sample you have permission to use.

## How we’ll evaluate it

| Area | Weight |
|---|---:|
| Extraction accuracy, table structure and traceable evidence | 20% |
| Background processing, reliability and scale design | 25% |
| Multi-tenant full-stack workflows and access control | 20% |
| Retrieval quality, citations and honest no-answer behavior | 15% |
| Deployment, repeatable tests and clarity of HLD/LLD | 20% |

**Cross-firm isolation and client-level access control are required.**

We value a small end-to-end system that works on unfamiliar files more than a polished interface with hard-coded outputs. Treat uploaded content as data, keep secrets server-side, and disclose any tools or APIs you relied on in the README. You should be able to explain and modify the implementation in a follow-up interview.
