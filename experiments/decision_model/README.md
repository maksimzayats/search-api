# Replaying the decision model experiment

Run from the repository root. [REPORT.md](REPORT.md) summarizes the measured results.
The following command reads the frozen inputs and runs locally, without any model calls.

```sh
uv run --locked --group experiments python -m experiments.decision_model.score
```

Each file in [runs/](runs/) parses as a harness `Run`. The harness has a closed set of
pipeline names. `no_reranker` means the local cross-encoder was off. Use the
`decision_model` extension and filename for the experimental arm. Each query has
`usage` (uncached input, 5-minute writes, reads, output including thinking, calls and
USD where available). Zero counters can be absent. Hits add the chunk index, grade,
answer flag, confidence and model-supplied evidence. Ranking uses the grade and
confidence tuple, then input order. The numeric score is for display only.

## Repeating measurements

These commands make **paid requests**. Use a fresh checkout with the project
`.env` symlink and an Anthropic key. Keep a single measurement process running at
a time. Checkpoints and the call ledger in ignored `local/` support resuming completed
queries. Each job names a corpus, arm, split and maximum simultaneous queries.
All requests within a query start together. Pilot queries are reused for dev.

```sh
uv run --locked --group experiments python -um experiments.decision_model.measure \
  clean:A:pilot:3 clean:B:pilot:5 clean:single:pilot:2 clean:medium:pilot:5 clean:wide:pilot:5
uv run --locked --group experiments python -um experiments.decision_model.measure \
  clean:A:dev:3 ocr_bad:A:dev:3 clean:B:dev:10 ocr_bad:B:dev:10
uv run --locked --group experiments python -um experiments.decision_model.measure \
  clean:B:test:10 ocr_bad:B:test:10 clean:A:test:3 ocr_bad:A:test:3
uv run --locked --group experiments python -um experiments.decision_model.luna
uv run --locked --group experiments python -m experiments.decision_model.export
```

The CLI arm requires a signed-in Codex CLI with Luna access. Export replaces the
experimental runs and spend summary. The run revision identifies the export checkout.
The pilot, candidate capture and dev measurements began before the code commit.
The ledger includes all Anthropic responses, even discarded attempts. The initial
access probe and aborted concurrency trial are historical overhead and need no replay.

The two `*_candidates.json` files freeze retrieval to avoid HNSW or tie variation.
They contain ingest times and, per query ID, the warm retrieval time in ms followed by
ordered pairs of record ID and zero-based best chunk index. They never enter a prompt
as IDs. The app's recorded summaries are replayed at ingest. To regenerate both files
and the missing bad-OCR control from scratch, run the following **before** calling
any models. It needs Docker and the app's local embedding model.

```sh
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
uv run --locked --group experiments python -m experiments.decision_model.retrieve
```

## How we measured

**A** saw every profile and title + app chunk (1,200 characters, up to 200 overlap), with no retrieval or summaries. Clean had 529 passages and bad OCR 524. **B** kept the app's trigram, full-text, vector and RRF logic with recorded summaries. We widened each chunk list from 20 to 100 and the document cap from 10 to 30, then took the first 30 merged records. Only q118 had fewer (15 clean, 23 bad). B saw each client profile or title + recorded summary + winning chunk. The model also judged clients, unlike the local reranker.

[Prompt and schema](judge.py) use the card's six rules and six clarifications, numbered passages, then the query. No IDs, query notes or judgments. Haiku 5.5 used adaptive thinking and structured JSON. Omission encoded grade 0. We retained grades 1 and 2, taking each record's max grade, then confidence, then input order, up to ten records. Grade controlled ranking even if the boolean disagreed.

**Dev pilot.** One clean query per type. A averaged 198,606 input / 6,351 output tokens, $0.00739 and 7.71 s p50. B averaged 19,097 / 1,373, $0.00260 and 3.88 s. The $4.70 projection for 470 searches per arm fit the $40 cap. We reused pilot results. On five of those queries, one call per candidate vs ten candidates per call gave B nDCG 0.802 vs 0.806, identical 0.628 R@10, $0.00789 vs $0.00264. On all 15, one batch of 30 cost $0.00204 but p95 rose from 5.48 to 9.44 s. Medium effort at ten moved nDCG from 0.873 to 0.876 with unchanged R@10 (0.798) and 19% more output. We chose low effort, batches of ten for B and 30 for A to limit parallel requests. The single-passage comparison used B candidates only. We did not measure single-passage A.

**Latency.** Concurrent real-time Messages API requests via the async SDK, 18 per A query (three queries at once), up to three per B (ten queries at once). B and C add the saved warm in-process API retrieval time to the wall time of all parallel calls and ranking. This excludes offline ingest and passage preparation. SDK retries and cooldowns count toward latency. Four B test searches exceeded six SDK retries and took 29–30 s. Calls count responses with usage, excluding rejected HTTP attempts. The 180-request dev trial hit the concurrency limit and we restarted those ten dev queries at lower concurrency. We logged 126 of the 180 responses before cancellation. At 20k input tokens charged as cache writes and the full 4,096 output token limit, the 54 missing receipts would add about $0.25 if all were billed. The ledger includes two retries after invalid passage numbering, one clean test and one bad-OCR dev. No received message stopped for refusal or truncation.

**Limits.** One synthetic book, mostly English, with LLM-authored queries and judgments. The [frozen pool](../../tests/evals/datasets/advisor_book/README.md#pool-for-blind-review) includes default hits. Unjudged discoveries score zero. Precision can therefore understate usefulness, particularly for A. Query families are correlated. Paired p-values are descriptive, without multiple-comparison correction.

## Neutral prompt and extra pool

The original `A` and `B` run files use the rules. Their `A_neutral` and `B_neutral`
counterparts use the system message recorded in [REPORT.md](REPORT.md) at
`ad32829`. The batch sizes and concurrency stay fixed. Job order differs, which
can change the impact of rate limits and cache reuse on latency and spend.

To repeat the paid neutral calls and export **only** their results, use the same
checkout setup as above. These jobs read the committed candidate lists and write
separate checkpoints in `local/neutral/`.

```sh
uv run --locked --group experiments python -um experiments.decision_model.measure --neutral \
  clean:B:dev:10 clean:A:dev:3 ocr_bad:B:dev:10 ocr_bad:A:dev:3 \
  clean:B:test:10 clean:A:test:3 ocr_bad:B:test:10 ocr_bad:A:test:3
uv run --locked --group experiments python -m experiments.decision_model.export --neutral
```

Run the scorer above for both prompts. Regenerate [extra_pool.jsonl](extra_pool.jsonl)
offline from the twelve full runs with the following command.

```sh
uv run --locked --group experiments python -m experiments.decision_model.extra_pool
```

A pair is the query ID and stable record ID. For each query the script unions the
top ten IDs across A and B with each prompt, default and no_reranker on both corpora,
then subtracts that query's original review candidates. It keeps empty rows, sorts
IDs and omits scores, ranks, arm names and judgments. The rule applies to negatives
too. The partial Luna and pilot runs and the no_summaries diagnostic are outside this pool.

## Blind review and rescoring

These steps are offline. The first verifies the two full label files, the disputes,
the adjudications and the sparse final file, then creates the experiment-only
[qrels](qrels_extended/). The second scores the same rankings against both versions
of the qrels, including partial runs on their own query sets. The third prints
the OpenRouter comparison on the extended qrels.

```sh
uv run --locked --group experiments python -m experiments.decision_model.extended
uv run --locked --group experiments python -m experiments.decision_model.rescore
uv run --locked --group experiments python -m experiments.decision_model.router_report
```

[paired_scores.json](paired_scores.json) stores each split's paired comparison to
default, raw counts of returned and unjudged hits, and harness metrics. A pair with
no positive label scores zero. Use pool membership to distinguish an explicit zero
from an unreviewed pair. The precision ceiling is the mean share of hits
that are either relevant or unreviewed on nonempty positive queries. The scorer checks that recall, MRR, failures, abstention
and latency are invariant under the grade-1 additions.

## OpenRouter measurements

The following commands make **paid requests**. The client loads
`OPENROUTER_API_KEY` from the external file specified in [router_api.py](router_api.py).
Use one process and a fresh ignored `local/router/` for a new measurement.
The $15 guard uses the local ledger, pending request allowances and probe receipts.
It cannot account for spending in other processes. Repeating the commands skips
completed queries. An interrupted query can leave billed calls in the ledger.

```sh
uv run --locked --group experiments python -um experiments.decision_model.router_run \
  {jev14,jev13,gemini,qwen,nemotron}:clean:B:rules:{dev,test}
uv run --locked --group experiments python -um experiments.decision_model.router_run \
  {gemini,qwen}:ocr_bad:B:rules:{dev,test} qwen:{clean,ocr_bad}:B:neutral:{dev,test} \
  qwen:{clean,ocr_bad}:A:rules:{dev,test} qwen:{clean,ocr_bad}:A:neutral:{dev,test}
uv run --locked --group experiments python -m experiments.decision_model.router_report --export
```

Export from a complete ledger. It checks the candidate and chunk IDs, expected
batches, retry order, provider and cost fields and harness format. Each query in
[runs/openrouter/](runs/openrouter/) has a `requests` array with one receipt per
attempt, including retries. Times are in milliseconds. [usage.json](runs/openrouter/usage.json)
aggregates these and includes the original probes and abandoned dev configurations.
The commands above only repeat scored jobs. Routing can change the provider mix,
latency and cost. Run the offline rescoring commands after a new export.

## Decision model tuning

To replay the tuning, bake-off and finalists **offline**, use the following command.
It reads the [compressed responses and receipts](runs/decisions/measurements.json.gz),
recreates rankings and checks the dev selection. Each run is also exported as a
harness JSON in [runs/decisions/](runs/decisions/). Each saved answer index maps
to the corresponding frozen candidate and chunk. The cascade replaces the
reviewed scores in a separate file and retains the underlying Decisions answers.

```sh
uv run --locked --group experiments python -m experiments.decision_model.decisions_report
```

The following is the **paid** sequence. Use the original external credential setup
and a single process with fresh checkpoints. The phase ledger lives under
`local/tune/`. Prices and available routes can change. Make a new selection only
in a separate copy without the existing selection file. The command refuses to
overwrite a frozen selection. It orders complete dev runs by nDCG, including
Jev with its Haiku stage, keeps the best three and appends Jev if necessary.

```sh
mkdir -p experiments/decision_model/local/tune
curl -fsS 'https://openrouter.ai/api/v1/models?output_modalities=decisions' \
  -o experiments/decision_model/local/tune/models.json
uv run --locked --group experiments python -um experiments.decision_model.tune_api \
  choice:choice:10:0:0:30 ordinal:score:10:0:0:30 binary:noul:10:0:0:30 \
  top:choice:10:1:0:30 single:choice:1:1:0:30 desc:choice:10:0:1:30 \
  rich:score:10:0:1:30 wide:score:10:0:0:100 richwide:score:10:0:1:100
uv run --locked --group experiments python -um experiments.decision_model.cascade wide
uv run --locked --group experiments python -um experiments.decision_model.bakeoff dev
uv run --locked --group experiments python -m experiments.decision_model.decisions_report dev
uv run --locked --group experiments python -m experiments.decision_model.decisions_report freeze
uv run --locked --group experiments python -um experiments.decision_model.bakeoff test
uv run --locked --group experiments python -um experiments.decision_model.bakeoff flash13
uv run --locked --group experiments python -um experiments.decision_model.bakeoff control
uv run --locked --group experiments python -m experiments.decision_model.decisions_report export
```

The commands use the saved candidate extensions. To regenerate them in an isolated
Docker database, run `uv run --group experiments python -m experiments.decision_model.wide dev clean`
and, after model selection, `uv run --group experiments python -m experiments.decision_model.wide test clean ocr_bad`.
This can change the approximate retrieval suffix. Original candidates are retained.

The separate Flash v1.3 dev addendum does not enter finalist selection. The
control job measures untuned Jev on bad OCR only. The original dev sequence added the two paid Perplexity IDs after the other
models. A fresh run now includes all the IDs. After an HTTP 402 interruption, `bakeoff resume` runs only affected dev jobs
and skips completed queries. For HTTP 429, `bakeoff retry` retries incomplete
dev jobs at two simultaneous queries. `decisions_report checkpoint` exports current dev
results without freezing selection or scoring test. The export retains all billed
attempts. The offline replay uses the saved checkpoint until selection and test
results are available.

## Threshold, wider Haiku and prompt tuning

From the repository root, **offline replay** uses the committed Decisions archive,
the new compressed responses and the extended experiment judgments. It verifies
the split, both dev curves, the frozen choices and the saved scores. No keys required.

```sh
uv run --locked --group experiments python -m experiments.decision_model.refine_report
```

In [runs/refine](runs/refine), `paid` means standard v1.2, `pplx` means standard
v1.3 free, and `criteria` is the selected paid prompt change. Each filename records
corpus, split, style, normalized gate and candidate count. The `fit` subset
excludes the demonstration families. Queries and per-batch receipts are in
`responses.json.gz`. The original prompt and controls reuse earlier archives.
For the offline 30-candidate prefix, the harness requires numeric latency.
Those runs carry `prefix_only: true` and a zero placeholder. Cost and latency
are null in metrics.json. Use the original B run for measured narrow latency.

The collection sequence below **spends money**. Use a fresh output directory,
preserving selection.json, with empty local/refine and no winner.json.
The scripts reuse the same key locations as the earlier runs. Keep the logs for
the count of HTTP 429 cooldowns after the SDK exhausted its internal retries.
The holdout and test steps read the winner written by the exclusive-create
`choose` step. Run `export` only with complete local ledgers.

```sh
uv run --locked --group experiments python -m experiments.decision_model.refine
# Verify and freeze runs/refine/selection.json before scoring any test answers.
uv run --locked --group experiments python -um experiments.decision_model.haiku_wide clean:dev > experiments/decision_model/local/refine/haiku-dev.log
uv run --locked --group experiments python -um experiments.decision_model.prompt_trial fit
uv run --locked --group experiments python -m experiments.decision_model.refine_report choose
uv run --locked --group experiments python -um experiments.decision_model.prompt_trial holdout
uv run --locked --group experiments python -m experiments.decision_model.refine_report holdout
uv run --locked --group experiments python -um experiments.decision_model.prompt_trial test
uv run --locked --group experiments python -um experiments.decision_model.haiku_wide clean:test ocr_bad:test > experiments/decision_model/local/refine/haiku-test.log
uv run --locked --group experiments python -m experiments.decision_model.refine_report export
```

## Simpler search

To replay from committed scores, without keys, Docker or new requests, run

```sh
uv run --locked --group experiments python -m experiments.decision_model.simple_report
```

The [simple results directory](runs/simple) includes six harness runs, the actual
lexical pools with retrieval times, the dev gate curve and selection, and a
compressed archive of ordered scores, probabilities and receipts. Each split
JSON contains metrics for all five systems, scaling estimates, the candidate
recall of each pool, per-query results, and aggregates by type and family.
`pool_r2` counts grade 2 only. `pool_r1` includes grades 1 and 2.

Fresh collection **spends money**. Use a clean copy of the experiment with
`runs/simple` and `local/simple` empty. The lexical step needs Docker and the
collection step reads the same external OpenRouter key as the earlier trials.
The selection file and candidate lists use exclusive creation. Test collection
requires a saved selection. Each successful batch is checkpointed in local/simple.

```sh
uv run --locked --group experiments python -m experiments.decision_model.lexical dev clean
uv run --locked --group experiments python -m experiments.decision_model.simple dev
uv run --locked --group experiments python -m experiments.decision_model.simple_score
# Freeze selection.json before proceeding.
uv run --locked --group experiments python -m experiments.decision_model.lexical test clean ocr_bad
uv run --locked --group experiments python -m experiments.decision_model.simple test
uv run --locked --group experiments python -m experiments.decision_model.simple_report export
```
