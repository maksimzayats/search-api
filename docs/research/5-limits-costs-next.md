# Limits, costs, next steps and timeline

[← Back to the overview](index.md) · Part 5 of 5

<a id="limits"></a>

## What these numbers cannot tell you

This is one synthetic book of invented clients, judged by LLMs. The test set was reused
across five rounds and the LLM experiment. Treat the results as strong evidence of direction,
not as a forecast for real advisors.

| Caveat | Effect |
|---|---|
| Test set reused across rounds | Mild selection pressure on test |
| R2 feedback hinted at false-hit scores | R2 negative counts are retests |
| LLM-made judgments, no advisor review | Unknown agreement with real users |
| 196 of 230 documents in English | Multilingual results rest on few queries |
| Latency on one Apple M3 Pro laptop | Server numbers will differ |

<sub>Source: [EVALS.md, R2](../../EVALS.md#r2-validation); [EVALS.md, limits](../../EVALS.md#limits).</sub>

<details>
<summary>The R2 hint leak, in full</summary>

- After R2's first failure, the orchestrating agent's feedback to the worker described false-hit scores of about .02
  to .04, without naming queries.
- Two of the worker's 40 calibration probes repeated test query wording.
- The revised floor (.045) is also supported by dev data alone, and test nDCG was identical with
  and without the change. Still, the negative counts after R2 are retests, not fresh results.
- After this, failures went back to workers without any numbers.
- In R5, one of 40 extra probes again matched a held-out negative.

</details>

<details>
<summary>Other limits</summary>

- Near-duplicate results on test rest on three queries.
- Precision may be understated: unjudged hits count as noise.
- Only macOS Vision read the simulated scans; real phone photos are harder.
- Client search scores every client (no trigram index): fine for one book, not for millions.
- 38 of 40 extra no-answer probes returned nothing; two wrong document types slipped through.

</details>

<a id="costs"></a>

## All paid API calls for all experiments: about $26

Most of the spend went to the LLM grader experiment. The night pipeline made paid calls only
for the index cards. Search itself has no per-query fee.

| Phase | Provider | Spend |
|---|---|---:|
| Haiku grader, first test | Anthropic | $3.43 |
| Neutral-prompt honesty check | Anthropic | $3.08 |
| Other grader models | OpenRouter | $5.53 |
| Decision-model tuning and bake-off | OpenRouter | $8.67 |
| Threshold, wider Haiku, prompt trials | OpenRouter + Anthropic | $0.70 + $2.30 |
| Keyword-only and whole-book trials | OpenRouter | $1.68 |
| R3 index cards | Anthropic + OpenRouter | $0.49 + $0.19 |
| **Total** | | **$26.07** |

<sub>Source: decision-model experiment report (unmerged); R3 dev report (unmerged).</sub>

<details>
<summary>What is not in this total</summary>

- Recording the benchmark summaries (845 Haiku requests).
- Agent time for building, labelling and validating.
- Haiku 5.5 price used: $0.10 input and $0.50 output per million tokens.

</details>

<a id="next"></a>

## Next: teach the local reranker what the LLM grader knows

The LLM grader and the local models disagree mainly on which hits to keep. The cheapest next
step I see is to distil the grader's decisions into the local reranker, offline, once.

1. Fine-tune the local reranker on LLM-graded query and passage pairs from new books, never test.
2. Or train a small "show or hide" classifier on top of the shortlist of 20.
3. Collect fresh no-answer queries to calibrate the cut; 8 dev negatives are too few.
4. Have real advisors judge a sample, to check the LLM labels.
5. Offer LLM grading as an opt-in mode where sending client data to a provider is allowed.

<sub>Source: [SOLUTION.md](../../SOLUTION.md); local LLM screen report (internal).</sub>

<details>
<summary>Considered and not done</summary>

- Reranker fine-tuning on synthetic query-to-document pairs written by an LLM.
- A wider local shortlist alone: clean dev fell from .857 to .803 after filtering.
- Qwen3-Reranker-4B: 5.75 s median on the laptop.
- Keyword-only retrieval before an LLM grader: .770 on clean test.
- A synonym list for document types: cheap, but it looks like fitting the task example.

</details>

<a id="timeline"></a>

## Six days from skeleton to final check

| When (UTC) | What happened |
|---|---|
| 9 Dec | Skeleton, architecture rules, first hybrid search pipeline |
| 11 Dec | Synthetic v1 benchmark (5 books, 3 models); three search fixes |
| 13 Dec, day | Advisor book built, judged and frozen; baseline .671 |
| 13 Dec, evening | LLM grader experiment and honesty checks |
| 13–14 Dec, night | Five improvement rounds: R1, R2, R4 merged |
| 14 Dec | Local LLM screen, summary prompt check, query cleanup |
| 15 Dec | Readability refactor, full benchmark re-run: same quality |

<sub>Source: `git log` on main; night pipeline log (internal).</sub>

---

**Next:** [Back to the overview](index.md)
