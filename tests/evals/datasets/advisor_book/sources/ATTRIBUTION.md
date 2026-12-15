# Advisor book credits

| Source | License | Used for |
|---|---|---|
| [Sinabis GmbH](#sinabis-gmbh) 1M Synthetic PDF and DOCX | CC BY 4.0 | 18 personal statements and seven Office documents, edited |
| [Elasticsearch](#elasticsearch) v7.5.0 accounts.json | Apache 2.0 | Names, employers, emails and street lines of the last 15 clients |

## Sinabis GmbH

Adapted from [Sinabis 1M Synthetic PDF](https://huggingface.co/datasets/sinabis-group/sinabis-1m-synthetic-pdf/tree/92c46bb9a008cfb77cbfc9382fbf2ecfd434ded8)
and [Sinabis 1M Synthetic DOCX](https://huggingface.co/datasets/sinabis-group/sinabis-1m-synthetic-docx/tree/0bc53161c3ff0b89e36d858918fa008c1c8ea604)
by Sinabis GmbH under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
See [manifest.json](manifest.json) for ZIP URLs, original members and SHA-256 digests of the uncompressed files.

* 18 personal statements were assigned to fictional clients in the original cities. The holder blocks were rewritten, addresses localized and postal codes completed. The spelling of the surname Pawłowski is preserved.
* The ledgers were transcribed from Poppler layout extracts. Footers, issuer addresses and routing details were removed, broken headers and payees joined, dates and amounts normalized, signs made explicit, and running balances derived. Account references use only the last four digits. This also replaces the IT00 placeholder and conflicting Dutch bank codes. Amsterdam holiday postings moved to 27 December. The text keeps its own language. English labels recur across several countries.
* Seven Office extracts were edited and typeset again. Changes include personal recipients, employment and signature details, locations, dates, currencies and the advisory transition. The jobs and histories in the client notes were aligned with these documents.
* The adapted files were rendered, extracted, then also read with Vision or a column-wise Office parser. All Sinabis-derived text remains available under CC BY 4.0. No endorsement is implied.

## Elasticsearch

[Elasticsearch v7.5.0 accounts.json](https://github.com/elastic/elasticsearch/blob/v7.5.0/docs/src/test/resources/accounts.json)
under the [Apache License 2.0](Apache-2.0.txt).
The last 15 client records use selected fictional names, employer names, email addresses and street lines.
Localities were replaced, narratives supplied, and balances, demographics and indexing instructions discarded.
The source account numbers appear in client order in the manifest.

Upstream notice

Elasticsearch
Copyright 2009-2018 Elasticsearch

This product includes software developed by The Apache Software
Foundation (http://www.apache.org/).

This product includes software developed by
Joda.org (http://www.joda.org/).
