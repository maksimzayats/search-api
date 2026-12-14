# Search evals

From the repository root with Docker running, run all available books and print their reports.

```sh
uv run pytest -m eval -s -q
```

Allow about 21 minutes for the three advisor variants on an Apple M3 Pro and about
15 minutes for the five synthetic books. The first run downloads about 1.1 GB of weights.
The embedding model and reranker run locally. Recorded summaries need no API key.
If Docker uses a per-user socket, first run
`export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"`.

| Command | What it runs |
|---|---|
| `uv run pytest tests/evals/unit` | Fast checks of files, label reviews and scoring |
| `uv run pytest -m slow -s -q tests/evals/test_smoke.py` | The 15 [smoke](datasets/smoke/) cases, including validation |
| `uv run pytest -m eval -s -q -k neon` | One book, with per-slice metrics |
| `uv run pytest -m eval -s -q tests/evals/test_advisor_book.py` | [Advisor book](datasets/advisor_book/) on clean, mild and bad OCR |
| `uv run pytest -m eval -s -q tests/evals/test_synthetic_v1.py` | [Synthetic v1](datasets/synthetic_v1/), one fresh database per book, then a pooled report |

The normal test suite excludes `slow` and `eval`. The benchmark checks transport and file
integrity and reports every failure without imposing a quality threshold. Smoke also
requires hits for the product examples, empty results for negatives and no reranker timeout.

## Runs and reports

Scratch runs go to `runs/local/<dataset>/<corpus>__<pipeline>@<short_sha>.json`.
A synthetic slice is a dataset, for example `synthetic_v1/neon`. A repeat at the same
revision replaces its file. Git SHA and dirty state are sampled once before indexing.
Set `SEARCH_API_BENCHMARK_OUTPUT=tests/evals/runs` to capture a run for review.
Advisor book writes JSON directly to `runs/advisor_book/` and prints dev and test tables
separately. The [advisor report](runs/advisor_book/REPORT.md) collects those tables and a
review of 20 test failures. To repeat the clean diagnostic, run

```sh
SEARCH_API_BENCHMARK_VARIANT=no_reranker uv run pytest -m eval -s -q tests/evals/test_advisor_book.py -k clean
```

Only a complete five-slice invocation writes `synthetic_v1/REPORT.md`.

Rebuild the [checked-in report](runs/synthetic_v1/REPORT.md) without Docker or the models.

```sh
uv run python -m tests.evals.harness.report 9ff089d
```

For scratch runs pass their SHA and `--root tests/evals/runs/local/synthetic_v1`.
Use `--pipeline no_threshold` to report a diagnostic instead. The report reads all five
files for the specified revision. The [archive](runs/synthetic_v1/archive/) contains
the original December 11 observations in their original format. `baseline/` predates
the three search fixes. `default/` is the published result after them. Diagnostic rows
use the selected commit if all books in a split are available, otherwise the labelled
archive. The archive has no held-out `no_summaries` run.

```sh
SEARCH_API_BENCHMARK_VARIANT=no_threshold uv run pytest -m eval -s -q
SEARCH_API_BENCHMARK_VARIANT=no_reranker uv run pytest -m eval -s -q
SEARCH_API_BENCHMARK_VARIANT=no_summaries uv run pytest -m eval -s -q
```

Only explicit recording uses the live gateway. It needs `ANTHROPIC_API_KEY`, makes
155 paid requests across the five synthetic books and replaces each successful book’s
recording. Use
`SEARCH_API_BENCHMARK_RECORD_SUMMARIES=1 uv run pytest -m eval -s -q tests/evals/test_synthetic_v1.py`
for that operation. Running the same command without the file
path also records all three advisor variants (690 additional requests).

## Scoring

[The fixtures](conftest.py) use [the API helpers](harness/run.py) to post clients, post
each owner's documents and search every query. Each response retains status, latency and
hits with stable labels, type, score and `matched_by` in API order. The header records
model names, settings, limit, document ingest times in corpus order and reranker timeouts.

[The scorer](harness/metrics.py) passes 1/rank to the trec_eval provider of `ir-measures`.
Grade 2 counts for Recall@1/3/10 and MRR@10. The detailed report also retains Recall@5.
nDCG@10 uses gains 1 and 3 for grades 1 and 2. Positive queries with no hits score zero
except for precision, which averages the grade-1-or-better fraction over nonempty positive
results. The report compares nDCG with a paired t-test by query ID. A wanted result in
the top three is `ok`, below that is `low`, and absent is `miss`. A negative with hits
is `false_hits`. Smoke requests three hits and pools precision across hits on valid requests.
See [EVALS.md](../../EVALS.md) for the published measurements.

## Adding a dataset

1. Create `datasets/<name>/README.md` with license, languages, size, sources, construction
   and limitations. Keep builders under `tools/<name>/`. Include source manifests and
   attribution in `sources/` for external material. Commit text and annotations.
2. Use UTF-8 JSON Lines. Follow the [loader schemas](harness/dataset.py) and
   [example book](datasets/synthetic_v1/neon/). Each client in `clients.jsonl` has a
   stable `_id`, POST fields and metadata for household, level and source. Spouses share
   one household. Documents in `corpus/clean.jsonl` have `_id`, `title`, `text` and
   metadata with `client_id`, `level`, `lang`, `kind`, `source`, `license` and `parse`.
   Every variant such as `ocr_mild` or `ocr_bad` includes the entire book with the same
   document IDs and owners. Clients remain unchanged.
3. Pair each corpus with `summaries/<variant>.json`. Include `model`, `recorded_on` and
   `summaries` keyed by document ID. Each entry has `content_sha256` of the exact UTF-8
   document text and `summary` (string or null). The harness rejects stale recordings.
4. Give every line of `queries.jsonl` an `_id`, `text` and metadata with `type`, `level`,
   `lang`, `split`, `family`, `expect_empty` and `note`. Keep households and paraphrase
   families together across dev and test. Put product examples in dev. Freeze test
   judgments before tuning. In `qrels/<split>.tsv` use a tab-separated header
   `query-id`, `corpus-id`, `score`. Give each positive a grade 2 target and list every
   other wanted (2) or acceptable (1) client or document. Negatives have no rows.
5. Add a pytest module here. The shared fixtures handle registration, warmup, indexing,
   search and saving. Use explicit cases for each corpus variant and group outcomes by
   `query.metadata.split` before averaging if the book spans both splits.

```python
import pytest

from tests.evals.harness.dataset import DATASETS, Dataset
from tests.evals.harness.metrics import score
from tests.evals.harness.run import Run


@pytest.fixture
def dataset(variant: str) -> Dataset:
    return Dataset.load(root=DATASETS / "example", variant=variant)


@pytest.mark.eval
@pytest.mark.parametrize("variant", [pytest.param("clean", id="clean")])
async def test_example(dataset: Dataset, measured_run: Run) -> None:
    outcomes = score(queries=dataset.queries, results=measured_run.queries)

    assert len(outcomes) == len(dataset.queries)
```
