# Benchmark spec: search for a wealth advisor

This spec tells a model how to write one **slice** of the benchmark: a small book of clients,
their documents, and the queries an advisor types, with the records each query must find.
Three different models each write one slice from this spec only. They do not read the code of
the search, so the data is not shaped by how the search works.

## The product

A wealth advisor has a book of clients. Each client has documents: onboarding and KYC files,
statements, tax papers, contracts, notes. The advisor types into one search box and gets one
list of clients and documents.

- A client has `first_name`, `last_name`, `email`, an optional free-text `description` (the
  advisor's notes about the person), and optional `social_links` (URLs).
- A document belongs to one client and has a `title` and a plain-text `content` (the text of
  the file, as a scanner or a PDF export gives it).
- The search must find clients by name, email, or description, and documents by what they
  are and what they say, also when the query uses other words than the document
  (`address proof` must find a utility bill).

## What to write

One JSON file with this shape:

```json
{
  "slice": "<your slice name>",
  "clients": {
    "c-anna-kowalska": {
      "first_name": "Anna", "last_name": "Kowalska", "email": "anna.kowalska@baltic-freight.pl",
      "description": "Owner of a logistics firm in Gdansk. Wants to retire at 55.",
      "social_links": ["https://www.linkedin.com/in/anna-kowalska-gdansk"]
    }
  },
  "documents": {
    "d-kowalska-gas-bill": {
      "owner": "c-anna-kowalska", "language": "pl",
      "title": "skan_0412.pdf", "content": "..."
    }
  },
  "queries": [
    {
      "id": "<slice>-q01", "type": "semantic", "q": "proof of address",
      "relevant": {"d-kowalska-gas-bill": 2},
      "note": "A recent gas bill with the home address is a standard address proof."
    }
  ]
}
```

### Clients: 10 to 12

- People an advisor in Europe really has: mixed nationalities, names with diacritics
  (`Müller`, `García`, `Łukasz`, `Søren`, `Nguyễn`), compound and hyphenated surnames, two
  clients who share a surname, two clients with similar first names, one married couple.
- Emails on realistic personal and company domains. Each email is unique. Do not use the
  top-level domains `.test`, `.example`, `.invalid`, `.local`.
- `description`: 0 to 3 sentences of advisor notes (job, family, goals, risk appetite,
  hobbies). Leave it out for 2 or 3 clients. `social_links`: 0 to 2 URLs (`https://...`).
- Limits: names 1 to 100 characters, description up to 2000.

### Documents: 28 to 34

- Every client has 1 to 5 documents.
- Cover what the client file of a wealth advisor holds. At least 14 different kinds, for
  example: passport or national ID, residence permit, driving licence, utility bill, bank
  statement, council tax bill, tenancy agreement, brokerage or custody statement, pension
  statement, tax return or tax assessment, payslip, employment contract, source-of-wealth
  declaration, sale contract of a company or a property, inheritance papers, will, trust
  deed, power of attorney, life or health insurance policy, mortgage offer, loan agreement,
  risk questionnaire, investment policy statement, meeting notes, email from the client,
  fee agreement, W-8BEN or CRS self-certification, PEP or sanctions screening result,
  dividend or coupon advice, payment confirmation.
- `content` is the realistic text of the file: letterheads, reference numbers, dates,
  addresses, amounts, table rows written as lines, small print. It reads like the real
  paper. **A document does not explain its own purpose**: a utility bill is a bill; it never
  says "this can serve as proof of address".
- Length: 300 to 6000 characters. At least 6 documents are longer than 2500 characters, and
  in at least 3 of them the fact that a query needs is in the second half.
- `title`: what the file is really called. About one third of the titles say nothing
  (`Scan 2026-11-03`, `IMG_2291.pdf`, `FW: as discussed`, `Dokument (3)`).
- Languages: 60 to 75 percent English. The rest in at least 3 other languages that these
  clients' papers really come in (for example German, Spanish, French, Polish, Italian,
  Portuguese, Dutch). Set `language` to the ISO 639-1 code.
- Several clients have the same kind of document (three utility bills, two passports), so a
  query for a kind of document has several right answers and a query that names the client
  has one.
- All people, companies, account numbers, and addresses are invented.

### Queries: 48 to 56

Write what an advisor really types: mostly 1 to 5 words, lower case, no punctuation, sometimes
a question or a pasted fragment. Write the query first, from the advisor's need. Do not design
a query to be easy or hard for one search technique. About one third of the queries share
their key words with the target, one third share some, one third share none.

Every query has one `type`. Minimum count per type in brackets:

| `type` | What it is | Example |
|---|---|---|
| `exact_name` (6) | Full name, exact surname, exact email, or email domain of a client | `anna kowalska`, `baltic-freight.pl` |
| `partial` (5) | A part of a name or an email: prefix, first name only, start of a surname | `kowal`, `anna k` |
| `typo` (6) | A misspelled name or word, a missing diacritic, another transliteration | `kowalsky`, `muller`, `utilty bill` |
| `semantic` (8) | The need in other words than the document uses | `proof of address`, `where does her money come from` |
| `multilingual` (5) | The query is in another language than the document that answers it | `Stromrechnung` for an English electricity bill, `tax return` for a German `Steuerbescheid` |
| `document_type` (6) | A kind of document, in the words a professional uses | `passport`, `w-8ben`, `tax assessment 2025` |
| `scoped` (5) | A client and a kind of document or a topic together | `kowalska passport`, `müller pension` |
| `ambiguous` (4) | A broad or unclear query with several reasonable answers | `statements`, `garcia` when two clients are called García |
| `negative` (6) | Nothing in this slice answers it. Half are nonsense (`xqzv blorf`), half are plausible but absent (`crypto wallet statement` when no client has one) | |

### Gold labels

`relevant` maps a client or document label to a grade. A record that is not listed has
grade 0. Judge from the advisor's view, not from which words match.

- **2**: the advisor wants this record for this query. Showing it near the top is right.
- **1**: related and acceptable to show, but not what the advisor came for.
- **0** (not listed): showing it is noise.

Rules:

- A query for a person (`exact_name`, `partial`, `typo` on a name) wants the **client
  record**: grade 2. A document of that client is grade 1 only if it is mainly about the
  person's identity (passport, ID card); other documents of that client are grade 0.
- A query for a document wants the **document**: grade 2. Do not list its owner as a
  separate client hit. (A document hit already shows its owner.)
- A `scoped` query wants only the documents of the named client: grade 2. The same kind of
  document of another client is grade 0. The named client record is grade 1.
- List **every** record of grade 1 or 2 in the slice, not only the one you thought of. Read
  the whole slice again for each query.
- A `negative` query has `"relevant": {}`.
- `note`: one sentence on why, for the reviewer.

### Checks before you deliver

- Labels are unique, lower case, kebab-case. Client labels start with `c-`, document labels
  with `d-`. Every `owner` and every key in `relevant` exists.
- Query ids are `<slice>-q01`, `<slice>-q02`, ... and unique.
- The counts and the minimum per type hold. The file is valid JSON in UTF-8.
