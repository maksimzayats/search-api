---
license: [LicenseRef-Project, CC-BY-4.0, Apache-2.0]
languages: [en, de, fr, pt, pl, it]
size:
  clients: 45
  households: 43
  documents: 230
  variants: 3
  pdf_pages: 179
  queries: 235
sources:
  - Original fictional profiles, notes and rendered records
  - Elasticsearch v7.5.0 accounts.json
  - Sinabis GmbH 1M Synthetic PDF
  - Sinabis GmbH 1M Synthetic DOCX
---

# Advisor book

A fictional private-client book for testing search across people and their paperwork:
45 clients, 230 documents, 235 queries, in three parses (clean, mild OCR, bad OCR).

👉 Run it (about 21 min for all three parses):

```sh
uv run pytest -m eval -s -q tests/evals/test_advisor_book.py
```

| Fact | Value |
|---|---|
| Clients / households | 45 / 43 |
| Documents per parse | 230 (80 short records, 150 long files) |
| Parses | [clean](corpus/clean.jsonl), [ocr_mild](corpus/ocr_mild.jsonl), [ocr_bad](corpus/ocr_bad.jsonl) |
| Queries | 235: 120 dev, 115 test ([queries.jsonl](queries.jsonl)) |
| Judgments | frozen at `17c8bbb`: [dev](qrels/dev.tsv) (112 positives, 8 negatives), [test](qrels/test.tsv) (108 positives, 7 negatives) |
| Languages | English 196, German 14, French 6, Portuguese 5, Polish 5, Italian 4 |

## 📥 How to load it

1. Load `clients.jsonl` once.
2. Load **one complete corpus at a time**. A document's `metadata.client_id` references the client register.
3. Use `text` as the document body. The title stays constant across parses.
4. When splitting, keep couples, their documents and all parses of a document together.

<details>
<summary>Clients, households and email addresses</summary>

Each JSONL row has a stable `_id`. The ids, metadata and
[working inventory](../../../../tools/advisor_book/INVENTORY.md) are for bookkeeping only.

There are 30 authored European profiles and 15 identities adapted from Elasticsearch.
John Doe and Joanna Hartwell share household `h-023`. João and Inês share `h-025`. The two Küsters
belong to different households. Reserve household `h-023` for dev under the TASK.md rule.
The [queries](queries.jsonl) and [final labels](#-labelling) apply to all three parses.

The 30 authored profiles use 15 personal addresses at public mail providers and 15
work addresses on fictional business domains, including the TASK.md address. All local
parts are invented. The mailboxes occur in the register and inventory. The short email
records contain message bodies only.

During the contact review we replaced the spouse's placeholder name with Joanna Hartwell.
We edited the corresponding name and transfer references in both frozen OCR variants
of five PDFs without rerunning Vision. The February and September statements, investment
policy, bindery loan schedule and income voucher retain their original recognition errors.
We regenerated the clean extracts and updated the hashes for the revised files.

</details>

## 📚 Coverage

Level 1 = short records, level 2 = ordered extraction of long files, level 3 = noisy extraction.
All 80 notes are byte-identical across the three files.

<details>
<summary>Coverage tables: parses, languages and document families</summary>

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

The level describes the parse in the row. Unchanged rows retain their original level and
`parse: clean`. Level 3 adds no new ids. The 53 Office files are byte-identical in clean and mild.

John Doe and Jon O'Neill each have twelve statements for 2025. Each month carries the
previous closing balance and includes a distinguishing event. The ten loan tables cover
120 payments each. Those tables and the six investment policies run to five pages each.

</details>

## 🔎 Queries

[queries.jsonl](queries.jsonl) holds 235 queries, written like a busy advisor types: short,
mostly lower case, with typos and missing accents where they are natural.

- The first two are the TASK.md examples; one negative is the README example. All three are dev only.
- 15 query types, from `exact_name` to `negative` (nothing in the book answers it).

<details>
<summary>Who wrote the queries, and the 15 types</summary>

Claude Fable 5.2 (`claude-fable-5-2`) wrote them on 13 December 2026 after reading the register
and the whole clean corpus, without reading the search code and without running a search. No
query copies a run of four words from a document, except two fund names. `description` queries
repeat two or three words of the client note on purpose.

| Type | Level 1 | Level 2 | What it asks for |
|---|---:|---:|---|
| `exact_name` | 11 | | Full name, full email, swapped word order |
| `partial` | 12 | | First name only, start of a surname |
| `typo` | 13 | | Misspelled or accent-free name, misspelled word |
| `email_domain` | 12 | | Company domain or company name, one shared mail provider |
| `description` | 12 | | A fact from the advisor's note on the client ("electrician") |
| `semantic` | 14 | 16 | The need in other words than the record uses |
| `multilingual` | 13 | 14 | Query in another language than the record |
| `document_type` | 11 | 5 | A kind of document |
| `scoped` | 11 | 6 | A client and a kind of document |
| `ambiguous` | 11 | | One or two words with several fair answers |
| `identifier` | | 16 | A policy number, account ending, reference or amount |
| `near_duplicate` | | 16 | The right one among look-alikes: a month of twelve, one of eight sale agreements |
| `long` | | 15 | A fact on a late page of a long document |
| `table` | | 12 | A row or cell: a holding, a zero payment, a count |
| `negative` | 15 | | Nothing in the book answers it (`expect_empty`) |
| Total | 135 | 100 | |

Level 1 is what a reviewer tries first in Swagger: clients and short notes. Level 2 needs
the long structured documents. The level describes the need, so a level 1 query can still
have long documents among its labels (`address proof` lists every bank statement at grade 1).
`description`, `identifier` and `table` are finer names for groups the task brief asked for.
`family` joins queries with the same information need, such as a name and its typo.
`metadata.note` states the need without naming records. The split was
assigned after adjudication. The two TASK.md queries and the README negative have
`dev_only: true`.

</details>

## 🏷 Labelling

Three models judged relevance. Grade 2 = what the advisor came for, grade 1 = related, unlisted = noise.

1. Claude Fable 5.2 wrote the queries and graded the clean book.
2. GPT-6.3 Astra [graded](annotations/labels-by-astra.jsonl) the [candidate pool](annotations/pool.jsonl)
   blind to the writer's grades, query notes, ranks and summaries.
3. They agreed on **3,805 of 4,102 pairs (92.8%, unweighted Cohen's κ = 0.83)**, including 2,927 shared zeros.
4. Gemini 4 Neon judged the [297 disputes](annotations/disputed.jsonl): it sided with Fable on 191,
   Astra on 99 and neither on 7.
5. The [final labels](annotations/final.jsonl) hold 644 wanted (grade 2) and 455 related (grade 1)
   records, counted across queries.

<details>
<summary>How disputes and missing pairs were handled</summary>

We counted a record omitted by Fable as 0. We kept the agreed grades and used
[Neon's grade and reason](annotations/adjudication-by-neon.jsonl) for each dispute.
The [audit](annotations/adjudication-summary.json) shows all three grades. Unlisted pairs
score 0, including pairs outside the pool. We froze [dev](qrels/dev.tsv) (112 positives,
8 negatives) and [test](qrels/test.tsv) (108 positives, 7 negatives) at `17c8bbb`.

</details>

<a id="the-writers-labels"></a>

<details>
<summary>The writer's six labelling rules</summary>

[annotations/generator.jsonl](annotations/generator.jsonl) has one line per query with the
writer's grades and the reason. Grade 2 is what the advisor came for, grade 1 is a fair
related result, and an unlisted record is noise. The labels were made against the clean
text and follow the [synthetic v1 rules](../synthetic_v1/SPEC.md) with these additions.

1. A record gets grade 2 only if its own text answers the query. A record that needs the
   owner's profile to make sense gets at most grade 1.
2. A person query wants the client record. That client's passport or driving licence gets
   grade 1, and so does the spouse in the same household. Other documents are unlisted.
3. A company or email domain query wants the client. Documents that show the company, such
   as a statement with its salary credit, get grade 1.
4. A query for a kind of document wants every document of that kind. A close sibling gets
   grade 1 (a water bill for `gas bill`, the probate note for a will).
5. A query that singles out one document by client, month, destination or event leaves the
   other documents of that kind unlisted. The exception is a monthly statement asked for by
   client and month: the other months of the same account are near misses and get grade 1.
6. A negative is something an advisor could ask but nobody in the book has. A name close to
   a real client is not a negative. The real client is labelled.

</details>

<details>
<summary>Six clarifications for future labellers</summary>

Apply these clarifications to the [blind instructions](annotations/blind-input.md).

1. **Client plus document.** Give the owner's profile 0 for a name match alone.
   Only credit the profile if it answers the request itself.
2. **Address or income proof.** Give grade 2 to dedicated evidence such as a utility
   bill for address or a payslip for income. A signed residential tenancy also gets 2 for
   address. Give supporting evidence 1, such as a bank statement showing the address
   or salary, a licence showing the address or a contract stating pay. An incidental
   address on travel insurance gets 0.
3. **Street or location.** A record about the property gets 2. A postal header alone
   gets 1 when it places the client there.
4. **One-word queries.** For a bare first name, give the exact client 2 and a near
   name 1 (`jon` finds Jon and Jonas). For broad topics, give misleading word matches
   0. An investment policy statement is outside the scope of `statements`.
5. **Correspondence.** When the query asks for a document kind, give a note or email
   discussing that document 1. Reserve 2 for the document itself.
6. **Near misses.** Follow [the writer’s fifth rule](#the-writers-labels). Give other
   look-alikes 0 for a specific request. For a client and month, give other months of
   the same account 1. Also give 1 to the adjacent statement when its closing balance
   equals the requested opening balance.

</details>

<details>
<summary>Rebuild the pool for blind review</summary>

[Blind instructions](annotations/blind-input.md) accompany [the pool](annotations/pool.jsonl).
Each row contains only a query ID, text and sorted candidate IDs. The candidates combine
all IDs in the writer's judgments with the first ten API hits from each of clean and
bad OCR. For `exact_name`, `partial`, `typo`, `email_domain` and `description`, include
all clients too. Search uses the default pipeline and the recorded summaries. Identical
document titles and text share one Claude recording across variants.

1. Start Docker.
2. Write unscored observations to `tests/evals/runs/local/advisor_book/`:

   ```sh
   uv run pytest -m eval -s -q tests/evals/collect_advisor_book.py
   ```

3. Write the pool and report sizes, search hits absent from the writer's labels and the
   subset supplied only by search:

   ```sh
   uv run python -m tools.advisor_book.pool "$(git rev-parse HEAD)"
   ```

</details>

<details>
<summary>Reproduce the split after adjudication</summary>

Use a scratch directory:

```sh
uv run python -m tools.advisor_book.split tests/evals/datasets/advisor_book/annotations/final.jsonl --output /tmp/advisor-trial
```

When all grade 2 records belong to one household, that household determines the split.
Families follow their first such query and link any other households they touch through
single-household queries. A dev reservation applies to the whole group. The script orders
household groups by SHA-256, halves the list and swaps groups to balance query counts.
It places the remaining families, including negatives, by the type of their first query,
balancing each type in family hash order after reserved and shared families.
Only grades 1 and 2 appear in the TSVs.

</details>

## 🛠 Rebuild from the checkout

1. Install Python 3.14, uv and Poppler (`pdftotext` on PATH).
2. From the repository root, run:

   ```sh
   uv run --locked --group dataset python -m tools.advisor_book
   ```

No original archives, credentials, model downloads or running API are needed.

<details>
<summary>What the build does and where the sources come from</summary>

This renders all 150 files into the ignored `tools/advisor_book/build/`, extracts
clean text, simulates Office errors, verifies the PDF and frozen OCR hashes and rewrites
the register, all three corpora, inventory and manifest. The two committed OCR corpora and
manifest must be present for a non-OCR rebuild. No original archives, credentials, model
downloads or running API are needed. Build dependencies live in the separate `dataset`
group. Use that group for full type checking of the optional document libraries.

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

</details>

<details>
<summary>Fresh scans on macOS (replaces the released OCR text)</summary>

1. Also install Swift with the macOS SDK, Poppler's `pdftoppm` and ImageMagick's `magick`.
2. Start with an empty local build directory to bypass cached scans.
3. Run:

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

</details>

## ⚠️ Review and limits

- All people, amounts and scenarios are fictional. Never contact the addresses or mailboxes.
- English dominates (196 of 230 documents).
- Synthetic scans omit folds, shadows, handwriting and phone-camera perspective.

<details>
<summary>The manual review and all limits</summary>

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

</details>

See [source credits and changes](sources/ATTRIBUTION.md). `LicenseRef-Project` marks
original project material without granting a new license. The external portions retain
their respective terms.
