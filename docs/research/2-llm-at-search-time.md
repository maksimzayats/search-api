# What an LLM at search time buys, and why local search lost

[← Back to the overview](index.md) · Part 2 of 5

<a id="llm-at-search-time"></a>

## An LLM grader at search time scores .895 to .967, but every search then costs money and sends data out

I proposed a "decision model": an LLM grades candidate records for each query. Astra ran the
experiment. It beats every local pipeline I built. It also adds a paid call, a provider, and
client data leaving the server.

| Setup (clean test, extended judgments) | nDCG@10 | Failed / 108 | Empty / 7 | p50 | $ per 1,000 searches |
|---|---:|---:|---:|---:|---:|
| Final local pipeline (R4) | .798 | 12 | 7 | 1.30 s | 0 |
| Haiku grades up to 30 candidates | .839 | 11 | 6 | 3.73 s | 2.38 |
| Perplexity Decider grades 100 candidates | .895 | 7 | 7 | 0.77 s | 1.02 |
| Perplexity Decider reads the whole book | .967 | 0 | 7 | 1.04 s | 4.48 |

<sub>Source: decision-model experiment report (unmerged); [SOLUTION.md](../../SOLUTION.md).</sub>

<details>
<summary>Honesty checks on the experiment</summary>

- **Prompt leak?** The grader prompt used the same rules as the labellers. With a neutral prompt
  the grader kept 89% to 99% of its nDCG gain. Precision and correct empties fell.
- **Missing judgments?** Fable and Astra blind-graded 3,396 unjudged hits (97.9% agreement,
  Neon settled 73). None was a wanted record; 94 were related. These became the "extended
  judgments" used in the table.
- **Fair width?** Haiku on 100 candidates scored the same as on 30 (.839), at $6.51 per 1,000.
  At equal width Perplexity still led by .056 (p = .0011).

</details>

<details>
<summary>Why whole-book grading does not scale</summary>

- One search sends 224,224 input tokens in 53 calls.
- At 10x the book: 529 calls, about $0.045 and 11 s per search (estimate).
- At 100x: 5,290 calls, about $0.45 and 114 s per search (estimate).
- Keyword-only retrieval before the grader was cheaper ($0.29 per 1,000) but scored .770:
  it missed 9 of 15 multilingual queries, mostly because the right record never reached the grader.

</details>

<a id="why-local-lost"></a>

## Most of the gap was plumbing, not model quality

I asked three agents (Fable, Astra, Neon) to study why local search lost. The main cause: the reranker
saw only about 10 candidates. Even perfect ordering of those 10 caps dev nDCG near .74.

| Candidates the reranker sees | Best possible dev nDCG@10 |
|---:|---:|
| about 10 | about .74 |
| 30 | .889 |
| 100 | .959 |

<sub>Source: night pipeline plan (internal).</sub>

<details>
<summary>The four causes they found</summary>

1. **Too few candidates** reach the reranker (table above).
2. **Keyword ranking had no IDF.** `ts_rank_cd` treats rare and common words alike, and it only
   read chunk text, not the title, summary or client profile.
3. **The score cut deleted wanted records.** It caused 8 of 22 dev failures.
4. **English-only models.** The embedder and reranker failed 11 of 15 multilingual queries.
- Fable rebuilt the pipeline offline with the same two models: dev .860, 5 failures, but only
  with no score cut. With a realistic cut it fell to about .80.

</details>

<a id="local-llm"></a>

## A local LLM grader: a better order, but no gain once results are filtered

I asked whether a model on the laptop could replace the cloud grader. Astra screened the options. The best local setup
ranked dev at .857 when it always returned ten hits. With a filter that empties no-answer
queries, it scored .803: a tie with the merged pipeline.

| Local setup (clean dev, extended judgments) | nDCG@10 | Failed / 112 | Correct empty / 8 | p50 |
|---|---:|---:|---:|---:|
| Merged pipeline (R4) | .805 | 13 | 8 | 1.46 s |
| Shortlist 20 → BGE + learned blend, no filter | .857 | 7 | 0 | 1.66 s |
| Same, with a filter | .803 | 10 | 8 | 1.66 s |
| Qwen3-Reranker 4B on 10 (24-query probe) | .753 | 4 / 24 | n/a | 5.75 s |

<sub>Source: local LLM screen report (internal).</sub>

<details>
<summary>What I learned</summary>

- A shortlist of 20 holds most of the answers: perfect ordering of those 20 would reach .911.
- The hard part is deciding which hits to hide, not the order.
- A 4B model always grading ten candidates is too slow for a 1 to 2 second budget.
- The blend was trained on dev labels, so even the .857 is optimistic.
- I stopped the first attempt (Neon) when the laptop ran out of memory; Astra redid it with memory limits.
- No paid API calls. Model downloads were about 4.7 GB.

</details>

---

**Next:** [The night improvement pipeline, round by round](3-night-pipeline.md)
