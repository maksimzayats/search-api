---
license: [LicenseRef-Project, CC-BY-4.0, Apache-2.0]
languages: [en, de, fr, pt, pl, it]
size:
  clients: 45
  households: 43
  documents: 230
  variants: 3
  pdf_pages: 179
sources:
  - Original fictional profiles, notes and rendered records
  - Elasticsearch v7.5.0 accounts.json
  - Sinabis GmbH 1M Synthetic PDF
  - Sinabis GmbH 1M Synthetic DOCX
---

# Advisor book

A fictional private-client book for testing search across people and their paperwork.
Load `clients.jsonl` once and **one complete corpus at a time**. Each JSONL row has a stable
`_id`. A document's `metadata.client_id` references the client register. The title stays
constant across parses. Use `text` as the document body. The ids, metadata and
[working inventory](../../../../tools/advisor_book/INVENTORY.md) are for bookkeeping only.

There are 30 authored European profiles and 15 identities adapted from Elasticsearch.
John Doe and Joanna Hartwell share household `h-023`. João and Inês share `h-025`. The two Küsters
belong to different households. Keep couples, their documents and all parses of a document
together when splitting. Reserve household `h-023` for dev under the TASK.md rule.
This release contains the corpus only. Query writing and independent relevance judgments
follow separately.

The 30 authored profiles use 15 personal addresses at public mail providers and 15
work addresses on fictional business domains, including the TASK.md address. All local
parts are invented. The mailboxes occur in the register and inventory. The short email
records contain message bodies only.

During the contact review we replaced the spouse’s placeholder name with Joanna Hartwell.
We edited the corresponding name and transfer references in both frozen OCR variants
of five PDFs without rerunning Vision. The February and September statements, investment
policy, bindery loan schedule and income voucher retain their original recognition errors.
We regenerated the clean extracts and updated the hashes for the revised files.

## Coverage

| File | Short records (L1) | Ordered extraction (L2) | Noisy extraction (L3) | Total |
|---|---:|---:|---:|---:|
| [clean](corpus/clean.jsonl) | 80 | 150 | 0 | 230 |
| [ocr_mild](corpus/ocr_mild.jsonl) | 80 | 53 | 97 | 230 |
| [ocr_bad](corpus/ocr_bad.jsonl) | 80 | 0 | 150 | 230 |

The level describes the parse in the row. Unchanged rows retain their original level and
`parse: clean`. Level 3 adds no new ids. All 80 notes are byte-identical across the
three files. The 53 Office files are byte-identical in clean and mild.

| Language | Short | Structured | Total |
|---|---:|---:|---:|
| English | 65 | 131 | 196 |
| German | 3 | 11 | 14 |
| French | 3 | 3 | 6 |
| Portuguese | 3 | 2 | 5 |
| Polish | 3 | 2 | 5 |
| Italian | 3 | 1 | 4 |

| Family | Contents |
|---|---|
| Typed notes | 21 meeting notes, 19 emails, 15 utility bills, 7 passports, 7 payslips, 3 driving licences, 2 council tax notices and one each of bank letter, mortgage statement, probate, will, reference note and sale receipt |
| PDF | 42 bank statements, 15 contents policies, 12 travel policies, 12 income tax vouchers, 10 loan schedules and 6 investment policy statements |
| DOCX | 10 tenancy agreements, 10 pension statements, 8 sales contracts, 8 interest certificates, 4 employment agreements, 2 references and 1 advisory termination |
| XLSX | 10 portfolio exports with settled positions, cash and totals |

John Doe and Jon O'Neill each have twelve statements for 2025. Each month carries the
previous closing balance and includes a distinguishing event. The ten loan tables cover
120 payments each. Those tables and the six investment policies run to five pages each.

## Rebuild from the checkout

Use Python 3.14, uv and Poppler (`pdftotext` on PATH). From the repository root run

```sh
uv run --locked --group dataset python -m tools.advisor_book
```

This renders all 150 files into the ignored `tools/advisor_book/build/`, extracts
clean text, simulates Office errors, verifies the PDF and frozen OCR hashes and rewrites
the register, all three corpora, inventory and manifest. The two committed OCR corpora and
manifest must be present for a non-OCR rebuild. No original archives, credentials, model
downloads or running API are needed. Build dependencies live in the separate `dataset`
group. Include that group when syncing a fresh environment for mypy on `tools`.

The build starts from the [reviewed text inputs](../../../../tools/advisor_book/inputs/).
The 18 private Sinabis ledgers were transcribed from layout extracts and reconciled to
the original closes. They include the Stuttgart statement from the OCR review.
The seven edited Word texts retain their clauses and tables. Source binaries are external.
[The manifest](sources/manifest.json) identifies each original by revision, URL, archive
member where applicable, SHA-256 and license, and each local rendition by id, filename and
SHA-256. To audit a source, extract the named member from the specified archive and hash
the uncompressed file. For Elasticsearch hash the full bulk file. The selected account
numbers map to clients 031 through 045 in order.

The PDF renderer uses ReportLab and the packaged Roboto font. Poppler reads the resulting
PDFs with `-layout`. Internal form feeds separate pages. Word extraction visits paragraphs
and tables in document order with python-docx. Excel extraction visits each sheet, header
and data row with openpyxl. The bad Office parse repeats column headers, reads down columns
and converts typed dates and recognized standalone table dates to Excel serial days.
Dates embedded in sentences stay literal. ZIP timestamps and Office core dates are frozen.

### Fresh scans on macOS

For a fresh OCR run also install Swift with the macOS SDK, Poppler's `pdftoppm` and
ImageMagick's `magick`. Start with an empty local build directory to bypass cached scans.
This command replaces the released OCR text and its hashes.

```sh
uv run --locked --group dataset python -m tools.advisor_book --ocr
```

Each page is rasterized twice in grayscale, rotated clockwise on white, optionally blurred,
then JPEG encoded once. ImageMagick uses seed 615. The supplied Swift helper runs Vision
in accurate mode with language correction, using de-DE or en-US. The first candidate from
each observation is kept in Vision order. Each scan uses a separate scratch path.

| Condition | dpi | Rotation | Blur sigma | JPEG quality |
|---|---:|---:|---:|---:|
| Mild | 150 | 0.45° | none | 85 |
| Bad | 100 | 2° | 0.4 px | 35 |

The release used macOS 27.2.1, Poppler 26.12.0 and ImageMagick 7.1.2-37. Reuse the
locked Python environment and matching system tools for byte comparisons. Vision results
can change with OS and hardware. The committed OCR text defines the dataset.

## Review and limits

A manual check sampled 20 authored documents with Python 3.14 `Random(615).sample` from
the clean rows with `metadata.source == "own"` in file order. It covered eleven short
records, four monthly statements, a sale agreement, a portfolio export, a travel
certificate, a loan schedule and an investment policy across all three parses. The review
led to separate spending histories for Bath and York, working-day collection dates,
a matching March electricity note and clearer terms for the proposed partnership.

* All people, financial amounts and scenarios are fictional. Treat the addresses and
  mailboxes as inert fixtures. Real providers and coincidentally matching domains may
  accept mail. Never contact these addresses.
* These are edited, re-typeset records. They preserve selected source facts and introduce
  new household context. They cannot measure fidelity to the publisher's exact layout.
  Language follows the body, so local names and dates often occur in English statements.
* English dominates. Template reuse is deliberate. Synthetic scans omit folds, shadows,
  handwriting and phone-camera perspective. Fourteen PDFs yielded identical mild and bad
  OCR text. Vision sometimes separates amounts from their labels, drops minus signs or
  changes accents. Check evidence in each variant before judging a miss.
* The notes use document categories from the GOV.UK and Wise checklists as inspiration.
  The records do not establish eligibility, tax treatment or legal validity.

See [source credits and changes](sources/ATTRIBUTION.md). `LicenseRef-Project` marks
original project material without granting a new license. The external portions retain
their respective terms.
