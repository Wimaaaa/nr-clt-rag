Full-text normalization: 0. 30 questions; 11 paraphrase, 4 reference, 15 vocabulary

| strategy | mode | recall@5 | MRR@10 | tokens top 5 | recall paraphrase | recall reference | recall vocabulary |
|---|---|---|---|---|---|---|---|
| structural | vector | 0.80 | 0.72 | 863 | 0.82 | 0.25 | 0.93 |
| structural | fulltext | 0.40 | 0.32 | 1379 | 0.18 | 0.25 | 0.60 |
| structural | hybrid-no-refs | 0.73 | 0.57 | 1216 | 0.64 | 0.00 | 1.00 |
| structural | vector+refs | 0.90 | 0.84 | 862 | 0.82 | 1.00 | 0.93 |
| structural | hybrid | 0.87 | 0.70 | 1196 | 0.64 | 1.00 | 1.00 |
| fixed | vector | 0.80 | 0.64 | 1441 | 0.73 | 0.25 | 1.00 |
| fixed | fulltext | 0.50 | 0.30 | 1468 | 0.27 | 0.00 | 0.80 |
| fixed | hybrid-no-refs | 0.67 | 0.53 | 1455 | 0.64 | 0.00 | 0.87 |
| fixed | vector+refs | 0.90 | 0.76 | 1428 | 0.73 | 1.00 | 1.00 |
| fixed | hybrid | 0.80 | 0.66 | 1447 | 0.64 | 1.00 | 0.87 |

Rank of the first hit per question (`-`: not in the top 10). Columns: s = structural, f = fixed; v = vector, ft = fulltext, hn = hybrid-no-refs, vr = vector+refs, h = hybrid.

| question | kind | s.v | s.ft | s.hn | s.vr | s.h | f.v | f.ft | f.hn | f.vr | f.h |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nr12-applicability | vocabulary | 1 | - | 3 | 1 | 3 | 1 | 2 | 1 | 1 | 1 |
| nr12-emergency-stop | vocabulary | 1 | 2 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 |
| clt-sell-vacation | paraphrase | 1 | 7 | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| clt-overtime-limit | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 1 |
| clt-drunkenness | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| nr12-section-12-6 | reference | - | - | - | 1 | 1 | - | - | - | 1 | 1 |
| clt-lunch-break | paraphrase | 1 | - | 3 | 1 | 3 | 1 | - | 7 | 1 | 7 |
| clt-vacation-days | vocabulary | 1 | 1 | 1 | 1 | 1 | 5 | 4 | 4 | 5 | 4 |
| clt-night-premium | paraphrase | 1 | 1 | 1 | 1 | 1 | 1 | 6 | 1 | 1 | 1 |
| clt-notice-period | paraphrase | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| clt-salary-deduction | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 1 |
| clt-severance-deadline | vocabulary | 2 | - | 5 | 2 | 5 | 2 | - | 7 | 2 | 7 |
| clt-rest-between-shifts | paraphrase | 4 | - | 3 | 4 | 3 | - | - | 4 | - | 4 |
| clt-probation | vocabulary | 1 | 8 | 1 | 1 | 1 | 1 | 4 | 1 | 1 | 1 |
| clt-maternity-leave | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| clt-pregnant-dismissal | paraphrase | 4 | - | 8 | 4 | 8 | 3 | - | 9 | 3 | 9 |
| clt-unhealthy-premium | vocabulary | 1 | 7 | 3 | 1 | 3 | 2 | 4 | 4 | 2 | 4 |
| clt-home-office | paraphrase | 1 | - | 2 | 1 | 2 | 1 | - | 3 | 1 | 3 |
| clt-minor-night | paraphrase | 1 | - | 7 | 1 | 7 | 1 | 1 | 1 | 1 | 1 |
| clt-art-468 | reference | 4 | - | 8 | 1 | 1 | 5 | - | - | 1 | 1 |
| clt-59-paragraph-2 | reference | - | 3 | 6 | 1 | 1 | - | 10 | - | 1 | 1 |
| nr12-two-hand-control | vocabulary | 1 | 4 | 1 | 1 | 1 | 4 | 2 | 4 | 4 | 4 |
| nr12-machine-spacing | vocabulary | 1 | - | 4 | 1 | 4 | 1 | - | 2 | 1 | 2 |
| nr12-instruction-manual | paraphrase | 1 | - | 4 | 1 | 4 | 2 | - | 6 | 2 | 6 |
| nr12-training-before | paraphrase | 6 | - | 10 | 6 | 10 | 10 | - | 3 | 10 | 3 |
| nr12-chainsaw-training | vocabulary | 1 | 6 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr12-ladder-width | vocabulary | 8 | 2 | 1 | 8 | 1 | 1 | 3 | 1 | 1 | 1 |
| nr12-who-maintains | vocabulary | 1 | 3 | 1 | 1 | 1 | 1 | - | 8 | 1 | 8 |
| nr12-guards | paraphrase | - | - | - | - | - | - | - | - | - | - |
| nr12-annex-viii-2-7 | reference | - | 9 | - | 1 | 1 | - | - | - | 1 | 1 |
