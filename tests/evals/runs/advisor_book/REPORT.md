# Advisor book results

See [R2 validation](../../../../EVALS.md#r2-validation) for the comparison of
`cc129a5` and `7ef9f1b`, including the earlier negative failures and calibration overlap.

See [R1 validation](../../../../EVALS.md#r1-validation) for the 14 December comparison
of `e57a2f7` and `cc129a5`, including links to all four advisor runs.

## Earlier measurements

Measured on 13 December 2026 with the frozen [judgments](../../datasets/advisor_book/qrels/).
The default and no-reranker runs used `17c8bbb`. The [summary comparison](#summary-comparison)
adds two runs at `bc5aac3` with the same search code, harness, book and labels.
These are the tables printed by [the eval](../../test_advisor_book.py), with negative
counts below each. Latencies are for positive queries after warmup on an Apple M3 Pro.
See [EVALS.md](../../../../EVALS.md) for metric definitions and the comparison.

## clean · default

[Run JSON](clean__default@17c8bbb.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.22 | 0 | 1783 | 1932 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 0.31 | 0 | 1681 | 1784 |
| typo | 5 | 0.61 | 0.64 | 0.64 | 0.64 | 0.80 | 0.59 | 0.70 | 1 | 1780 | 1998 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.90 | 1.00 | 0 | 1858 | 2007 |
| description | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.78 | 1.00 | 0 | 1419 | 1863 |
| semantic | 14 | 0.38 | 0.45 | 0.45 | 0.45 | 0.57 | 0.44 | 0.89 | 6 | 1405 | 2078 |
| multilingual | 12 | 0.33 | 0.46 | 0.46 | 0.46 | 0.50 | 0.48 | 0.82 | 6 | 1620 | 2164 |
| document_type | 9 | 0.26 | 0.46 | 0.50 | 0.55 | 0.83 | 0.60 | 0.88 | 1 | 1618 | 1754 |
| scoped | 9 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.29 | 0 | 1431 | 1926 |
| ambiguous | 7 | 0.38 | 0.56 | 0.60 | 0.66 | 0.73 | 0.74 | 0.67 | 1 | 1727 | 1894 |
| identifier | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.94 | 0.83 | 0 | 1946 | 2147 |
| near_duplicate | 13 | 0.42 | 0.46 | 0.46 | 0.46 | 0.46 | 0.40 | 0.36 | 7 | 1843 | 2012 |
| long | 4 | 0.79 | 0.88 | 0.96 | 1.00 | 1.00 | 0.96 | 1.00 | 0 | 1513 | 1648 |
| table | 6 | 0.83 | 0.92 | 0.92 | 0.92 | 1.00 | 0.87 | 0.78 | 0 | 1925 | 1997 |
| **all** | 112 | 0.63 | 0.71 | 0.71 | 0.72 | 0.79 | 0.70 | 0.68 | 22 | 1722 | 2020 |

Negatives with no hits 8/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.35 | 0 | 1770 | 1972 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.56 | 0 | 1556 | 1858 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.87 | 0.29 | 1 | 1579 | 1764 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.78 | 1.00 | 1 | 1815 | 2011 |
| description | 5 | 0.80 | 1.00 | 1.00 | 1.00 | 0.90 | 0.80 | 0.87 | 0 | 1399 | 1678 |
| semantic | 16 | 0.33 | 0.37 | 0.39 | 0.39 | 0.59 | 0.42 | 0.92 | 6 | 1605 | 2063 |
| multilingual | 15 | 0.11 | 0.14 | 0.14 | 0.14 | 0.27 | 0.19 | 0.83 | 11 | 1515 | 2227 |
| document_type | 7 | 0.23 | 0.49 | 0.61 | 0.82 | 0.93 | 0.83 | 0.93 | 0 | 1347 | 1771 |
| scoped | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.85 | 0.57 | 1 | 1498 | 1902 |
| ambiguous | 4 | 0.13 | 0.37 | 0.49 | 0.58 | 0.62 | 0.67 | 0.80 | 1 | 1469 | 1706 |
| identifier | 9 | 0.61 | 0.61 | 0.61 | 0.61 | 0.67 | 0.60 | 1.00 | 3 | 1848 | 2085 |
| near_duplicate | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.34 | 0 | 1647 | 2063 |
| long | 11 | 0.77 | 0.86 | 0.95 | 0.95 | 0.89 | 0.84 | 0.84 | 1 | 1548 | 2277 |
| table | 6 | 0.55 | 0.65 | 0.72 | 0.72 | 0.83 | 0.75 | 0.83 | 1 | 1901 | 2186 |
| **all** | 108 | 0.57 | 0.64 | 0.67 | 0.68 | 0.74 | 0.67 | 0.74 | 26 | 1601 | 2117 |

Negatives with no hits 7/7

## ocr_mild · default

[Run JSON](ocr_mild__default@17c8bbb.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.22 | 0 | 1701 | 2071 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 0.31 | 0 | 1715 | 1780 |
| typo | 5 | 0.61 | 0.63 | 0.63 | 0.63 | 0.80 | 0.56 | 0.65 | 1 | 1483 | 1949 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.91 | 1.00 | 0 | 1775 | 1874 |
| description | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.78 | 1.00 | 0 | 1448 | 1944 |
| semantic | 14 | 0.38 | 0.45 | 0.45 | 0.45 | 0.57 | 0.44 | 0.96 | 6 | 1397 | 1866 |
| multilingual | 12 | 0.33 | 0.46 | 0.46 | 0.46 | 0.50 | 0.48 | 0.78 | 6 | 1516 | 2029 |
| document_type | 9 | 0.26 | 0.45 | 0.50 | 0.55 | 0.83 | 0.60 | 0.87 | 1 | 1490 | 1795 |
| scoped | 9 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.42 | 0 | 1407 | 1868 |
| ambiguous | 7 | 0.38 | 0.48 | 0.62 | 0.69 | 0.71 | 0.75 | 0.71 | 2 | 1700 | 1964 |
| identifier | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.94 | 0.86 | 0 | 1728 | 1885 |
| near_duplicate | 13 | 0.50 | 0.50 | 0.50 | 0.50 | 0.54 | 0.46 | 0.41 | 6 | 1908 | 2179 |
| long | 4 | 0.79 | 0.88 | 0.96 | 1.00 | 1.00 | 0.96 | 0.88 | 0 | 1716 | 1916 |
| table | 6 | 0.75 | 0.83 | 0.83 | 0.92 | 0.85 | 0.79 | 0.70 | 1 | 1565 | 1687 |
| **all** | 112 | 0.63 | 0.70 | 0.71 | 0.73 | 0.79 | 0.70 | 0.69 | 23 | 1663 | 1965 |

Negatives with no hits 8/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.35 | 0 | 1672 | 1954 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.56 | 0 | 1666 | 1809 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.86 | 0.29 | 1 | 1776 | 1990 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.78 | 1.00 | 1 | 1775 | 1848 |
| description | 5 | 0.80 | 1.00 | 1.00 | 1.00 | 0.90 | 0.83 | 0.87 | 0 | 1431 | 1564 |
| semantic | 16 | 0.33 | 0.36 | 0.38 | 0.38 | 0.56 | 0.42 | 0.90 | 7 | 1501 | 1879 |
| multilingual | 15 | 0.11 | 0.15 | 0.15 | 0.15 | 0.27 | 0.20 | 0.73 | 11 | 1620 | 1951 |
| document_type | 7 | 0.23 | 0.49 | 0.61 | 0.82 | 0.93 | 0.83 | 0.93 | 0 | 1421 | 1637 |
| scoped | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.85 | 0.54 | 1 | 1651 | 1969 |
| ambiguous | 4 | 0.16 | 0.44 | 0.51 | 0.61 | 0.88 | 0.73 | 0.86 | 0 | 1540 | 1801 |
| identifier | 9 | 0.50 | 0.50 | 0.50 | 0.50 | 0.56 | 0.49 | 0.71 | 4 | 1707 | 1889 |
| near_duplicate | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.34 | 0 | 1816 | 1825 |
| long | 11 | 0.68 | 0.82 | 0.91 | 0.91 | 0.80 | 0.78 | 0.82 | 2 | 1584 | 2383 |
| table | 6 | 0.55 | 0.65 | 0.69 | 0.69 | 0.83 | 0.74 | 0.84 | 1 | 1696 | 2198 |
| **all** | 108 | 0.56 | 0.63 | 0.65 | 0.67 | 0.72 | 0.66 | 0.71 | 28 | 1626 | 1969 |

Negatives with no hits 7/7

## ocr_bad · default

[Run JSON](ocr_bad__default@17c8bbb.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.22 | 0 | 1913 | 2001 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 0.31 | 0 | 1765 | 2122 |
| typo | 5 | 0.61 | 0.63 | 0.63 | 0.63 | 0.80 | 0.56 | 0.65 | 1 | 1568 | 2209 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.91 | 1.00 | 0 | 1893 | 2219 |
| description | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.78 | 1.00 | 0 | 1505 | 1887 |
| semantic | 14 | 0.34 | 0.41 | 0.41 | 0.41 | 0.50 | 0.40 | 0.91 | 7 | 1448 | 1858 |
| multilingual | 12 | 0.33 | 0.46 | 0.46 | 0.46 | 0.50 | 0.48 | 0.79 | 6 | 1668 | 1856 |
| document_type | 9 | 0.25 | 0.43 | 0.46 | 0.54 | 0.72 | 0.56 | 0.87 | 2 | 1426 | 1757 |
| scoped | 9 | 0.89 | 1.00 | 1.00 | 1.00 | 0.94 | 0.95 | 0.41 | 0 | 1676 | 1921 |
| ambiguous | 7 | 0.38 | 0.48 | 0.62 | 0.76 | 0.67 | 0.76 | 0.74 | 3 | 1780 | 1945 |
| identifier | 7 | 0.79 | 0.86 | 0.86 | 0.86 | 0.86 | 0.86 | 0.70 | 1 | 1814 | 2314 |
| near_duplicate | 13 | 0.35 | 0.42 | 0.42 | 0.42 | 0.41 | 0.41 | 0.39 | 7 | 1854 | 2015 |
| long | 4 | 0.54 | 0.62 | 0.71 | 0.75 | 0.75 | 0.71 | 0.75 | 1 | 1499 | 1848 |
| table | 6 | 0.83 | 0.92 | 0.92 | 1.00 | 1.00 | 0.91 | 0.68 | 0 | 1753 | 2552 |
| **all** | 112 | 0.59 | 0.68 | 0.69 | 0.71 | 0.74 | 0.67 | 0.66 | 28 | 1735 | 2094 |

Negatives with no hits 8/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.35 | 0 | 1902 | 2523 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.56 | 0 | 1790 | 2381 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.86 | 0.29 | 1 | 1810 | 2181 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.78 | 1.00 | 1 | 1828 | 1896 |
| description | 5 | 0.80 | 1.00 | 1.00 | 1.00 | 0.90 | 0.83 | 0.85 | 0 | 1388 | 1641 |
| semantic | 16 | 0.39 | 0.42 | 0.44 | 0.44 | 0.62 | 0.47 | 0.89 | 6 | 1539 | 1896 |
| multilingual | 15 | 0.11 | 0.15 | 0.15 | 0.15 | 0.27 | 0.20 | 0.69 | 11 | 1644 | 1997 |
| document_type | 7 | 0.23 | 0.49 | 0.61 | 0.82 | 0.93 | 0.83 | 0.93 | 0 | 1501 | 1726 |
| scoped | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.85 | 0.52 | 1 | 1781 | 2118 |
| ambiguous | 4 | 0.16 | 0.39 | 0.51 | 0.61 | 0.88 | 0.72 | 0.86 | 0 | 1565 | 1779 |
| identifier | 9 | 0.61 | 0.61 | 0.61 | 0.61 | 0.67 | 0.60 | 0.86 | 3 | 1751 | 2527 |
| near_duplicate | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.50 | 0 | 1732 | 1808 |
| long | 11 | 0.86 | 0.91 | 0.91 | 0.91 | 0.91 | 0.88 | 0.93 | 1 | 1555 | 1877 |
| table | 6 | 0.55 | 0.65 | 0.67 | 0.67 | 0.83 | 0.72 | 0.84 | 1 | 1691 | 1873 |
| **all** | 108 | 0.59 | 0.65 | 0.67 | 0.68 | 0.75 | 0.69 | 0.73 | 25 | 1673 | 2118 |

Negatives with no hits 7/7

## clean · no_reranker

[Run JSON](clean__no_reranker@17c8bbb.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 0.11 | 0 | 13 | 15 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | 0.14 | 0 | 12 | 15 |
| typo | 5 | 0.60 | 0.63 | 0.64 | 0.67 | 0.70 | 0.59 | 0.16 | 1 | 11 | 12 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.91 | 0.34 | 0 | 17 | 28 |
| description | 7 | 0.71 | 0.93 | 1.00 | 1.00 | 0.90 | 0.88 | 0.27 | 0 | 15 | 17 |
| semantic | 14 | 0.30 | 0.45 | 0.57 | 0.61 | 0.55 | 0.51 | 0.18 | 4 | 14 | 16 |
| multilingual | 12 | 0.09 | 0.29 | 0.35 | 0.49 | 0.36 | 0.38 | 0.17 | 7 | 16 | 20 |
| document_type | 9 | 0.09 | 0.46 | 0.47 | 0.64 | 0.60 | 0.54 | 0.33 | 3 | 15 | 16 |
| scoped | 9 | 0.89 | 1.00 | 1.00 | 1.00 | 0.94 | 0.94 | 0.10 | 0 | 13 | 16 |
| ambiguous | 7 | 0.38 | 0.50 | 0.56 | 0.71 | 0.67 | 0.77 | 0.59 | 2 | 14 | 16 |
| identifier | 7 | 0.43 | 0.79 | 0.86 | 1.00 | 0.66 | 0.75 | 0.13 | 1 | 15 | 17 |
| near_duplicate | 13 | 0.08 | 0.23 | 0.27 | 0.46 | 0.17 | 0.22 | 0.12 | 10 | 13 | 14 |
| long | 4 | 0.29 | 0.38 | 0.71 | 1.00 | 0.58 | 0.66 | 0.25 | 2 | 13 | 13 |
| table | 6 | 0.75 | 0.83 | 0.83 | 0.92 | 0.85 | 0.81 | 0.22 | 1 | 14 | 17 |
| **all** | 112 | 0.47 | 0.63 | 0.68 | 0.77 | 0.66 | 0.65 | 0.21 | 31 | 14 | 17 |

Negatives with no hits 0/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.99 | 0.15 | 0 | 16 | 19 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.12 | 0 | 13 | 14 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.86 | 0.12 | 1 | 12 | 14 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.80 | 0.18 | 1 | 16 | 19 |
| description | 5 | 0.80 | 0.80 | 1.00 | 1.00 | 0.85 | 0.88 | 0.22 | 1 | 16 | 17 |
| semantic | 16 | 0.19 | 0.44 | 0.53 | 0.68 | 0.45 | 0.48 | 0.18 | 6 | 14 | 17 |
| multilingual | 15 | 0.17 | 0.32 | 0.33 | 0.42 | 0.38 | 0.37 | 0.17 | 8 | 14 | 17 |
| document_type | 7 | 0.31 | 0.49 | 0.63 | 0.84 | 1.00 | 0.88 | 0.66 | 0 | 15 | 16 |
| scoped | 8 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.96 | 0.11 | 0 | 14 | 19 |
| ambiguous | 4 | 0.17 | 0.50 | 0.64 | 0.68 | 1.00 | 0.87 | 0.80 | 0 | 11 | 14 |
| identifier | 9 | 0.50 | 0.56 | 0.67 | 0.78 | 0.59 | 0.62 | 0.09 | 4 | 16 | 17 |
| near_duplicate | 3 | 0.67 | 1.00 | 1.00 | 1.00 | 0.83 | 0.88 | 0.10 | 0 | 13 | 14 |
| long | 11 | 0.68 | 0.82 | 1.00 | 1.00 | 0.81 | 0.81 | 0.13 | 2 | 12 | 15 |
| table | 6 | 0.35 | 0.57 | 0.78 | 0.85 | 0.67 | 0.66 | 0.20 | 1 | 13 | 15 |
| **all** | 108 | 0.54 | 0.66 | 0.74 | 0.81 | 0.73 | 0.72 | 0.20 | 24 | 14 | 17 |

Negatives with no hits 0/7

## Twenty test failures

For each [query](../../datasets/advisor_book/queries.jsonl) below, I compared the
[grade 2 targets](../../datasets/advisor_book/qrels/test.tsv) in the
[profiles](../../datasets/advisor_book/clients.jsonl) and
[documents](../../datasets/advisor_book/corpus/clean.jsonl) with the
[clean response](clean__default@17c8bbb.json). IDs omit the `advisor_book-` prefix.
Fusion rank is the first wanted hit in the [clean run without reranking](clean__no_reranker@17c8bbb.json).
A dash means none in the returned ten or fewer hits.

The API omits discarded scores. For the numbers below I separately rescored each target
chunk with the unchanged local reranker, using the title and [recorded summary](../../datasets/advisor_book/summaries/clean.json)
as in search. “Best” means the highest score across those chunks. Search scores only
one chunk per document. It drops scores below 0.03, and scores below 0.10 must reach
a quarter of the best document score. These are diagnoses based on two fresh ingests,
where tied candidates can change order.

| ID | Query | Fusion rank | Likely cause and observed result |
|---|---|---:|---|
| q037 | `pasport` | — | Retrieval missed all seven passports despite replay scores above 0.12. The typo matched only Sara Bellandi, a “Transport planner”, by trigram. |
| q049 | `who is at optyk` | — | Client retrieval missed Lynn Tran. Optyk occurs in her email and description, but the whole question failed the trigram cutoff. No hits. |
| q065 | `proof of income` | — | Neither run retrieved a payslip. Hartwell’s fund income voucher led the five default hits. It arguably proves income but gets grade 1. |
| q069 | `who keeps going into the red` | — | Retrieval missed Bellandi’s negative balances and overdraft review for the idiom “in the red”. Neither would clear the cutoff. No hits. |
| q071 | `money set aside for a child's education` | 2 | Trigrams missed Pugh’s college savings profile. His tuition reserve policy peaked at 0.0231 on replay, below the cutoff. No hits. |
| q080 | `Patenkinder` | — | Client retrieval could not match the German word to “godchildren” in Lisa Küster’s profile. No hits. |
| q081 | `loft conversion quote` | 6 | Björn’s profile and loan schedule came back. His German note on the missing scaffolding scored 0.030, too weak beside the loan’s 0.524. |
| q083 | `moving house postponed` | — | Retrieval missed Alessia’s Italian note on delaying her move. Its summary describes staying in Verona and replay scored 0.002. No hits. |
| q102 | `bellandi overdraft` | 1 | Only Bellandi’s lease came back. Her statement fell out after ranking first in fusion. Three of four chunks scored below 0.03 on replay. |
| q125 | `tenant allowed to work from home` | 3 | Delaunay’s lease permits a home office. Even its best chunk scored 0.026, below the cutoff. No hits. |
| q126 | `electric car charging at the flat` | — | Retrieval missed Bär’s lease. It mentions a metered charging point but leaves the car implicit, making the label debatable. No hits. |
| q132 | `small pension pots merged` | 1 | Only Laura’s plan to consolidate appeared. Lisa’s statement records two benefits actually combined in 2023 but scored at most 0.007. |
| q141 | `account ending 4861` | — | Retrieval missed Küster’s statement despite 4861 in the header and English summary. Both chunks scored above 0.99 on replay. No hits. |
| q145 | `order 27122041` | — | Retrieval missed Hähnel’s German refund entry. The chunk with the order number scored 0.965 on replay. No hits. |
| q147 | `gross interest 606 eur` | 4 | Hähnel’s certificate totals 606,00 and its summary gives gross interest in English. Its score of 0.028 fell short. No hits. |
| q179 | `notice period léa dumont-faure` | 1 | Léa’s contract with the notice table fell from first to fourth behind her tax certificate, loan schedule and client profile. |
| q193 | `how many orchid species did he look after` | 5 | Winterfeld’s reference lists 15 under “Epiphytische Orchideen-Bestände”. Its best chunk scored 0.009, below the cutoff. No hits. |
| q198 | `léa trial period` | 1 | Léa’s French contract specifies a four-month `période d'essai`. Fusion ranked it first but even the best chunk scored below 0.015. No hits. |
| q201 | `cash withdrawal in freiburg` | 3 | Only one of three German statements reached the diagnostic top ten. Two of its three chunks scored below the cutoff. No hits. |
| q202 | `money paid back by johanna hoffmann` | — | Retrieval missed the €260 “Johanna Hoffmann Rückzahlung” entry in Küster’s statement. Only Hannah’s unrelated holiday reimbursement came back. |

## Summary comparison

We repeated the clean and bad OCR runs without summaries. This removes the summary
from both the embedding input and the reranker input. All 470 additional searches
succeeded with no reranker timeouts. To repeat the two runs, use

```sh
SEARCH_API_BENCHMARK_VARIANT=no_summaries uv run pytest -m eval -s -q tests/evals/test_advisor_book.py -k 'clean or ocr_bad'
```

### Does the effect of noise depend on summaries?

Each row compares the same positive test queries. The first two pairs of columns give
nDCG@10 on clean and bad text. Δ is bad minus clean. The [harness](../../harness/metrics.py)
runs a two-sided paired t-test by query ID. The final pair of columns gives the extra
gain from summaries on bad text, calculated as Δ with summaries minus Δ without.
We applied the same paired t-test to the two sets of per-query changes. A positive
difference would be consistent with summaries mitigating damage. Differences use
unrounded scores. Group tests are exploratory, with small samples and no correction
for multiple comparisons.

| Group | n | Clean without | Bad without | Δ | p | Clean with | Bad with | Δ | p | Extra gain | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **All** | 108 | 0.620 | 0.624 | +0.004 | 0.729 | 0.671 | 0.685 | +0.014 | 0.279 | +0.010 | 0.574 |
| **L1** | 56 | 0.668 | 0.670 | +0.002 | 0.246 | 0.703 | 0.708 | +0.005 | 0.254 | +0.003 | 0.519 |
| **L2** | 52 | 0.568 | 0.574 | +0.006 | 0.799 | 0.636 | 0.660 | +0.024 | 0.376 | +0.018 | 0.638 |
| exact_name | 4 | 0.977 | 0.972 | -0.005 | 0.391 | 0.967 | 0.972 | +0.005 | 0.391 | +0.010 | 0.182 |
| partial | 7 | 0.975 | 0.975 | +0.000 | 1.000 | 0.970 | 0.975 | +0.005 | 0.356 | +0.005 | 0.356 |
| typo | 8 | 0.864 | 0.866 | +0.002 | 0.351 | 0.866 | 0.861 | -0.005 | 0.351 | -0.007 | 0.351 |
| email_domain | 5 | 0.776 | 0.776 | +0.000 | 1.000 | 0.776 | 0.776 | +0.000 | 1.000 | +0.000 | 1.000 |
| description | 5 | 0.838 | 0.838 | +0.000 | 1.000 | 0.802 | 0.826 | +0.024 | 0.374 | +0.024 | 0.374 |
| semantic | 16 | 0.267 | 0.327 | +0.060 | 0.180 | 0.417 | 0.474 | +0.057 | 0.424 | -0.003 | 0.973 |
| multilingual | 15 | 0.110 | 0.111 | +0.002 | 0.334 | 0.188 | 0.195 | +0.007 | 0.334 | +0.006 | 0.334 |
| document_type | 7 | 0.800 | 0.800 | +0.000 | 1.000 | 0.825 | 0.825 | +0.000 | 1.000 | +0.000 | 1.000 |
| scoped | 8 | 0.872 | 0.884 | +0.011 | 0.351 | 0.853 | 0.853 | +0.000 | 1.000 | -0.011 | 0.351 |
| ambiguous | 4 | 0.701 | 0.707 | +0.006 | 0.474 | 0.674 | 0.722 | +0.048 | 0.470 | +0.041 | 0.548 |
| identifier | 9 | 0.493 | 0.493 | +0.000 | 1.000 | 0.604 | 0.604 | +0.000 | 1.000 | +0.000 | 1.000 |
| near_duplicate | 3 | 0.667 | 0.667 | +0.000 | 1.000 | 1.000 | 1.000 | +0.000 | 1.000 | +0.000 | 1.000 |
| long | 11 | 0.837 | 0.746 | -0.091 | 0.341 | 0.838 | 0.878 | +0.040 | 0.638 | +0.130 | 0.299 |
| table | 6 | 0.719 | 0.775 | +0.056 | 0.205 | 0.753 | 0.715 | -0.038 | 0.180 | -0.094 | 0.193 |

### What changes when summaries are included?

Arrows show clean → bad OCR within each pipeline. The last four columns measure
the nDCG@10 gain from adding summaries within each corpus and its paired p-value.
All seven negative test queries returned nothing in all four conditions.

| Group | n | Recall@10 without | Recall@10 with | Failed without | Failed with | Clean gain | p | Bad gain | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **All** | 108 | 0.614 → 0.618 | 0.683 → 0.685 | 34 → 33 | 26 → 25 | +0.051 | 0.027 | +0.061 | 0.013 |
| **L1** | 56 | 0.664 → 0.664 | 0.719 → 0.721 | 14 → 14 | 12 → 11 | +0.035 | 0.116 | +0.038 | 0.078 |
| **L2** | 52 | 0.560 → 0.569 | 0.643 → 0.647 | 20 → 19 | 14 → 14 | +0.068 | 0.102 | +0.086 | 0.061 |
| exact_name | 4 | 1.000 → 1.000 | 1.000 → 1.000 | 0 → 0 | 0 → 0 | -0.010 | 0.391 | 0.000 | 0.968 |
| partial | 7 | 1.000 → 1.000 | 1.000 → 1.000 | 0 → 0 | 0 → 0 | -0.005 | 0.356 | +0.000 | 1.000 |
| typo | 8 | 0.875 → 0.875 | 0.875 → 0.875 | 1 → 1 | 1 → 1 | +0.002 | 0.836 | -0.005 | 0.351 |
| email_domain | 5 | 0.800 → 0.800 | 0.800 → 0.800 | 1 → 1 | 1 → 1 | +0.000 | 1.000 | +0.000 | 1.000 |
| description | 5 | 1.000 → 1.000 | 1.000 → 1.000 | 0 → 0 | 0 → 0 | -0.036 | 0.374 | -0.012 | 0.374 |
| semantic | 16 | 0.208 → 0.271 | 0.385 → 0.438 | 11 → 9 | 6 → 6 | +0.150 | 0.173 | +0.147 | 0.096 |
| multilingual | 15 | 0.039 → 0.039 | 0.144 → 0.153 | 13 → 13 | 11 → 11 | +0.078 | 0.147 | +0.084 | 0.128 |
| document_type | 7 | 0.803 → 0.803 | 0.823 → 0.823 | 0 → 0 | 0 → 0 | +0.025 | 0.274 | +0.025 | 0.274 |
| scoped | 8 | 0.875 → 0.875 | 0.875 → 0.875 | 1 → 1 | 1 → 1 | -0.019 | 0.351 | -0.030 | 0.351 |
| ambiguous | 4 | 0.556 → 0.556 | 0.583 → 0.606 | 0 → 0 | 1 → 0 | -0.027 | 0.728 | +0.015 | 0.391 |
| identifier | 9 | 0.500 → 0.500 | 0.611 → 0.611 | 4 → 4 | 3 → 3 | +0.111 | 0.347 | +0.111 | 0.347 |
| near_duplicate | 3 | 0.667 → 0.667 | 1.000 → 1.000 | 1 → 1 | 0 → 0 | +0.333 | 0.423 | +0.333 | 0.423 |
| long | 11 | 0.909 → 0.818 | 0.955 → 0.909 | 1 → 2 | 1 → 1 | +0.001 | 0.982 | +0.132 | 0.364 |
| table | 6 | 0.674 → 0.750 | 0.715 → 0.667 | 1 → 1 | 1 → 1 | +0.034 | 0.363 | -0.059 | 0.363 |

On both corpora, adding summaries brought ten queries into the top three and took
two out. On long documents the estimated extra gain was +0.130 (11 queries, p = 0.299).
On table queries it was −0.094 (six queries, p = 0.193). Neither group gives a clear
answer. The [review pool](../../datasets/advisor_book/annotations/pool.jsonl) missed
12 of 243 positive hits on clean and 11 of 244 on bad without summaries, versus 2 of
267 for each default run. Unlisted pairs count as zero.

### Checking the recovered queries

Of the ten bad OCR queries that recovered with summaries, four had an unchanged short
record in first place. We checked all six whose first hit was a noisy document.
Five also failed on clean without summaries. Only q172 passed on clean without
summaries and failed on bad without them.

We compared the [clean text](../../datasets/advisor_book/corpus/clean.jsonl),
[noisy text](../../datasets/advisor_book/corpus/ocr_bad.jsonl) and
[recorded summaries](../../datasets/advisor_book/summaries/ocr_bad.json).
For each first hit we rebuilt every passage and matched its reranker score to the
[default response](ocr_bad__default@17c8bbb.json) within 0.00001. Each match was unique.
Scores below replay **that same chunk** without → with the summary. The
[run without summaries](ocr_bad__no_summaries@bc5aac3.json) could retrieve a different
chunk or miss the document entirely. Its responses omit rejected candidates.

| Query | Wanted first hit | Same chunk score | What the summary supplied |
|---|---|---:|---|
| q150 `rent 1640` | `d-013-tenancy_agreement` | 0.983 → 0.988 | The Office parse separated “Monthly rent” from “EUR 1640”. The summary reconnected them but retained the serial date 44958. The passage already scored highly on its own. |
| q157 `lisa's april statement` | `d-001-bank_statement` | 0.080 → 0.913 | Vision kept Lisa Küster, April 2018 and “Kontoauszug”. The summary called it a “current account statement” in English. |
| q172 `callable bonds not allowed` | `d-042-investment_policy` | 0.908 → 0.960 | Both parses say “Avoid callable bonds”. The summary never mentions bonds. The recovery cannot be attributed to replacing missing words. |
| q179 `notice period léa dumont-faure` | `d-020-employment_contract` | 0.044 → 0.741 | The matching chunk names Léa. The notice table survives later under “préavis”. The summary brought “notice terms” into the first chunk without giving the duration. |
| q196 `interest certificate 2025` | `d-020-tax_certificate` | 0.394 → 0.996 | The French certificate retained “intérêts bruts” and 2025. The summary supplied “annual interest certificate” in English. |
| q199 `work reference for the botanist` | `d-021-reference_letter` | 0.007 → 0.901 | The title retained “Arbeitszeugnis” and the chunk retained “Botanik-Experte”. The summary supplied “employment reference” in English. |

Only q157 and q172 involved scanned PDFs. The other four used the simulated bad Office
parse. We found evidence of translation, context from other chunks and one restored
table relationship. None of these six required a word erased by OCR.

## clean · no_summaries

[Run JSON](clean__no_summaries@bc5aac3.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.22 | 0 | 1350 | 1803 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.95 | 0.33 | 0 | 1265 | 1328 |
| typo | 5 | 0.61 | 0.63 | 0.63 | 0.63 | 0.80 | 0.56 | 0.67 | 1 | 1308 | 1942 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.85 | 1.00 | 0 | 1298 | 1956 |
| description | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.80 | 1.00 | 0 | 1107 | 1295 |
| semantic | 14 | 0.40 | 0.47 | 0.47 | 0.47 | 0.57 | 0.45 | 0.89 | 6 | 1004 | 1452 |
| multilingual | 12 | 0.10 | 0.10 | 0.14 | 0.14 | 0.25 | 0.19 | 0.69 | 9 | 1298 | 1388 |
| document_type | 9 | 0.25 | 0.35 | 0.38 | 0.42 | 0.59 | 0.45 | 0.83 | 3 | 1035 | 1292 |
| scoped | 9 | 0.89 | 0.89 | 0.89 | 0.89 | 0.89 | 0.89 | 0.45 | 1 | 1090 | 1481 |
| ambiguous | 7 | 0.45 | 0.56 | 0.68 | 0.77 | 0.81 | 0.79 | 0.72 | 1 | 1375 | 1892 |
| identifier | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.94 | 0.93 | 0 | 1416 | 1835 |
| near_duplicate | 13 | 0.27 | 0.38 | 0.38 | 0.38 | 0.33 | 0.32 | 0.32 | 8 | 1308 | 1842 |
| long | 4 | 0.54 | 0.62 | 0.71 | 0.75 | 0.75 | 0.71 | 0.75 | 1 | 1042 | 1127 |
| table | 6 | 0.75 | 0.83 | 0.92 | 1.00 | 0.87 | 0.82 | 0.81 | 1 | 1211 | 1457 |
| **all** | 112 | 0.57 | 0.63 | 0.65 | 0.67 | 0.71 | 0.63 | 0.68 | 31 | 1273 | 1823 |

Negatives with no hits 8/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.35 | 0 | 1477 | 1951 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.56 | 0 | 1289 | 1999 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.86 | 0.41 | 1 | 1281 | 1995 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.78 | 1.00 | 1 | 1271 | 1360 |
| description | 5 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.84 | 0.85 | 0 | 1339 | 1918 |
| semantic | 16 | 0.21 | 0.21 | 0.21 | 0.21 | 0.31 | 0.27 | 0.81 | 11 | 1043 | 1888 |
| multilingual | 15 | 0.04 | 0.04 | 0.04 | 0.04 | 0.13 | 0.11 | 0.88 | 13 | 1352 | 1971 |
| document_type | 7 | 0.31 | 0.45 | 0.59 | 0.80 | 1.00 | 0.80 | 0.87 | 0 | 1021 | 1132 |
| scoped | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.87 | 0.67 | 1 | 1210 | 1935 |
| ambiguous | 4 | 0.16 | 0.39 | 0.46 | 0.56 | 0.88 | 0.70 | 0.86 | 0 | 1095 | 1357 |
| identifier | 9 | 0.50 | 0.50 | 0.50 | 0.50 | 0.56 | 0.49 | 0.71 | 4 | 1345 | 1966 |
| near_duplicate | 3 | 0.67 | 0.67 | 0.67 | 0.67 | 0.67 | 0.67 | 0.50 | 1 | 1073 | 1341 |
| long | 11 | 0.86 | 0.91 | 0.91 | 0.91 | 0.91 | 0.84 | 0.91 | 1 | 1095 | 1928 |
| table | 6 | 0.55 | 0.65 | 0.67 | 0.67 | 0.83 | 0.72 | 0.83 | 1 | 1270 | 1454 |
| **all** | 108 | 0.55 | 0.58 | 0.60 | 0.61 | 0.68 | 0.62 | 0.74 | 34 | 1248 | 1951 |

Negatives with no hits 7/7

## ocr_bad · no_summaries

[Run JSON](ocr_bad__no_summaries@bc5aac3.json)

### Dev

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.22 | 0 | 1314 | 2025 |
| partial | 5 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.94 | 0.33 | 0 | 1232 | 1329 |
| typo | 5 | 0.61 | 0.61 | 0.61 | 0.61 | 0.80 | 0.54 | 0.57 | 1 | 1340 | 1771 |
| email_domain | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | 1.00 | 0 | 1301 | 1753 |
| description | 7 | 0.86 | 0.93 | 0.93 | 0.93 | 1.00 | 0.80 | 1.00 | 0 | 1263 | 1854 |
| semantic | 14 | 0.43 | 0.51 | 0.51 | 0.51 | 0.57 | 0.47 | 0.89 | 6 | 1057 | 1416 |
| multilingual | 12 | 0.10 | 0.18 | 0.18 | 0.18 | 0.29 | 0.23 | 0.79 | 8 | 1234 | 1453 |
| document_type | 9 | 0.26 | 0.35 | 0.37 | 0.41 | 0.67 | 0.45 | 0.78 | 3 | 986 | 1760 |
| scoped | 9 | 0.89 | 0.89 | 0.89 | 0.89 | 0.89 | 0.89 | 0.38 | 1 | 1058 | 1519 |
| ambiguous | 7 | 0.38 | 0.48 | 0.60 | 0.67 | 0.66 | 0.71 | 0.71 | 3 | 1286 | 1936 |
| identifier | 7 | 0.86 | 0.86 | 0.86 | 0.86 | 1.00 | 0.89 | 0.86 | 0 | 1350 | 1836 |
| near_duplicate | 13 | 0.42 | 0.50 | 0.50 | 0.50 | 0.49 | 0.45 | 0.52 | 6 | 1444 | 1978 |
| long | 4 | 0.54 | 0.88 | 0.96 | 1.00 | 0.88 | 0.86 | 0.88 | 0 | 1112 | 1429 |
| table | 6 | 0.75 | 0.83 | 0.83 | 0.83 | 0.83 | 0.76 | 0.81 | 1 | 1267 | 1825 |
| **all** | 112 | 0.59 | 0.65 | 0.67 | 0.68 | 0.73 | 0.64 | 0.69 | 29 | 1267 | 1854 |

Negatives with no hits 8/8

### Test

| Group | Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_name | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.97 | 0.35 | 0 | 1555 | 1878 |
| partial | 7 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.63 | 0 | 1270 | 1792 |
| typo | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.87 | 0.43 | 1 | 1215 | 1843 |
| email_domain | 5 | 0.70 | 0.80 | 0.80 | 0.80 | 0.80 | 0.78 | 1.00 | 1 | 1352 | 1554 |
| description | 5 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.84 | 0.85 | 0 | 1377 | 1855 |
| semantic | 16 | 0.24 | 0.27 | 0.27 | 0.27 | 0.41 | 0.33 | 0.85 | 9 | 1065 | 1454 |
| multilingual | 15 | 0.04 | 0.04 | 0.04 | 0.04 | 0.13 | 0.11 | 0.75 | 13 | 1384 | 1877 |
| document_type | 7 | 0.31 | 0.45 | 0.59 | 0.80 | 1.00 | 0.80 | 0.86 | 0 | 1012 | 1177 |
| scoped | 8 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.88 | 0.73 | 1 | 1275 | 1984 |
| ambiguous | 4 | 0.16 | 0.44 | 0.51 | 0.56 | 0.88 | 0.71 | 0.88 | 0 | 1085 | 1289 |
| identifier | 9 | 0.50 | 0.50 | 0.50 | 0.50 | 0.56 | 0.49 | 1.00 | 4 | 1276 | 1848 |
| near_duplicate | 3 | 0.67 | 0.67 | 0.67 | 0.67 | 0.67 | 0.67 | 0.38 | 1 | 1078 | 1354 |
| long | 11 | 0.77 | 0.82 | 0.82 | 0.82 | 0.82 | 0.75 | 0.83 | 2 | 1129 | 1848 |
| table | 6 | 0.55 | 0.65 | 0.72 | 0.75 | 0.83 | 0.77 | 0.83 | 1 | 1301 | 1656 |
| **all** | 108 | 0.55 | 0.58 | 0.60 | 0.62 | 0.69 | 0.62 | 0.75 | 33 | 1209 | 1855 |

Negatives with no hits 7/7
