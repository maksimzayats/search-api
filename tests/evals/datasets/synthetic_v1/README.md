---
license: NOASSERTION
languages: [en, cs, da, de, es, fr, hu, it, nl, no, pl, pt, ro]
size: {clients: 53, documents: 155, queries: 276}
sources: [own]
---

# Synthetic v1

Five independent books of invented clients for a European wealth advisor.

**Next:** Run all five books (about 15 min), one fresh database per book:

```sh
uv run pytest -m eval -s -q tests/evals/test_synthetic_v1.py
```

**Note:** Always index one slice at a time. The same short query may have different answers in
another book.

| Slice | Split | Writer | Clients | Documents | Non-English | Over 2,500 chars | Queries |
|---|---|---|---:|---:|---:|---:|---:|
| [fable](fable/) | dev | Claude Fable 5.2 | 11 | 30 | 12 | 6 | 56 |
| [astra](astra/) | dev | GPT-6.2 Astra | 10 | 30 | 10 | 6 | 56 |
| [neon](neon/) | dev | Gemini 4 Neon | 11 | 32 | 10 | 9 | 55 |
| [holdout_astra](holdout_astra/) | test | GPT-6.2 Astra | 10 | 30 | 10 | 6 | 53 |
| [holdout_fable](holdout_fable/) | test | Claude Fable 5.2 | 11 | 33 | 10 | 9 | 56 |

Scores: [report](../../runs/synthetic_v1/REPORT.md).

<details>
<summary>How the books and judgments were made</summary>

Writers worked from the [original spec](SPEC.md) without reading the implementation.
It describes the original JSON input, quotas and grading rubric. Queries cover names,
email, partial matches, typos, paraphrases, translation, document kinds, client-specific
requests, ambiguous terms and six negatives per book. Generic filenames and long
documents test retrieval beyond the title and first chunk.

Grade 2 means wanted, 1 means acceptable and unlisted records count as noise. For a name
query the client is wanted. Only identity papers can also earn credit among their documents.
A second model labelled shuffled queries blind. A third graded disputed pairs, with the
median of the three judgments going into qrels. Each slice keeps the original checks and
decisions under `annotations/`.
Claude Haiku 5.5 wrote the summaries on 11 December 2026. All 155 are replayed.

</details>

<details>
<summary>Limits</summary>

- These are small books with model-written judgments. No advisor reviewed them.
- The two held-out books were frozen in 3f21308 before tuning, but share the writing spec and
  two writers with dev.
- The author of the fixes saw some held-out queries and totals. See
  [EVALS.md](../../../../EVALS.md) for the scope of that exposure and measured results.
- The original fixtures specify no separate license.

</details>

<details>
<summary>Rebuild the conversion</summary>

Run from the repository root with the original commit available locally:

```sh
source_dir=$(mktemp -d)
git archive 88f8ec5 tests/integration/delivery/evals | tar -x -C "$source_dir"
uv run python tools/synthetic_v1/convert.py "$source_dir/tests/integration/delivery/evals"
```

This also regenerates [smoke](../smoke/). IDs in annotations and qrels keep the original
numbering. All records are level 1. Spouses share a household. Families group identical
grade-2 target sets within a slice, and each negative has its own family. Query languages
default to English for names, fragments and invented words. Document kinds were assigned
by hand in [kinds.json](../../../../tools/synthetic_v1/kinds.json). None of this added
metadata enters the API. The [report](../../runs/synthetic_v1/REPORT.md) gives the scores.

</details>
