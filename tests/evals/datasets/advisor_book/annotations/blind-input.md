# Blind labelling of the advisor book

Work from `tests/evals/datasets/advisor_book/`. Read only these files for the task.

* [annotations/pool.jsonl](pool.jsonl) gives the query text and candidate IDs.
* [clients.jsonl](../clients.jsonl) gives the client records and household IDs.
* [corpus/clean.jsonl](../corpus/clean.jsonl) gives the document titles, text and
  `metadata.client_id` linking each document to its owner.

Read the clean records and judge each candidate from the advisor's point of view.
Use each record's `_id` to match it to a candidate. Ignore candidate order. Work
independently without consulting query notes, other labels, summaries or search results.

## Grades

* **2** is what the advisor came for.
* **1** is a fair related result.
* **0** is noise. Wherever the rules say “unlisted”, write an explicit 0.

## Labelling rules

* A record gets grade 2 only if its own text answers the query. A record that needs the
  owner's profile to make sense gets at most grade 1.
* A person query wants the client record. That client's passport or driving licence gets
  grade 1, and so does the spouse in the same household. Other documents are unlisted.
* A company or email domain query wants the client. Documents that show the company, such
  as a statement with its salary credit, get grade 1.
* A query for a kind of document wants every document of that kind. A close sibling gets
  grade 1 (a water bill for `gas bill`, the probate note for a will).
* A query that singles out one document by client, month, destination or event leaves the
  other documents of that kind unlisted. The exception is a monthly statement asked for by
  client and month: the other months of the same account are near misses and get grade 1.
* A negative is something an advisor could ask but nobody in the book has. A name close to
  a real client is not a negative. The real client is labelled.

## Output

Write `annotations/labels-by-astra.jsonl` in UTF-8, one JSON
object per query in pool order. Use this shape with integer grades.

```json
{"query_id": "<query_id>", "labels": {"<candidate_id>": 0, "<another_id>": 2}}
```

Include every candidate exactly once with grade 0, 1 or 2. Include no other IDs,
notes or fields. If nothing answers the query, grade every candidate 0. For an
empty candidate list write an empty `labels` object. Check that all query IDs and
candidate sets match the pool before finishing.
