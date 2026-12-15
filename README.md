# Search API

A REST API that lets a wealth advisor search clients and their documents. It finds clients
by name, email or description, with typos allowed, and documents by their words or meaning.
The task is in [TASK.md](TASK.md).

**Next:** Run it in about 5 minutes: follow [Quick start](#quick-start) below.

- Live demo with about 300 fictional clients: <https://search.zayats.ai>, and its Swagger UI at
  <https://search.zayats.ai/docs>. Sign-in required; the login comes with the submission.
- How search works and how well: [SOLUTION.md](SOLUTION.md)
- The story of how it was built and measured: [docs/research](docs/research/index.md)

## Quick start

You need Docker Compose 2.24+ and Docker Engine 25+, and an Anthropic API key for document
summaries.

1. Copy the settings file:

   ```sh
   cp -n .env.example .env
   ```

2. In `.env`, uncomment `ANTHROPIC_API_KEY` and set it to your key.
3. Start Postgres, the migrations and the API (first start: a few minutes, it downloads about 1.1 GB of models):

   ```sh
   docker compose up --build --wait
   ```

4. Open Swagger UI: <http://127.0.0.1:8000/docs>. Every field has a description and an example.
5. Try the two task examples: [step by step below](#try-the-two-task-examples).
6. Stop it when done (data and models stay in Docker volumes):

   ```sh
   docker compose down
   ```

**Note:** Without a key the API still runs, but documents get no summary. Meaning-based search is
weaker, and `address proof` can miss the utility bill. If you add a key later, run
`docker compose up --wait` and upload the document again.

<details>
<summary>Why these Docker versions, and how to watch startup</summary>

- Compose 2.24+ supports the [optional `env_file`](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).
- Engine 25+ supports the [health check's `start_interval`](https://docs.docker.com/reference/dockerfile/#healthcheck).
- `--wait` returns when the API is ready. Later starts reuse the cached models.
- To watch startup, run `docker compose logs -f api` in another terminal.
- At upload, the API sends the document title and text to Claude Haiku. Searches run locally.

</details>

## Try the two task examples

1. Create a client:

   ```sh
   curl -si -X POST http://127.0.0.1:8000/clients -H 'content-type: application/json' \
     -d '{"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}'
   ```

2. Add a document to that client. Use the id from step 1:

   ```sh
   curl -s -X POST 'http://127.0.0.1:8000/clients/<client id>/documents' \
     -H 'content-type: application/json' \
     -d '{"title": "Scan 2026-11-03", "content": "Attached is the latest utility bill from Iberdrola for the flat at Calle de Serrano 41, Madrid. Electricity for October 2026, 96.15 EUR."}'
   ```

   Check that the response has a non-null `summary` that calls the bill proof of address.
3. Search:

   ```sh
   curl -s 'http://127.0.0.1:8000/search?q=NevisWealth'
   curl -s 'http://127.0.0.1:8000/search?q=address%20proof'
   curl -s 'http://127.0.0.1:8000/search?q=xyzzy%20qwerty'
   ```

**Expected:** `NevisWealth` finds John Doe through his email, `address proof` finds the bill,
and `xyzzy qwerty` returns `[]`.

<details>
<summary>Example responses from one live run (abbreviated)</summary>

Summary wording and document scores can vary between uploads.

```sh
# 1. Create a client.
# HTTP/1.1 201 Created
# location: /clients/413dc259-46e3-43a9-bff0-53f839144d65
# {"id": "413dc259-...", "first_name": "John", "last_name": "Doe",
#  "email": "john.doe@neviswealth.com", "social_links": []}

# 2. Add a document.
# {"id": "...", "client_id": "...", "title": "Scan 2026-11-03", "content": "...",
#  "summary": "This is an electricity bill from Iberdrola for the flat at Calle de Serrano 41,
#              Madrid, covering October 2026 with a charge of 96.15 EUR. The advisor can use it
#              as proof of the client's residential address and as evidence of recent utility payments.",
#  "created_at": "2026-12-14T19:03:11.603404Z"}

# 3. Search.
# q=NevisWealth
# [{"type": "client", "score": 1.0, "matched_by": ["trigram"], "matched_field": "email",
#   "client": {"id": "...", "first_name": "John", "last_name": "Doe",
#              "email": "john.doe@neviswealth.com"},
#   "document": null}]
#
# q=address proof
# [{"type": "document", "score": 0.33960956872605946, "matched_by": ["full_text", "vector"],
#   "matched_field": null,
#   "client": {...the owner of the document...},
#   "document": {"id": "...", "title": "Scan 2026-11-03", "created_at": "...", "summary": "...",
#                "snippet": "Attached is the latest utility bill from Iberdrola ..."}}]
#
# q=xyzzy qwerty
# []
```

- `NevisWealth` matches the email `john.doe@neviswealth.com` locally.
- `address proof` finds the bill through the summary Claude Haiku writes at upload.
  The bill itself never mentions proof of address.

</details>

## API

| Method and path | What it does | Status codes |
|---|---|---|
| `POST /clients` | Create a client | 201 with `Location`, 409 email already used (any letter case), 422 |
| `GET /clients/{id}` | Read a client | 200, 404 |
| `POST /clients/{id}/documents` | Add a document. If a key is set, Claude writes its `summary` | 201 with `Location`, 404 client, 422 |
| `GET /clients/{id}/documents/{document_id}` | Read a document with its summary | 200, 404 |
| `GET /search?q=...&limit=10` | Search clients and documents | 200, 422 |

`GET /search` returns one JSON array, best match first, at most `limit` hits (1 to 50).

<details>
<summary>Search hit fields and what 422 means</summary>

| Field | Meaning |
|---|---|
| `type` | `client` or `document` |
| `score` | Relevance from 0 to 1. Clients and documents use different scores, so compare scores within one type |
| `matched_by` | The retrievers that found the hit: `trigram`, `full_text`, `vector` |
| `matched_field` | For clients: `name`, `email`, or `description`. Null for documents |
| `client` | The matched client, or the owner of the matched document |
| `document` | `id`, `title`, `created_at`, `summary`, and a `snippet` of the best part. Null for clients |

422 means the request does not match the schema: for example a bad email, an empty or blank
`q`, blank document content, or a malformed ID. The request and response bodies of `/clients`
and `/clients/{id}/documents` are the ones from TASK.md; the document response adds `summary`.

</details>

## How it works

Stack: Python 3.14, FastAPI, PostgreSQL 18 with pgvector, pg_trgm and unaccent, local models
through fastembed (CPU), and Claude Haiku through the Anthropic API for document summaries.

1. **Upload:** Claude Haiku writes a one or two sentence summary; the text is chunked and embedded locally.
2. **Clean the query:** Unicode NFKC; emoji, `!` and double quotes removed.
3. **Find clients:** trigram similarity on name, email and description.
4. **Find documents:** BM25 over title, summary, body and owner profile, plus vector search; rank fusion.
5. **Rerank and merge:** a local cross-encoder scores up to 15 documents, weak hits are cut, clients and documents merge.

<details>
<summary>Adding a document, in detail</summary>

The API splits the text into chunks of about 1200 characters, at paragraph and sentence borders,
with a small overlap. It asks Claude (`claude-haiku-5-5`) for one or two sentences: what the
document is and what an advisor can use it for, for example "usable as proof of address". Then
it embeds "title + summary + chunk" for every chunk with the local model
[multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT) and stores
the document and its chunks in Postgres. E5 uses the prefix `passage: ` for chunks and `query: `
for searches in every language.

</details>

<details>
<summary>Searching, in detail</summary>

First the query is cleaned: Unicode NFKC, and emoji, exclamation marks and double quotes are
removed, because they lowered the reranker score of the right document (`address proof!!!`
dropped from 0.23 to 0.03, and one emoji removed the hit). Case, accents, emails and other
punctuation stay.

1. **Clients:** pg_trgm `word_similarity` between the query and the name, the email, and the
   description. The best field wins. `NevisWealth` matches `john.doe@neviswealth.com` at 1.0,
   and the typo `NevisWelth` at 0.64. Clients under 0.5 are left out. Accents are ignored:
   `jurgen bottcher` finds Jürgen Böttcher. Equal scores have a fixed order: a match in the
   name comes first, then a match in the email, then the lower ID. A single adjacent letter
   swap in a given name of four or more letters scores at least 0.8 with an exact surname.
2. **Document retrieval.** Postgres ranks chunks using BM25 over the title, summary, body
   and owner profile. Title occurrences count twice, owner notes count a quarter and other
   fields count once. Rare terms get more weight. The length estimate counts distinct body
   lexemes. Migration `0005` stores that count on each chunk, including existing rows.
   GIN indexes find occurrences of the query terms in each field. For one term at a time,
   Postgres `ts_rank_cd` sums the position weights. BM25 counts each matching chunk once
   for document frequency. The second retriever uses pgvector cosine similarity to the
   query embedding.
3. **Fusion:** reciprocal rank fusion (k = 60) merges the two lists per document, so a document
   that both retrievers find ranks higher. The top 15 documents go on.
4. **Reranking.** The local INT8 `bge-reranker-v2-m3` scores each document's title,
   summary and best chunk against the query. It can stop after a confident match
   followed by several misses. The [relevance filter](src/search_api/core/search/services/rerank_cut_service.py)
   sets a higher [minimum score](.env.example) when only vector search found the top document.
5. Clients and documents are merged, sorted by score, and cut at `limit`. One exception: if
   every word of the query matches a client's name or email, that client comes before the
   client's own documents, whatever their scores.

The bill mentions electricity and a Madrid flat. Haiku's summary adds "proof of the
client's residential address". Full-text search, the embedding model and the reranker
all use that context.

</details>

<details>
<summary>Design choices (9)</summary>

- **Summaries at upload.** Search uses the stored summary and makes no paid API calls.
  It still works when Anthropic is down. Results depend on the wording of the summary.
- **Hybrid retrieval.** Full-text search finds exact words such as names, numbers, and
  "utility bill". Vector search finds meaning. Reciprocal rank fusion merges the two lists by
  rank, so the two kinds of score never need to be compared.
- **A reranker as the precision filter.** The cross-encoder reads the query and the passage
  together, which is more accurate than comparing two embeddings, and its score can drop weak
  matches. The multilingual [BGE reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3)
  (Apache 2.0) runs with [INT8 ONNX weights](https://huggingface.co/onnx-community/bge-reranker-v2-m3-ONNX).
  The fallback [BGE base](https://huggingface.co/BAAI/bge-reranker-base) (MIT) uses a
  different score distribution. The default cut was calibrated for the primary model.
- **Trigram search for clients, not embeddings.** Names and emails carry little meaning for an
  embedding, but they have typos and parts ("NevisWealth" inside an email).
  `word_similarity` handles both.
- **One database.** PostgreSQL with pgvector and pg_trgm holds the data, the full-text index,
  the vectors, and the trigram search. There is no separate search engine to run and keep in
  sync.
- **Local models, loaded at startup.** Embeddings and reranking run on the CPU inside the API.
  The API loads both models before it accepts requests, so no request waits for a download.
- **It degrades instead of failing.** Without an API key, or if Claude fails, the document is
  stored with `summary: null`. If reranking times out (15 seconds by default), the API
  returns documents in fused order without filtering for relevance. Unrelated documents
  can appear. If the primary reranker fails to load, the API tries a fallback model.
- **REST.** `201 Created` with a `Location` header that you can GET, `404` for a missing
  client or document, `409` for a duplicate email, `422` for invalid input.
- **Explicit code, checked by tests.** Every class has one role (use case, repository, gateway,
  service, resource, controller, and so on) and a matching name suffix. Use cases reach storage
  and models only through ports, and a dependency injection container wires every
  implementation explicitly. Architecture tests check the layers, the import order between
  modules, flat functions, the API documentation, and the test style. Tests run on a real
  Postgres and replace only external systems (Claude and the models), never the database.

</details>

## Known limits

- Client search scores every client (no trigram index): fine for one advisor's book, not for millions of rows.
- At most 15 documents per search, by default.
- The reranker can discard the right document when it scores a weak match like noise. It also takes most of the CPU time per search.
- No authentication, no update or delete endpoints, no pagination.

<details>
<summary>More on the limits</summary>

- BM25 computes corpus size and average chunk length at query time. Postgres can scan the
  length index alone, but the aggregate still scales with the number of chunks.
- Client search still relies on word similarity.

</details>

## How good is it

On the held-out advisor book queries (clean text), the right record is in the first three
hits for **96 of 108** searches, and **7 of 7** no-answer searches return nothing on retest.
Recall@10 is **0.816** on clean text and **0.789** with bad OCR.

- Results: [EVALS.md, R4 validation](EVALS.md#r4-validation)
- Calibration caveat: [EVALS.md, R2 validation](EVALS.md#r2-validation)
- Run the benchmark yourself: [the eval guide](tests/evals/README.md)

<details>
<summary>What the benchmark covers</summary>

The advisor book tests 235 queries across 45 clients and 230 documents, on clean and
OCR-damaged text. Five synthetic books and 15 smoke cases add more checks.

</details>

## Optional: LLM decision mode

`main` makes no LLM call when you search. The branch
[`exp/llm-search`](../../tree/exp/llm-search) adds one: an LLM judges the best hybrid
candidates and decides what to show.

Next: try it in about 5 minutes.

1. Switch to the branch:

   ```sh
   git checkout exp/llm-search
   ```

2. In `.env`, set `OPENROUTER_API_KEY` to your OpenRouter key and add
   `SEARCH_API_SEARCH_DECIDER_ENABLED=true`.
3. Start it as usual:

   ```sh
   docker compose up --build --wait
   ```

Note: in this mode the query and the passages of up to 100 documents go to OpenRouter on
every search.

| | Local (`main`) | LLM decision (`exp/llm-search`) |
|---|---|---|
| LLM calls per search | 0 | about 10 (10 documents per call, in parallel) |
| Cost | $0 | about $0.80 per 1,000 searches |
| nDCG@10, held-out test, extended judgments | .798 | .895 (offline trial) |

<details>
<summary>How it works and what to keep in mind</summary>

1. Query cleanup, client search and client promotion stay as on `main`.
2. BM25 and vector search each fetch up to 400 chunks. Rank fusion keeps up to 100 documents.
3. Perplexity Decider v1.2 on OpenRouter grades each title, summary and best excerpt: 2 is what
   the advisor came for, 1 is related, 0 is noise. A document stays if its expected grade is at
   least 0.2 of the maximum. Its score is 75% grade and 25% fusion rank.
4. If OpenRouter fails or takes longer than 4 seconds, the search falls back to local ranking.
   After 2,000 decider calls in a day, it uses local ranking until the next day.

The .895 comes from an offline trial that also judged clients and used a fixed candidate list,
so it is not a measurement of this branch as deployed. The comparison table is in
[SOLUTION.md](SOLUTION.md).

</details>

## Development

1. Install:

   ```sh
   uv sync
   ```

2. Run the full check (needs a running Docker; tests start a Postgres container):

   ```sh
   uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests tools
   ```

3. Optional, the tests with the real models (downloads about 1.1 GB):

   ```sh
   uv run pytest -m slow
   ```

- Code structure, dependency injection, test style and migrations: [docs/development.md](docs/development.md)
- Rules that the architecture tests enforce: [AGENTS.md](AGENTS.md)

## Configuration

`.env.example` lists every setting with its default: the Anthropic key and model, the Postgres
URL, the model cache folder, the reranker, and the `SEARCH_API_SEARCH_*` switches that turn
each retriever and the reranker on or off and set the thresholds.
