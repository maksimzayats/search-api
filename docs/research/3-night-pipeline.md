# The night improvement pipeline, round by round

[← Back to the overview](index.md) · Part 3 of 5

<a id="night-pipeline"></a>

## The night pipeline: one change, one independent validator, merge only on a held-out gain

I set the night task: get as close to the LLM grader as possible with no LLM call per search.
An orchestrating agent wrote the gate and ran the loop. Each round had two agents. A hypothesis worker changed the code and tuned on dev only. A
fresh validator, who did not write the change, measured test and applied a fixed gate.

```mermaid
flowchart LR
    H[Hypothesis worker: change code, tune on dev] --> V[Independent validator: review, measure test]
    V -->|all 7 gate items pass| M[Merge to main]
    V -->|any item fails| B[Send back without test numbers, or park]
    B --> H
```

<sub>Source: night pipeline plan (internal).</sub>

<details>
<summary>The seven-item gate (all must pass)</summary>

1. Dev nDCG@10 higher on clean and bad OCR.
2. Test nDCG@10 not lower on clean or bad OCR; synthetic not significantly lower.
3. Negatives still empty; precision at most .05 below main.
4. Median latency on clean at most 2.0 s.
5. Smoke test passes.
6. Full check green; code reviewed for bugs and project rules.
7. EVALS.md updated with the measured numbers.

</details>

<details>
<summary>Rules every worker followed</summary>

- Tune only on dev. Test belongs to the validator.
- One heavy job at a time on the laptop, so latency numbers stay valid.
- Report numbers on the original judgments and on the extended judgments.
- No push, no merge by workers. All agents ran on Astra unless noted.

</details>

<a id="rounds"></a>

## Five rounds: three merged, two rejected

R1, R2 and R4 passed and were merged. R3 and R5 (LLM index cards) improved dev but not test.

| Round | Idea | Verdict | Test nDCG clean / bad OCR | Test failures clean / bad OCR |
|---|---|---|---:|---:|
| Start | Version 1 with summaries | | .670 / .681 | 27 / 26 |
| R1 | Field-weighted BM25, 15 candidates, new cut | merged | .750 / .729 | 18 / 21 |
| R2 | Multilingual embedder and reranker | merged | .795 / .776 | 12 / 14 |
| R3 | LLM index cards at upload | rejected | .808 / .772 | 11 / 16 |
| R4 | Speed: stored lengths, early stopping | merged | .803 / .780 | 12 / 14 |
| R5 | Simpler index cards | rejected | .804 / .778 | 12 / 15 |

R3 is compared with R2; R5 with R4. Source: [EVALS.md, R1](../../EVALS.md#r1-validation); [EVALS.md, R2](../../EVALS.md#r2-validation); [EVALS.md, R4](../../EVALS.md#r4-validation); R3 validator report (internal); R5 validator report (internal).

<details>
<summary>Two rounds passed only on the second try</summary>

- **R1** first failed gate 3: two of 30 synthetic negatives returned hits. The worker refit the
  cut on dev only. The second validation passed.
- **R2** first failed gate 3: one of 7 held-out advisor negatives and one of 12 synthetic holdout
  negatives returned a hit. It passed after the cut was refit. See the caveat in [limits](5-limits-costs-next.md#limits): this fix was partly informed by test feedback.

</details>

<a id="r1"></a>

## R1: smarter keyword ranking and a wider shortlist added .08 on test

BM25 now reads the title, summary, chunk text and owner profile, and rare words count more.
The reranker sees 15 documents instead of 10. Clean test failures fell from 27 to 18.

| Step (clean dev) | nDCG@10 | Failed / 112 |
|---|---:|---:|
| Baseline | .695 | 22 |
| Name letter-swap rule | .704 | 21 |
| Field-weighted BM25 | .743 | 18 |
| Rerank 15 candidates | .758 | 17 |
| Refitted cut | .789 | 13 |

<sub>Source: [EVALS.md, R1 on dev](../../EVALS.md#earlier-r1-experiments-on-dev).</sub>

<details>
<summary>Details</summary>

- Test: clean .670 → .750 (p = .00076), bad OCR .681 → .729 (p = .028).
- All nine clean test gains came without losing a previous success.
- Median latency fell from 1,619 to 1,309 ms across both clean splits; p95 rose from 1,876 to 2,038 ms.
- Tried and dropped: MiniLM to shrink 30 candidates to 10 for BGE lost quality on bad OCR.
- No paid API calls.

</details>

<a id="r2"></a>

## R2: multilingual models cut clean multilingual failures from 9 to 4 of 15

R2 swapped in `multilingual-e5-small` for embeddings and an INT8 `bge-reranker-v2-m3` reranker.
Test rose to .795 on clean. The price was speed: median latency went up by about half a second.

| (clean test) | R1 | R2 |
|---|---:|---:|
| nDCG@10 | .750 | .795 |
| Top-three failures / 108 | 18 | 12 |
| Multilingual failures / 15 | 9 | 4 |
| p50 / p95, 220 clean searches | 1,309 / 2,038 ms | 1,777 / 2,852 ms |

<sub>Source: [EVALS.md, R2](../../EVALS.md#r2-validation).</sub>

<details>
<summary>Details</summary>

- Paired test p-values: clean .034, bad OCR .041.
- A vector-only top hit now needs a higher reranker score (.045) than a hit both retrievers agree on (.04).
- Both models run locally on the CPU. Peak memory for both was about 2.3 GB.
- Still missed: `justificatif de domicile` and `Tilgungsplan`.

</details>

<a id="r4"></a>

## R4: median search 23% faster, keyword search 23x faster at 50x the data

The reranker took almost all the time. R4 stops reranking after a confident answer and a run
of misses, and it stores chunk lengths so BM25 stops recomputing them. Quality stayed level.

| Chunks in the book | BM25 p50 before | BM25 p50 after |
|---:|---:|---:|
| 484 (1x) | 5.69 ms | 0.82 ms |
| 4,840 (10x) | 59.14 ms | 3.13 ms |
| 24,200 (50x) | 295.61 ms | 13.08 ms |

<sub>Source: [EVALS.md, R4](../../EVALS.md#r4-validation).</sub>

<details>
<summary>Details</summary>

- Median over 220 clean searches: 1,777 → 1,368 ms. p95: 2,852 → 2,752 ms.
- Reranking stage p50: 1,912 → 1,214 ms. Every other stage takes under 6 ms.
- Early stopping cut the average pairs per search from 14.6 to 11.7 on clean dev.
- Risk: on one bad OCR table lookup, early stopping dropped five wanted documents that a full
  rerank kept. One wanted answer still made the top three. A setting turns early stopping off.
- Test: clean .795 → .803, bad OCR .776 → .780. No paid API calls.

</details>

<a id="index-cards"></a>

## R3 and R5: LLM index cards won on dev and lost on test

Index cards were my idea, and I was wrong about them. At upload, Haiku wrote a structured card
per document: its type, what it proves, key facts, and keywords in other languages. Dev improved.
Held-out bad OCR test got slightly worse, so an independent validator rejected both versions.

| | Dev clean | Dev bad OCR | Test clean | Test bad OCR |
|---|---:|---:|---:|---:|
| R3 vs main (R2) | +.029 | +.022 | +.014 | −.004 |
| R5 vs main (R4) | +.007 | +.006 | +.001 | −.002 |

None of these differences is statistically significant (all p ≥ .14). Source: R3 validator report (internal); R5 validator report (internal).

<details>
<summary>Why they failed</summary>

- **R3** lifted the dev multilingual family from .65 to .84, but three bad OCR test searches that
  used to work came back empty. Median latency reached 1.98 s, next to the 2.0 s limit.
- **R3's score bonus** could lift a near-zero reranker score above every floor. Generated labels
  can be wrong, so the validator called it a false-positive risk.
- **R5** kept only the safest part: card words not already in the document, as an extra BM25
  field. Gains shrank to noise, and one bad OCR test search lost its answer.
- **Cost of cards**: one extra Haiku call per document, about $0.0004 each, plus a migration and
  a recording mechanism. The validator judged the complexity not worth it.
- A non-Claude control (Gemini cards) kept a smaller dev gain, so the gain was not only Claude
  matching Claude-written queries.
- Both branches are kept, not merged.

</details>

---

**Next:** [Summary prompt, query cleanup and the final pipeline](4-final-pipeline.md)
