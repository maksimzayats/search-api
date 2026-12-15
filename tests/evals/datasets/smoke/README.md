---
license: NOASSERTION
languages: [en, es]
size: {clients: 3, documents: 7, queries: 15}
sources: [own]
---

# Smoke

The 15 smallest checks of the search pipeline, at limit 3.

**Next:** Run it:

```sh
uv run pytest -m slow -s -q tests/evals/test_smoke.py
```

| Cases | What they check |
|---:|---|
| 12 | Positive queries, including the two product examples, which must return a hit |
| 1 | A query that must return nothing |
| 2 | Invalid requests that must return HTTP 422 |

**Note:** This small dev fixture cannot estimate quality on a large book.

<details>
<summary>Where the data comes from</summary>

- The examples come from the project README and controller tests.
- The summaries are handwritten. Two payment records deliberately have null summaries.
- The twelve positive queries use grade 2 for every relevant record.
- Extra query metadata keeps the expected HTTP `status` and the `require_hit` assertions for
  the product examples.
- See [synthetic_v1](../synthetic_v1/) for the conversion command that rebuilds this folder.

</details>
