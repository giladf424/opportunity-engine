# Evaluation of run dev-stage15-d

- Cards: 15
- Cost: $2.33
- Wall time: 381 s

| Stage | Cost | Wall time |
| --- | --- | --- |
| search_pass1 | $0.000 | 0 s |
| extraction | $0.000 | 1 s |
| clustering | $0.000 | 149 s |
| venture_fit | $0.000 | 0 s |
| pass2_queries | $0.004 | 7 s |
| search_pass2 | $0.420 | 13 s |
| pass2_reading | $0.703 | 161 s |
| solutions_check | $0.791 | 33 s |
| synthesis | $0.416 | 18 s |

## Recall

- Found among the clusters: 10 of 11 (91%)
- Found on pages of the stage query texts (blind): 10 of 11 (91%)
- Found among the cards: 3 of 11 (27%)
- Proposals not reviewed yet: 0

| Item | Statements | Blind | Clusters (members of size) | Checked | Card ranks |
| --- | --- | --- | --- | --- | --- |
| gt01 Black plastic is not sortable by NIR | 8 | 8 | cl0033 (1 of 5), cl0280 (3 of 5), cl0332 (2 of 2), cl0376 (1 of 1), cl0471 (1 of 2) | 1 | 8 |
| gt02 Multilayer flexible packaging cannot be recycled mechanically | 8 | 8 | cl0002 (8 of 8) | 1 | 10 |
| gt03 Food-grade recycled polyolefins are scarce | 5 | 4 | cl0011 (1 of 4), cl0320 (1 of 2), cl0727 (1 of 1), cl1069 (1 of 1), cl1357 (1 of 1) | 0 | - |
| gt04 Recycled polyolefins have an odor that limits their use | 2 | 2 | cl0325 (1 of 2), cl1203 (1 of 1) | 0 | - |
| gt05 PVC traces degrade PET during recycling | 0 | 0 | - | 0 | - |
| gt06 Pellet loss, and the new EU rules on it | 4 | 1 | cl0980 (1 of 1), cl1138 (2 of 2), cl1425 (1 of 1) | 0 | - |
| gt07 PFAS processing aids are being phased out in film extrusion | 9 | 9 | cl0050 (3 of 3), cl0453 (2 of 2), cl0793 (1 of 1), cl0794 (1 of 1), cl0799 (1 of 1), cl0800 (1 of 1) | 1 | - |
| gt08 Recyclate quality varies between batches | 7 | 5 | cl0281 (1 of 4), cl0415 (2 of 2), cl0438 (2 of 2), cl1096 (1 of 1), cl1470 (1 of 1) | 0 | - |
| gt09 Recycled-content claims under mass balance cannot be checked | 8 | 1 | cl0035 (4 of 5), cl0275 (1 of 12), cl0316 (1 of 2), cl1090 (1 of 1), cl1436 (1 of 1) | 1 | 6 |
| gt10 Color and material changeovers cost machine time and purge scrap | 6 | 1 | cl0085 (2 of 2), cl0399 (1 of 4), cl0483 (1 of 2), cl1160 (1 of 2), cl1277 (1 of 1) | 1 | - |
| gt11 Injection molders cannot find skilled process technicians | 6 | 1 | cl0014 (1 of 4), cl0079 (1 of 2), cl0406 (1 of 3), cl0422 (2 of 2), cl0914 (1 of 1) | 0 | - |

## Precision review

- Cards reviewed: 10 of 10
- Passed all four questions: 5 of 10 (50%)
- Yes on `problem_is_real`: 10
- Yes on `granularity_is_right`: 6
- Yes on `evidence_supports`: 10
- Yes on `not_already_solved`: 9
- Worth an industry interview: 4 of 10 (40%)

## Consistency

- Average overlap of the top 10: 23%
- Pairs not reviewed yet: 0
- dev-stage15-d and dev-stage15-d-r2: 4 of 10 (40%)
- dev-stage15-d and dev-stage15-d-r3: 2 of 10 (20%)
- dev-stage15-d-r2 and dev-stage15-d-r3: 1 of 10 (10%)

## Ablations

### no_solutions_check

- Candidates that pass the gates: 15 (baseline 15, both cut at the card limit)
- Shared in the top 10: 9
- Entered the top 10: cl0043
- Left the top 10: cl0072
- Candidates with another source count: 0
- Candidates with other failed gates: 0
- Order: cl0049, cl0065, cl0031, cl0007, cl0035, cl0033, cl0058, cl0078, cl0002, cl0043, cl0076, cl0125, cl0171, cl0072, cl0084

### no_near_duplicate_grouping

- Candidates that pass the gates: 15 (baseline 15, both cut at the card limit)
- Shared in the top 10: 10
- Entered the top 10: none
- Left the top 10: none
- Candidates with another source count: 6
- Candidates with other failed gates: 6
- Order: cl0072, cl0049, cl0065, cl0031, cl0007, cl0035, cl0033, cl0058, cl0078, cl0002, cl0043, cl0076, cl0125, cl0171, cl0029

### no_demotions

- Candidates that pass the gates: 15 (baseline 15, both cut at the card limit)
- Shared in the top 10: 10
- Entered the top 10: none
- Left the top 10: none
- Candidates with another source count: 155
- Candidates with other failed gates: 13
- Order: cl0072, cl0049, cl0065, cl0031, cl0007, cl0035, cl0033, cl0058, cl0078, cl0002, cl0043, cl0076, cl0084, cl0125, cl0171

## Quote check

- Quotes found on their page: 267 of 267 (100%)
- Quotes with no page text: 0
