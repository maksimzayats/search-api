# How we built and measured this search API

A short research story: search for a wealth advisor's clients and documents, built and
measured between 9 and 15 December 2026.

**Next:** Start with the result below (2 minutes), then open the part you care about.

<a id="tldr"></a>

## Local search went from .670 to .803 on held-out queries, with no LLM call per search

The final pipeline finds the right record in the top three for 96 of 108 held-out queries.
It answers in about 1.3 seconds on a laptop CPU. An LLM writes one summary per document at
upload; searching makes no paid call.

| | Start (`e57a2f7`) | Final (`06da724`) |
|---|---:|---:|
| nDCG@10, clean text | .670 | .803 |
| nDCG@10, bad OCR | .681 | .780 |
| Top-three failures, clean | 27 / 108 | 12 / 108 |
| Negatives that correctly return nothing | 7 / 7 | 7 / 7 |
| Median latency, clean | 1.52 s | 1.30 s |

<sub>Source: [EVALS.md, R1](../../EVALS.md#r1-validation); [EVALS.md, R4](../../EVALS.md#r4-validation).</sub>

```mermaid
xychart-beta
    title "Held-out nDCG@10, clean text, merged rounds"
    x-axis ["Start", "R1", "R2", "R4"]
    y-axis "nDCG@10" 0.6 --> 0.9
    bar [0.670, 0.750, 0.795, 0.803]
    line [0.670, 0.750, 0.795, 0.803]
```

<details>
<summary>How to read these numbers</summary>

- **nDCG@10** rewards wanted records near the top. 1.0 is perfect.
- **Top-three failure**: none of the first three hits is a wanted record.
- **Held-out (test)**: 108 queries with an answer and 7 without one, never used to tune.
- **Clean / bad OCR**: the same documents, once as clean text and once as damaged scans.
- All numbers come from the repo benchmark on an Apple M3 Pro with recorded LLM summaries.

</details>

## The story in five parts

| Part | Finding | Read time |
|---|---|---|
| 1. [Problem and baseline](1-problem-and-baseline.md) | Version 1 scored .671; other languages and paraphrases failed most | 4 min |
| 2. [LLM at search time](2-llm-at-search-time.md) | An LLM grader reaches .895 to .967, but costs money, latency and data exposure | 5 min |
| 3. [Night pipeline](3-night-pipeline.md) | Five rounds with an independent validator: R1, R2, R4 merged; R3, R5 rejected | 6 min |
| 4. [Final pipeline](4-final-pipeline.md) | Domain-tuned summaries and query cleanup; results on every benchmark | 4 min |
| 5. [Limits, costs, next](5-limits-costs-next.md) | Reused test set, LLM-made labels, about $26 of API spend, what to try next | 4 min |

## The method in one picture

```mermaid
flowchart LR
    B[Benchmarks: smoke, 5 synthetic books, advisor book] --> L[LLM grader experiment: the ceiling]
    L --> R[Research: why local search loses]
    R --> N[Night rounds: change on dev, validate on test]
    N -->|pass| M[Merge]
    N -->|fail| P[Park the branch]
```

<details>
<summary>Where the numbers come from</summary>

- Advisor book, synthetic and smoke results: [EVALS.md](../../EVALS.md) and the recorded runs in
  [tests/evals/runs/](../../tests/evals/runs/).
- Pipeline, summary prompt check, query cleanup and the LLM comparison: [SOLUTION.md](../../SOLUTION.md).
- R3, R5, the local LLM screen and the full decision-model experiment: reports kept outside
  this repository. Their code lives on unmerged branches.
- Dates and commits: `git log` on main. Times are UTC.

</details>

**Next:** [Part 1, the problem and the baseline](1-problem-and-baseline.md)
