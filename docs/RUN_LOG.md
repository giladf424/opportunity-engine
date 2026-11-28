# Run log

This document records what the development runs measured, where no other document holds
it. What was decided is in [CONTEXT.md](../CONTEXT.md), section 3. The reasons are in
[DECISIONS.md](DECISIONS.md), and the measurements of each prompt version are in
[PROMPT_HISTORY.md](PROMPT_HISTORY.md).

The run folders are in `runs/`, which is git-ignored. Only the final run and its two
repeat runs are committed, in `data/sample_runs/`. The sections follow the dates of the
runs. The last section lists the result of every item that was open before the final
run.

## Exa smoke test (2026-11-16)

11 requests returned 109 pages for $0.077.

- Cost: $0.007 per request with 10 results and full text.
- Text: clean in the printed samples (title, byline, article body). Only the first
  characters of 16 pages were read.
- Length: trade press pages have a median of about 4,000 characters. Institution
  pages are much longer (OECD median about 31,000, longest about 90,600, which is
  about 22K tokens). The same OECD chapter came back under two URLs.
- `published_date`: filled on all 99 results of the 10 queries with a date filter,
  and on 4 of 10 results of the one query without a filter (mostly vendor pages).
- PDFs: none of the 109 results was a PDF, also on sites that publish reports as
  PDFs. Exa's support chat says that search can return PDFs with their extracted
  text, and the SDK has no filter or category for them. So in these queries reports
  arrived only through their HTML pages or through news about them. Exa's advice is
  to name the document type in the query text (for example "report PDF" with the
  topic and the year), with no guarantee. The text of a returned PDF may be partial.
- plasticsnews.com is paywalled: its pages come back as 250 to 640 characters that
  hold the headline, a photo caption, the byline and a promotion line for another
  article, with no article body. It was removed from the seed list in build stage 13.
- Subdomains appear (`cfpub.epa.gov`, `prod.sustainableplastics.com`). The source-type
  lookup matches them, and the sources are grouped by registrable domain.
- Trade press domains also carry vendor content (`ptonline.com/products/...`). The
  extraction call can demote such pages (D33).
- Relevance depends strongly on the query wording: from about 2 to 10 on-topic
  results out of 10.

## Build stage 8: embedding model (2026-11-18)

Measured on the 60 labeled statement pairs in `configs/ground_truth/polymers_pairs.yaml`,
of which 12 are same pairs. The choice of the model and of the threshold is D37, which
also holds the comparison of the thresholds 0.16 and 0.17.

- Text to embed: the statement with its actor and process beat the statement alone for
  all four models. For `bge-base-en-v1.5` the AUC is 0.84 against 0.76. AUC is the
  chance that a same pair is closer than a different pair.
- Models, with actor and process: `bge-base-en-v1.5` AUC 0.84 and accuracy 0.90,
  `mxbai-embed-large-v1` 0.80, `bge-large-en-v1.5` 0.79, `bge-small-en-v1.5` 0.76.

## Build stage 9: dev run of search pass 2 (2026-11-19)

The setup and the results per prompt are in PROMPT_HISTORY.md ("Build stage 9 prompts:
test setup"). It does not hold these:

- The first run cost $0.43, and the rerun of the LLM steps cost $0.28.
- The two one-member clusters ended with 3 evidence pages each, on 3 and 2 domains.
- For the black plastic cluster, the solutions list holds the known sorting products,
  each with a stated limit.

## Build stages 10 and 11: dev cards (2026-11-19)

- Leads: the first rule for a single-source lead, every one-member cluster with a cost,
  gave 128 leads on the dev run. The current rule is in CONTEXT.md 3.10.
- Ties: three of the five dev cards tie at 0.85, because 6, 10 and 12 sources all count
  as 5. The tie-break (D46) orders them 12, 10, 6.

## `dev-stage13`: check run of the polymers config (2026-11-20)

The run used `top_k_clusters` 1 and still had one seed filter for all seed domains (D32,
replaced by D53).

- 40 queries, 324 unique pages (3 dropped as too short), 1,225 statements and 937
  clusters (185 with two or more members), for $0.84 in 687 s.
- Extraction was 370 paid calls for $0.48.
- Every query text returned 16 to 20 pages, and 321 of the 324 pages gave at least one
  statement.
- Of the 162 pages from seed domains, 137 are from three sites (plasticstoday.com 70,
  resource-recycling.com 38, ptonline.com 29). epa.gov and sustainableplastics.com gave
  none.

## `dev-stage14`: match labels (2026-11-24)

The 173 match labels of the run were all confirmed by the author, and 66 are true.

## `dev-stage15`: first full run (2026-11-26)

The config had 25 checked clusters, 50 venture-fit labels and 8 workers.

- Cost and time: $3.13 and 908 s (the sum of the stage times in `usage.json`).
  Extraction $0.83 (613 calls), clustering $0.07, venture fit $0.17 (50 labels), pass-1
  search $0.42 (60 paid queries), pass-2 search $0.40 (57 queries), page read $0.56 (647
  calls), check $0.48, synthesis $0.19.
- Output: 503 pages, 1,982 statements and 1,472 clusters (311 with two or more members,
  100 of them mixed). 24 of the 25 checked clusters passed, and the run gave 15 cards.
- Ground truth, with the 158 confirmed match labels (63 true): 10 of 11 items in the
  clusters, 10 of 11 blind, and 2 of 11 in the cards (gt02, gt03). gt05 has no statement.

## Build stage 15: fix round and funnel check (2026-11-27)

| Run | What it tested |
| --- | --- |
| `dev-stage15-extract-v4` | Extraction version 4 on the 324 pages of `dev-stage13` (PROMPT_HISTORY.md). |
| `dev-stage15-b` | The fix round (D56 to D60): a stricter fit prompt, the paper limit, the card grouping, 35 checked clusters, and the title and cost sentences in two prompts. Only 29 of the 35 selected clusters were checked, because of the bug below. |
| `dev-stage15-c` | The bug fix. All 35 selected clusters got their queries. |
| `dev-stage15-c-opus` | Claude Opus for the check and the synthesis (D62). The funnel check used this run. |

- Bug fixed: the query-writing call gave no solutions queries when only the
  corroboration query was wanted, so a one-site cluster with a quantified cost never got
  a check.
- Funnel check: all 1,472 clusters of `dev-stage15-c-opus` were labeled by hand. 414
  clusters are specific and addressable, and 403 of them never entered the pool of 70
  labeled clusters, which was filled by number of sites and cost. The share of specific
  clusters is 16% in the first 70 and 40% in the last 372. The fit label rejected no
  specific cluster, no gate did, and 14 of 15 one-site clusters reached 2 sources in
  pass 2. This led to the second label (D61) and to the cost limit of $9 (D63).

## `dev-stage15-d`: final run (2026-11-27)

The final run and its repeat runs `-r2` and `-r3` are committed in `data/sample_runs/`.
Their results are held in three places and are not repeated here:

- CONTEXT.md, section 7: the summary of the results.
- `data/sample_runs/dev-stage15-d/eval/evaluation.md`: the evaluation report.
- `notebooks/demo.ipynb`: every metric, the cost per stage, and the steps where the
  specific clusters are lost.

## Build stage 15: result per open item

The items were the open questions for build stage 15. Each row gives the result as it
stood after the final run.

| Item | Result |
| --- | --- |
| W1, same origin counted twice | Not measured. Goes to the limitations. |
| W2, unsolvable problem at the top | Venture-fit gate (D56). On the final run no card in the top 15 is economics or policy by the author's labels. |
| W3, several causes in one card | Atomic statements (D57) and the second label (D61). 4 of the top 10 cards still fail the granularity question. |
| W4, evidence outside the card's scope | Still there: on 6 of the top 10 cards of the final run the cost figure is not a cost of the card's problem. Opus improved it on 4 of 35 clusters. |
| W5, one cost figure when sources disagree | Not measured. Goes to the limitations. |
| W6, specific need inside a broad cluster | 6 of 22 broad checked clusters hold about 15 specific member statements (funnel check). Not fixed: the second label drops the broad cluster, it does not split it. |
| Top 25 clusters that are economics or policy | 6 of 25 on `dev-stage14`. |
| `min_page_chars` | Not tuned. 5 pass-1 and 2 pass-2 pages were dropped. |
| Seed group spread | Open web 162 pages, press 152, associations 112, institutions 77 (69 with statements). Thin seeds: recyclingtoday.com 5, JRC 5, sustainableplastics.com 0. No regrouping. |
| Run time and `workers` | 908 s at 8 workers. |
| Papers in the source count | 14, 14 and 11 papers on three of the top four cards. Paper limit (D59). |
| Items 10 and 11 depend on problem-kind texts | Both are found blind, with 1 blind statement each. |
| Items 4 and 5 in one-member clusters | gt04 sits in two one-site clusters, gt05 has no statement. The threshold stays. |
| On-topic rate | 36 of 40 random statements. The 4 others are generic SME items from OECD pages. |
| Query templates that name PDFs | Not tried, for lack of time. |
| Demoted pages | 79. About 8 are wrong by the rule (38 page heads read, 34 bpf.co.uk pages judged by URL). No change: without demotions one card enters the top 15. |
| `max_chunk_chars` and quote limits | Not tuned. 29 statements lost (1.4%), 24 excerpts cut. |
| Split pairs of items 2 and 11 | gt02 is in one cluster (8 of 8 members). gt11 is spread over 5 clusters. |
| Mixed clusters | 100 of 311. 6 of the 15 cards of the final run are mixed. |
| Larger clusters are broader | Yes: 5 of 20 clusters with three or more members are specific, against 9 of 20 one-member clusters (the author's labels). |
| Source weight and the 2-source gate | The weights and the gate did not change. The selection did (D61): 12 one-member clusters were checked on the final run, and 743 candidates are leads. |
| Atomicity rule | Done (D57). |
| Same-problem test of the page read | 15 of 19 sampled excerpts state the problem. Not tuned. |
| Cost choice of the check | Better on Opus for 4 of 35 clusters (D62), still weak (see W4). |
| Policy items as solutions | Covered by the venture-fit gate. |
| `company_report` in extraction | Done, with extraction version 4. |
| `unverified_solutions` lists | Useful in the review: for `cl0007` the list names a commercial product (Dow INTUNE) that the searched pages missed, and it changed the answer to "not already solved". Not reviewed card by card. |
| Pass-2 cost | $1.45 of $3.13 on `dev-stage15`. About $5 of $7.69 on a consistency run of the final config (search, page read, Opus check and synthesis). |
| `near_duplicate_overlap` | Not tuned. |
| Stage `other` | 0 of 15 cards. |
| Titles over 12 words | 13 of 15 before the prompt sentence, 9 to 11 of 15 after it on Sonnet, 1 of 15 on Opus. |
| Source cap of 5 | 13 of 15 cards of the final run tie at 0.85, and the tie-break is the source count. The cap stays. A score that separates the candidates is phase 2. |
| Duplicate cards | Card grouping (D60): film and flexibles cards went from 5 to 3. On the final run it made 2 merges, and cards 3 and 4 (film economics, film jamming) stay apart. |
