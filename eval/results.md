Full-text normalization: 0. 55 questions; 1 absent, 1 annex-general, 19 paraphrase, 6 reference, 28 vocabulary

| strategy | mode | recall@5 | MRR@10 | tokens top 5 | recall absent | recall annex-general | recall paraphrase | recall reference | recall vocabulary |
|---|---|---|---|---|---|---|---|---|---|
| structural | vector | 0.82 | 0.73 | 752 | 1.00 | 0.00 | 0.84 | 0.17 | 0.96 |
| structural | fulltext | 0.44 | 0.31 | 1346 | 0.00 | 0.00 | 0.21 | 0.17 | 0.68 |
| structural | hybrid-no-refs | 0.80 | 0.59 | 1059 | 1.00 | 0.00 | 0.74 | 0.17 | 1.00 |
| structural | vector+refs | 0.91 | 0.83 | 764 | 1.00 | 0.00 | 0.84 | 1.00 | 0.96 |
| structural | hybrid | 0.89 | 0.69 | 1054 | 1.00 | 0.00 | 0.74 | 1.00 | 1.00 |
| fixed | vector | 0.82 | 0.67 | 1434 | 1.00 | 0.00 | 0.79 | 0.17 | 1.00 |
| fixed | fulltext | 0.49 | 0.33 | 1472 | 1.00 | 0.00 | 0.26 | 0.00 | 0.75 |
| fixed | hybrid-no-refs | 0.75 | 0.57 | 1447 | 1.00 | 0.00 | 0.74 | 0.00 | 0.93 |
| fixed | vector+refs | 0.91 | 0.77 | 1432 | 1.00 | 0.00 | 0.79 | 1.00 | 1.00 |
| fixed | hybrid | 0.85 | 0.68 | 1443 | 1.00 | 0.00 | 0.74 | 1.00 | 0.93 |

Rank of the first hit per question (`-`: not in the top 10). Columns: s = structural, f = fixed; v = vector, ft = fulltext, hn = hybrid-no-refs, vr = vector+refs, h = hybrid.

| question | kind | s.v | s.ft | s.hn | s.vr | s.h | f.v | f.ft | f.hn | f.vr | f.h |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nr12-applicability | vocabulary | 1 | - | 3 | 1 | 3 | 1 | 2 | 1 | 1 | 1 |
| nr12-emergency-stop | vocabulary | 1 | 2 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 |
| clt-sell-vacation | paraphrase | 1 | 7 | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| clt-overtime-limit | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 1 |
| clt-drunkenness | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| nr12-section-12-6 | reference | - | - | - | 1 | 1 | - | - | - | 1 | 1 |
| clt-lunch-break | paraphrase | 1 | - | 3 | 1 | 3 | 1 | - | - | 1 | - |
| clt-vacation-days | vocabulary | 1 | 1 | 1 | 1 | 1 | 5 | 4 | 4 | 5 | 4 |
| clt-night-premium | paraphrase | 1 | 1 | 1 | 1 | 1 | 1 | 7 | 1 | 1 | 1 |
| clt-notice-period | paraphrase | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| clt-salary-deduction | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 1 |
| clt-severance-deadline | vocabulary | 2 | - | 5 | 2 | 5 | 2 | - | 7 | 2 | 7 |
| clt-rest-between-shifts | paraphrase | 4 | - | 3 | 4 | 3 | - | 8 | 4 | - | 4 |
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
| nr12-instruction-manual | paraphrase | 1 | - | 4 | 1 | 4 | 2 | - | 6 | 2 | 6 |
| nr12-training-before | paraphrase | 6 | - | - | 6 | - | 10 | - | 3 | 10 | 3 |
| nr12-chainsaw-training | vocabulary | 1 | - | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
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
| nr10-grounding | vocabulary | 1 | 4 | 1 | 1 | 1 | 3 | 1 | 1 | 3 | 1 |
| nr10-risk-zone-radius | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr10-basic-course-hours | vocabulary | 1 | 3 | 1 | 1 | 1 | 2 | - | 3 | 2 | 3 |
| nr10-refresher | paraphrase | 1 | - | 2 | 1 | 2 | 1 | - | 1 | 1 | 1 |
| nr10-jewelry | paraphrase | 1 | - | 2 | 1 | 2 | 3 | - | 10 | 3 | 10 |
| nr10-electrical-records | vocabulary | 4 | 4 | 2 | 4 | 2 | 2 | 7 | 3 | 2 | 3 |
| nr10-high-voltage-alone | paraphrase | 2 | - | 4 | 2 | 4 | 4 | 10 | 3 | 4 | 3 |
| nr10-extra-low-voltage | vocabulary | 1 | 3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr10-item-10-6-1 | reference | 8 | 8 | 4 | 1 | 1 | - | - | - | 1 | 1 |
| nr10-annex-ii | reference | - | - | - | 1 | 1 | - | - | - | 1 | 1 |
| nr11-forklift-card | paraphrase | 2 | 4 | 2 | 2 | 2 | 1 | 2 | 1 | 1 | 1 |
| nr11-sack-distance | paraphrase | 1 | - | 2 | 1 | 2 | 1 | - | 1 | 1 | 1 |
| nr11-ramp-max-slope | vocabulary | 2 | 7 | 2 | 2 | 2 | 1 | 2 | 1 | 1 | 1 |
| nr11-trestle-height | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| nr11-slab-training-renewal | paraphrase | 1 | 9 | 2 | 1 | 2 | 1 | 9 | 4 | 1 | 4 |
| nr11-sack-pile-height | vocabulary | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
