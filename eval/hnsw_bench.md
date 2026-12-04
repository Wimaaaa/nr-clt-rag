2223 structural vectors (1536 dimensions), 236 questions (curated + external keys). Exact search is the reference. Times are server-side execution (EXPLAIN ANALYZE), without network.

| index | build | size | ef_search | top-10 overlap with exact | expected chunk lost from top 10 | recall@5 | median ms | p95 ms |
|---|---|---|---|---|---|---|---|---|
| exact | - | - | - | 1.000 | 0 | 0.919 | 13.15 | 13.93 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 10 | 0.886 | 27 | 0.818 | 0.33 | 0.48 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 20 | 0.926 | 19 | 0.847 | 0.43 | 0.63 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 40 | 0.946 | 15 | 0.864 | 0.59 | 0.84 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 100 | 0.963 | 8 | 0.886 | 0.96 | 1.33 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 200 | 0.987 | 3 | 0.907 | 1.45 | 2.07 |
| m=16, ef_construction=64 | 1.1 s | 17 MB | 400 | 0.996 | 1 | 0.915 | 2.06 | 3.07 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 10 | 0.934 | 16 | 0.856 | 0.47 | 0.70 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 20 | 0.963 | 7 | 0.894 | 0.59 | 0.90 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 40 | 0.978 | 3 | 0.907 | 0.78 | 1.20 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 100 | 0.990 | 1 | 0.915 | 1.26 | 1.80 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 200 | 0.998 | 0 | 0.919 | 1.84 | 2.51 |
| m=32, ef_construction=128 | 2.5 s | 17 MB | 400 | 0.999 | 0 | 0.919 | 2.64 | 3.66 |

Questions lost by the index (expected chunk in the exact top 10, not in the index's):

- m=16, ef_construction=64, ef_search 10: clt-rest-between-shifts, clt-unhealthy-premium, nr12-instruction-manual, clt-minimum-wage-value, nr11-sack-distance, nr11-sack-pile-height, clt-05, clt-07, clt-11, clt-13, clt-18, clt-33, nr10-14, nr10-23, nr11-02, nr11-03, nr11-06, nr11-09, nr11-12, nr11-16, nr11-18, nr12-annex-a-29, nr12-annex-b-03, nr12-annex-b-11, nr12-annex-b-26, nr12-body-04, nr12-body-30
- m=16, ef_construction=64, ef_search 20: clt-rest-between-shifts, clt-unhealthy-premium, nr12-instruction-manual, clt-minimum-wage-value, nr11-sack-distance, clt-07, clt-11, clt-13, clt-33, nr10-23, nr11-02, nr11-06, nr11-12, nr11-16, nr11-18, nr12-annex-a-29, nr12-annex-b-03, nr12-body-04, nr12-body-30
- m=16, ef_construction=64, ef_search 40: clt-rest-between-shifts, clt-unhealthy-premium, clt-minimum-wage-value, clt-07, clt-11, clt-13, clt-33, nr10-23, nr11-06, nr11-12, nr11-16, nr11-18, nr12-annex-a-29, nr12-body-04, nr12-body-30
- m=16, ef_construction=64, ef_search 100: clt-rest-between-shifts, clt-unhealthy-premium, clt-minimum-wage-value, clt-11, clt-13, nr11-16, nr12-annex-a-29, nr12-body-30
- m=16, ef_construction=64, ef_search 200: clt-11, nr11-16, nr12-body-30
- m=16, ef_construction=64, ef_search 400: nr12-body-30
- m=32, ef_construction=128, ef_search 10: clt-ctps-online, clt-minimum-wage-value, nr11-sack-pile-height, clt-07, clt-33, nr10-24, nr11-03, nr11-08, nr11-09, nr11-12, nr11-13, nr11-14, nr11-16, nr11-18, nr12-annex-a-04, nr12-body-04
- m=32, ef_construction=128, ef_search 20: clt-minimum-wage-value, clt-07, clt-33, nr10-24, nr11-14, nr11-16, nr11-18
- m=32, ef_construction=128, ef_search 40: clt-07, nr11-14, nr11-16
- m=32, ef_construction=128, ef_search 100: nr11-14
