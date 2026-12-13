# Advisor book results at `17c8bbb`

Measured on 13 December 2026 with the frozen [judgments](../../datasets/advisor_book/qrels/).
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
