# Summary prompt, query cleanup and the final pipeline

[← Back to the overview](index.md) · Part 4 of 5

<a id="summary-prompt"></a>

## The domain-tuned summary prompt is what finds the utility bill

The summary prompt asks what an advisor can use the document for and lists typical uses, such
as proof of address. I checked whether that list matters. Without it, search missed the bill.

| Prompt | Runs that call the bill proof of address | Reranker score for `address proof` |
|---|---:|---:|
| With the list of advisor uses | 3 of 3 | .21 to .54 |
| Without the list | 0 of 3 | below .001 |
| No summary at all | n/a | about .00003 |

<sub>Source: [SOLUTION.md](../../SOLUTION.md); summary prompt check, 14 Dec (working notes).</sub>

<details>
<summary>Is this tuning to the test?</summary>

- I decided the list is domain knowledge, not fitting: proof of address, identity, income, source of wealth, risk profile.
  Every advisor stores documents for these reasons.
- It was in the prompt from the first commit, before any benchmark existed.
- Without the list, Haiku described the bill as household running costs for budgeting.
- The local models do not make the bill → proof of address step on their own. The vector score of
  the bare bill (.772) equals that of an unrelated passport.
- Not done: a full benchmark ablation without the list. This was a three-run check on one document.
- Without an Anthropic key the API still works, but documents get no summary and this example
  can fail. The README says so.

</details>

<a id="query-cleanup"></a>

## Query cleanup: one emoji used to make the answer disappear

The reranker reads raw text, so punctuation and emoji lowered the right document's score.
I chose a small deterministic cleanup over an LLM rewrite. None of the 525 benchmark queries changed.

| Query | Score before | Score after |
|---|---:|---:|
| `address proof` | .230 | .230 |
| `address proof!!!` | .031 | .230 |
| `"address proof"` | .134 | .230 |
| `address proof` plus a house emoji | no result | .230 |

<sub>Source: query cleanup probe, 14 Dec (working notes); [SOLUTION.md](../../SOLUTION.md).</sub>

<details>
<summary>What the cleanup does</summary>

- Unicode NFKC, so full-width letters become ordinary ones.
- Removes emoji, invisible characters, `!`, double and angle quotes.
- Keeps case, accents, emails, commas and full stops. They did not hurt.
- A query of only emoji or punctuation returns `[]` without running the models.
- I considered rewriting queries with an LLM and did not add it.

</details>

<a id="final-pipeline"></a>

## The final pipeline: five steps, no LLM at search time

```mermaid
flowchart LR
    U[Upload] --> H[Haiku summary with advisor uses]
    H --> I[Chunks, E5 embeddings, BM25 lengths in Postgres]
    Q[Query] --> CL[Cleanup]
    CL --> T[Client trigrams]
    CL --> B[Field-weighted BM25]
    CL --> V[E5 vector similarity]
    B --> F[Rank fusion, top 15]
    V --> F
    F --> R[INT8 BGE-M3 reranker, early stop, score cut]
    T --> M[Merge, named client first]
    R --> M
```

<sub>Source: [SOLUTION.md](../../SOLUTION.md).</sub>

<details>
<summary>Each step in one line</summary>

1. **Cleanup**: NFKC, drop emoji and noisy punctuation.
2. **Clients**: trigram similarity on name, email and notes; accents ignored; typos allowed.
3. **Documents**: BM25 over title, summary, body and owner profile, plus E5 vector search.
4. **Fusion and rerank**: reciprocal rank fusion, then a local cross-encoder on up to 15 documents.
5. **Cut and merge**: weak hits are dropped; a client named in full comes before their documents.
- Fallbacks: no key → no summary; reranker timeout (15 s) → fused order without filtering;
  primary reranker fails to load → `bge-reranker-base`.

</details>

<a id="results"></a>

## Final results on every benchmark

The merged pipeline improved every benchmark and kept every no-answer query empty.

| Benchmark | Start nDCG@10 | Final nDCG@10 | Correct empty |
|---|---:|---:|---:|
| Advisor book, clean, test | .670 | .803 | 7 / 7 |
| Advisor book, bad OCR, test | .681 | .780 | 7 / 7 |
| Advisor book, clean, dev | .696 | .812 | 8 / 8 |
| Synthetic v1, all five books | .739 | .775 | 30 / 30 |
| Smoke (15 cases) | Recall@3 .875 | Recall@3 .875 | 1 / 1 |

<sub>Source: [EVALS.md, R1](../../EVALS.md#r1-validation); [EVALS.md, R4](../../EVALS.md#r4-validation).</sub>

<details>
<summary>Final check after a readability refactor</summary>

- On 15 December Astra refactored the code for readability, with no intended behaviour change.
- The full benchmark (981 requests, 29 minutes) gave the same quality on every test split.
  Bad OCR dev rose slightly (.806 → .809) because fresh IDs break ties differently.
- Median latencies were somewhat higher on that run (clean test p50 1,429 ms vs 1,300 ms).
  The same-database replay ratio was 0.998, so this looks like machine load.

</details>

---

**Next:** [Limits, costs, next steps and timeline](5-limits-costs-next.md)
