Full-text normalization: 0. 39 questions; 1 absent, 1 annex-general, 13 paraphrase, 4 reference, 20 vocabulary

| strategy | mode | recall@5 | MRR@10 | tokens top 5 | recall absent | recall annex-general | recall paraphrase | recall reference | recall vocabulary |
|---|---|---|---|---|---|---|---|---|---|
| structural | vector | 0.79 | 0.72 | 832 | 1.00 | 0.00 | 0.77 | 0.25 | 0.95 |
| structural | fulltext | 0.41 | 0.32 | 1352 | 0.00 | 0.00 | 0.23 | 0.25 | 0.60 |
| structural | hybrid-no-refs | 0.74 | 0.57 | 1131 | 1.00 | 0.00 | 0.62 | 0.00 | 1.00 |
| structural | vector+refs | 0.87 | 0.82 | 831 | 1.00 | 0.00 | 0.77 | 1.00 | 0.95 |
| structural | hybrid | 0.85 | 0.67 | 1114 | 1.00 | 0.00 | 0.62 | 1.00 | 1.00 |
| fixed | vector | 0.79 | 0.66 | 1439 | 1.00 | 0.00 | 0.69 | 0.25 | 1.00 |
| fixed | fulltext | 0.51 | 0.33 | 1466 | 1.00 | 0.00 | 0.31 | 0.00 | 0.75 |
| fixed | hybrid-no-refs | 0.74 | 0.54 | 1447 | 1.00 | 0.00 | 0.77 | 0.00 | 0.90 |
| fixed | vector+refs | 0.87 | 0.76 | 1429 | 1.00 | 0.00 | 0.69 | 1.00 | 1.00 |
| fixed | hybrid | 0.85 | 0.64 | 1442 | 1.00 | 0.00 | 0.77 | 1.00 | 0.90 |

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
| clt-rest-between-shifts | paraphrase | 4 | - | 3 | 4 | 3 | - | 7 | 4 | - | 4 |
| clt-probation | vocabulary | 1 | 8 | 1 | 1 | 1 | 1 | 4 | 1 | 1 | 1 |
| clt-maternity-leave | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| clt-pregnant-dismissal | paraphrase | 4 | - | 8 | 4 | 8 | 3 | - | 9 | 3 | 9 |
| clt-unhealthy-premium | vocabulary | 1 | 6 | 2 | 1 | 2 | 2 | 4 | 5 | 2 | 5 |
| clt-home-office | paraphrase | 1 | - | 2 | 1 | 2 | 1 | - | 3 | 1 | 3 |
| clt-minor-night | paraphrase | 1 | - | 7 | 1 | 7 | 1 | 1 | 1 | 1 | 1 |
| clt-art-468 | reference | 4 | - | 8 | 1 | 1 | 5 | - | - | 1 | 1 |
| clt-59-paragraph-2 | reference | - | 3 | 6 | 1 | 1 | - | 10 | - | 1 | 1 |
| nr12-two-hand-control | vocabulary | 1 | 4 | 1 | 1 | 1 | 4 | 2 | 4 | 4 | 4 |
| nr12-machine-spacing | vocabulary | 1 | - | 4 | 1 | 4 | 1 | - | 2 | 1 | 2 |
| nr12-instruction-manual | paraphrase | 1 | - | 4 | 1 | 4 | 2 | - | 5 | 2 | 5 |
| nr12-training-before | paraphrase | 6 | - | - | 6 | - | 9 | - | 3 | 9 | 3 |
| nr12-chainsaw-training | vocabulary | 1 | - | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr12-ladder-width | vocabulary | 8 | 2 | 1 | 8 | 1 | 1 | 3 | 1 | 1 | 1 |
| nr12-who-maintains | vocabulary | 1 | 3 | 1 | 1 | 1 | 1 | - | 8 | 1 | 8 |
| nr12-guards | paraphrase | - | - | - | - | - | - | - | - | - | - |
| nr12-annex-viii-2-7 | reference | - | 9 | - | 1 | 1 | - | - | - | 1 | 1 |
| clt-ctps-online | paraphrase | 1 | 4 | 2 | 1 | 2 | 1 | 1 | 1 | 1 | 1 |
| clt-ctps-identifier | vocabulary | 1 | - | 2 | 1 | 2 | 1 | - | 4 | 1 | 4 |
| clt-admission-not-recorded | paraphrase | - | - | - | - | - | 6 | 6 | 4 | 6 | 4 |
| clt-typing-breaks | vocabulary | 1 | 9 | 2 | 1 | 2 | 1 | 9 | 4 | 1 | 4 |
| nr12-rotary-plate | vocabulary | 1 | 2 | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| nr12-rigging-plan | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 1 |
| nr12-suspended-basket | vocabulary | 2 | 1 | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr12-rotary-plate-emergency-stop | annex-general | - | - | - | - | - | - | - | - | - | - |
| clt-minimum-wage-value | absent | 1 | 6 | 2 | 1 | 2 | 2 | 2 | 2 | 2 | 2 |
