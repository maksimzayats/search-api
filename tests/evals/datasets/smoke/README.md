---
license: NOASSERTION
languages: [en, es]
size: {clients: 3, documents: 7, queries: 15}
sources: [own]
---

# Smoke

These examples come from the project README and controller tests. The summaries are
handwritten. Two payment records deliberately have null summaries. The twelve positive
queries use grade 2 for every relevant record. The three remaining cases cover one empty
result and two invalid requests. Extra query metadata preserves the expected HTTP
`status` and the `require_hit` assertions for the product examples.

This small dev fixture checks the pipeline at limit 3. It cannot estimate quality on a
large book. See [synthetic_v1](../synthetic_v1/) for the conversion command.
