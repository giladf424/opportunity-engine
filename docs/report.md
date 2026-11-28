# Opportunity Engine: AI Market Need Discovery for the Polymers Sector

Gilad Faibish

Final project of the NLP course at Afeka, done together with Flex Partners AI

## Summary

I built a pipeline that searches public sources about the polymers and plastics sector,
extracts industrial pain points from the pages, and returns ranked Opportunity Cards.
Each card is backed by verbatim quotes from several independent sources, a cost signal
and a check for existing solutions. A card is a candidate for an industry interview. The
pipeline does not prove that a need is real.

The pipeline works end to end. A run costs about $8.25 and takes about 20 minutes. The
final run read 503 pages in its first search, extracted 1,982 pain statements, and
returned 15 cards. Its main results are:

- It finds the known problems of the sector: 10 of 11 ground-truth pain points appear
  among the clusters.
- All 267 quotes on the cards are found on their source pages.
- The top of the list is weaker than my targets. 5 of the top 10 cards pass my review,
  4 are worth an industry interview, and 3 of the 11 ground-truth items are among the
  15 cards.
- The list is not stable. Two runs with fresh LLM calls share on average 23% of their
  top 10.

I traced the cause by labeling all 1,472 clusters of the run by hand. The gates are not
the problem. The specific needs are lost at the selection before the expensive check and
at the ranking after it. Both steps count sources, broad problems have more sources, and
13 of the 15 cards get the same score.

## 1. Introduction and Flex Partners context

Flex Partners AI is an Israeli venture builder. Its model is "demand first": it starts
from a validated industrial need, then looks for a proven technology that solves it, and
builds a venture around the match. The project brief asks for a working AI pipeline, not
only a market report, that discovers, structures, scouts or scores industrial
opportunities in one of three sectors.

My scope is one sector and one task: polymers and plastics, and AI Market Need
Discovery. This is a solo project. In our meeting, Flex Partners described what they
want from this task:

- An engine that takes parameters and returns a prioritized list of needs that could be
  strong venture ideas. Flex then validates the candidates with the industry itself.
- Search and synthesis as separate stages, possibly with different models.
- A choice between paid APIs and local models.
- An abstract engine that is applied to plastics first and to other sectors later.

The shared materials of the brief (initial sources, a card template, example JSON,
scoring criteria and known pain points) were not available during the project. So I
created them myself: the source corpus, the Opportunity Card schema, the ground-truth
set and the evaluation.

Appendix D shows where each deliverable of the brief is in the repository. The design
decisions and their trade-offs are recorded in `docs/DECISIONS.md` (entries D01 to D64),
and I refer to them by number.

## 2. Problem definition and definition of a win

The task is to find pain points that a startup could be built around. Two questions had
to be answered before any code: what size a pain point should have, and what counts as
success.

**The right size.** A pain point has the right size when it names a specific actor, a
specific process and a measurable cost.

- Too broad: "plastic waste".
- Right size: "Recyclers cannot sort black plastic, because near-infrared sorters cannot
  detect carbon-black pigment."

I made this test checkable by code. Every problem statement has three required fields
(actor, process, cost), and a candidate with an empty field cannot become a card (D04).

**A win.** The pipeline cannot prove that an opportunity is genuine. Only an interview
with people from the industry can do that, and this is how Flex works anyway. So my
definition of a win is realistic: a Flex partner reads the top 5 cards and agrees that
at least some of them are worth an industry interview (D02). To get there, each card
must show its evidence: several independent sources, a stated cost or impact, and a
check that the problem is not already solved.

A review by Flex was not available before the submission. The evaluation in section 6
rests on my own review of the cards.

## 3. Pipeline design

### 3.1 Stages

The pipeline is a fixed sequence of stages in plain Python, with no agent loop and no
orchestration framework (D10). I chose this because I needed a predictable cost per run
and a way to measure consistency.

```mermaid
flowchart LR
    subgraph discovery [Discovery]
        direction TB
        s1[1 Query generation] --> s2[2 Search pass 1]
        s2 --> s3[3 Extraction and quote check]
        s3 --> s4[4 Clustering]
        s4 --> s5[5 Venture fit]
    end
    subgraph verification [Verification and output]
        direction TB
        s6[6 Search pass 2] --> s7[7 Page read and solutions check]
        s7 --> s8[8 Gates, grouping and card synthesis]
        s8 --> s9[9 Ranking]
        s9 --> s10[10 cards.json and summary.md]
    end
    discovery --> verification
```

| # | Stage | What it does | Model |
| --- | --- | --- | --- |
| 1 | Query generation | Builds 80 discovery queries from the templates of the sector config. | none |
| 2 | Search pass 1 | Runs the queries on the open web and on three groups of trusted domains. The search returns the page text. | Exa |
| 3 | Extraction | One call per page returns pain statements, each with an actor, a process, a cost, a cost level and 1 to 3 verbatim excerpts. The code checks every excerpt against the page. | Claude Haiku 5.5 |
| 4 | Clustering | Embeds the statements and groups them by distance. One call per cluster with two or more members writes its canonical statement. | local `bge-base-en-v1.5`, Claude Haiku 5.5 |
| 5 | Venture fit | Labels the first 300 clusters on two questions: can a company sell something that removes the cause, and is it one specific problem. | Claude Sonnet 5.5 |
| 6 | Search pass 2 | For the first 35 clusters that pass the label: two queries for existing solutions, one for a cost figure, and one for more sources. | Claude Haiku 5.5 (queries), Exa |
| 7 | Page read and solutions check | A cheap model notes what each page says about the problem, its cost and the named solutions. A strong model judges the notes: which solutions exist, what each leaves unsolved, and the cost signal. | Claude Haiku 5.5, Claude Opus 5.5 |
| 8 | Gates, grouping and synthesis | The code applies the card gates. One call merges candidates with the same problem. One call per passed candidate writes the title, the value-chain stage, the affected actors and "why now". | Claude Sonnet 5.5, Claude Opus 5.5 |
| 9 | Ranking | Orders the passed candidates by a formula and keeps the first 15. | none |
| 10 | Output | Writes `cards.json` and `summary.md`. | none |

The modules, interfaces and data models are described in `docs/ARCHITECTURE.md`.

### 3.2 Main design choices

- **Search, then synthesize (D11).** Retrieval and reasoning are separate stages, as
  Flex asked. Every search engine, LLM and embedding model sits behind an interface,
  and the config names the provider and the model of each stage.
- **Verbatim evidence, checked by code (D05, D34).** An LLM can invent a quote. So
  every excerpt that the model returns is searched in the page text, and an excerpt
  that is not found is dropped. The card stores the span cut from the page, not the
  text that the model wrote. On the final run 1.4% of the statements were lost to this
  check.
- **Evidence sources and lead-only sources (D13, D33).** Industry press, trade
  associations, government and EU reports, academic papers, NGO reports and company
  reports count as evidence. Forums and vendor marketing can surface a pain point, but
  they do not count toward a card. The extraction call also classifies every page by
  who wrote it and why. It can demote a page on a trusted domain to vendor marketing,
  and it can never promote a page.
- **Clustering measured on labeled pairs (D37).** I compared four local embedding
  models on 60 statement pairs that were labeled same or different. `bge-base-en-v1.5`
  separated them best (AUC 0.84), and the distance threshold of 0.17 was set on the
  same pairs.
- **A venture-fit label before the expensive check (D56, D61).** Many well-documented
  problems of the sector are economics or policy, for example cheap imports or a
  missing regulation. A venture cannot solve them. A cluster with a "no" on one of the
  two questions gets no second search.
- **Existing solutions only from pages (D03, D41).** A pain point that ten startups
  already solve is not an opportunity. A solution is accepted only when it was found on
  a fetched page with a verified excerpt, so the model cannot invent a company or a
  link. The price is a false "open" when the searches miss a known solution. So the
  model also lists the names it knows from its own knowledge, and the card shows them
  as "to verify". They do not change the gap or the score.
- **Reproducibility through a cache (D20).** The current Claude models do not accept a
  temperature setting. So every search result and every LLM answer is cached on disk.
  A rerun from the cache makes no paid call and gives the same 15 cards.
- **A library, and the sector in a config file (D18, D19).** The core is one function,
  `run_discovery`, and the command line and the notebook are thin wrappers around it.
  The queries, the seed sources and the value-chain stages are in a sector config file,
  so a new sector is a new file and not new code.

### 3.3 Gates and score

A cluster becomes a card only when it has at least 2 counted sources, a cost signal,
the three granularity fields, a solution gap that is open or partial, no "no" from the
venture-fit label, and no better-ranked candidate with the same problem (D26). The
passed candidates are ranked by a formula over card fields, not by an LLM opinion (D08):

`score = 0.4 * sources + 0.3 * cost + 0.3 * gap`

- `sources` is the number of counted sources divided by 5, and at most 1.
- `cost` is 1 for a quantified cost and 0.5 for a qualitative one.
- `gap` is 1 for an open solution gap and 0.5 for a partial one.

Every card shows its score breakdown. The score measures evidence strength only. Market
size, feasibility and the Project / Venture / Monitor recommendation belong to the
Opportunity Scoring task.

### 3.4 The final run in numbers

![Bar chart of the clusters left after each step of the final run: 1,472 clusters, 300 with a venture-fit label, 75 labeled addressable and specific, 35 checked for existing solutions, 30 that passed every gate, and 15 cards.](figures/funnel.png)

The final run made 80 discovery queries, read 503 pages and extracted 1,982 pain
statements, which formed 1,472 clusters. The 35 checked clusters got 101 follow-up
queries, which returned 918 pages. The limits of 300 labels and 35 checks exist because
the label and the check are the expensive parts of a run (section 6.7).

## 4. Corpus and sources

I built the corpus myself.

**Seed sources.** The sector config lists 13 trusted domains in three groups: press
(Plastics Today, Plastics Technology, Recycling Today, Plastics Recycling Update,
Sustainable Plastics), associations (British Plastics Federation, Plastics Europe,
Association of Plastic Recyclers, Plastics Recyclers Europe) and institutions (EU Joint
Research Centre, US EPA, OECD, Ellen MacArthur Foundation).

**Discovery queries.** The config has 10 query templates. Two of them give one text for
each of the six value-chain stages, and the other eight name a kind of problem, for
example workforce, downtime or regulation. That gives 20 query texts. Each text is
searched once on the open web and once in each seed group, so a run has 80 queries. I
search each group separately because in an earlier run with one filter for all seeds,
three press sites took 137 of the 162 seed pages (D53).

No query names a known pain point. A query that names black plastic sorting would find
it by construction, and then the recall would measure my query and not the pipeline
(D49). A test fails when a query text contains a word that names the mechanism of a
ground-truth item.

**What the final run collected.** Pass 1 returned 503 pages from the last 3 years: 162
from the open web, 152 from the press group, 112 from the associations and 77 from the
institutions. The extraction call demoted 79 pages on trusted domains to vendor
marketing or forum.

**What is committed.** The repository holds the URLs, the page metadata and the short
verbatim quotes of the final run. The full page text stays in a cache that is not
committed, because the pages are copyrighted (D21).

Three facts limit the corpus. The search returned no PDF, so reports arrive only
through their HTML pages or through news about them. Plastics News, the largest trade
paper of the sector, is paywalled, so I removed it from the seeds (D50). And some seeds
give little: Recycling Today and the JRC gave 5 pages each, and Sustainable Plastics
gave none.

## 5. Opportunity Card schema

The card schema is my own design. The card is a strict typed model, and the JSON schema
is exported from it (D29). Appendix A shows one card in full.

| Group | Fields |
| --- | --- |
| Problem | `title`, `statement` (one sentence), `actor`, `process`, `cost` |
| Evidence | `evidence`: a list of items with `id`, `url`, `domain`, verbatim `quote`, `published_date`, `source_type` and `retrieved_at` |
| Sources | `source_groups`, `independent_sources`, `counted_sources` |
| Cost signal | `level` (quantified, qualitative or none), `text`, and the `id` of the evidence item that states it |
| Existing solutions | a list of `name`, `url`, `type` (startup, product or research) and `gap`; the overall `solution_gap` (open, partial or solved); `unverified_solutions` |
| Context | `value_chain_stage`, `affected_actors`, `sector_tags`, `why_now` (optional) |
| Score | the three components, the three weights and the total |
| Trace | `id`, `related_clusters`, `mixed`, and `run` (run id, timestamp, config hash, model per stage, schema version) |

- **Independent sources.** Pages are grouped by site, and pages with near-duplicate text
  are merged, so one press release that is republished on five sites counts once (D43).
  An academic paper counts as its own source, but at most 2 papers count toward the gate
  and the score (D59). Many papers show that a problem is studied, not that an industry
  pays for it.
- **No confidence field.** A confidence value reported by the model is poorly
  calibrated. The score breakdown comes from countable facts (D07).
- **Traceable.** The card id is the cluster id, so a card links to the cluster, the
  check and the candidate files of its run. Every cluster that did not become a card is
  kept in `08_candidates.jsonl`, with every gate that it failed.

## 6. Evaluation

### 6.1 Method

No benchmark exists for this task, and I am the only reviewer. So I measured four things
that each answer one clear question (D23). I set the targets before any measurement.

- **Recall on a ground truth.** I wrote a list of 11 known, documented pain points of
  the sector before I looked at any pipeline output (D27), for example black plastic
  that near-infrared sorters cannot detect. The pipeline should find them again. The
  code proposes the nearest statements and cards for every item, and I confirmed every
  proposal by hand (D54). A "blind" recall counts only statements from pages that the
  generic value-chain queries returned (D52).
- **Precision by review.** I reviewed the top 10 cards on four yes/no questions: the
  problem is real, the granularity is right, the evidence supports the statement, and
  the problem is not already solved. A card passes with four yes.
- **Usefulness.** A fifth question asks whether I would take the card to an industry
  interview. This is the definition of a win from section 2.
- **Consistency.** The same config ran three times with fresh LLM calls in every stage
  (D55). The metric is the share of the top 10 that two runs have in common, averaged
  over the three pairs of runs.

Two more checks are free. The quote check tests again that every quote of every card is
on its source page. Three ablations switch off one part of the pipeline at a time and
rank the stored candidates again.

### 6.2 Results against the targets

| Measure | Target | Measured | Met |
| --- | --- | --- | --- |
| Cards that pass the gates | at least 10 | 30 passed, 15 cards | yes |
| Ground truth found among the clusters | at least 70% | 10 of 11 | yes |
| Ground truth among the 15 cards | at least 50% | 3 of 11 | no |
| Top 10 cards that pass the review | at least 6 | 5 | no |
| Average overlap of the top 10 across 3 runs | at least 60% | 23% | no |
| Card quotes found on their source page | all | 267 of 267 | yes |
| Cost of a fresh run | at most $9 | about $8.25 | yes |
| Time of a fresh run | at most 30 minutes | 1,210 s, about 20 minutes | yes |
| Time of a rerun from the cache | under 2 minutes | 167 s | no |

Three quality targets are missed, and the time limit of a cached rerun too. Section 6.8
looks for the cause that the three missed targets share.

### 6.3 Recall

The first stages do their job. 10 of the 11 items have at least one confirmed statement,
and the blind recall is also 10 of 11. For four items the blind count rests on one
statement. One item, PVC traces that degrade PET, has no statement at all.

The loss is between the clusters and the cards. 3 items are among the cards (black
plastic, multilayer packaging and recycled-content claims). The other 7 found items
stopped at these steps:

- 2 passed every gate but rank below 15 (PFAS processing aids, color and material
  changeovers).
- 1 got two "yes" from the fit label but was not among the 35 checked.
- 2 were rejected by the fit label.
- 2 sit in small clusters outside the first 300, so they got no label.

No found item was lost at a gate. Seven items are also split over 5 or 6 clusters, so
no single cluster collects all their sources.

### 6.4 Review of the top 10 and usefulness

5 of the 10 cards pass the four questions, one less than the target.

| Question | Yes |
| --- | --- |
| The problem is real | 10 of 10 |
| The granularity is right | 6 of 10 |
| The evidence supports the statement | 10 of 10 |
| The problem is not already solved | 9 of 10 |
| Worth an industry interview | 4 of 10 |

- No card fails on "real" or on "evidence". So the weak point is not invented problems
  or invented evidence.
- Four cards fail on granularity. They are broad statements or lists of several
  problems, and three of them are the first three cards of the list.
- One card fails on "not solved". The pipeline judged its gap as partial, but
  commercial products solve it.
- 4 cards are worth an interview (ranks 4, 6, 8 and 10), but only 1 of the top 5.
- One card passes the review and is still not worth an interview. It is a
  research-stage problem with few possible customers, and the review questions do not
  ask about the market.

The review showed a second weakness. On 6 of the 10 cards the cost figure is quoted
correctly from its page, but it is not a cost of the card's own problem. For example,
the card about optical sorting of black electronics plastics cites $20 million, which is
one company's whole investment in processing and compounding. Appendix A lists the
review result of each card.

### 6.5 Consistency

The average overlap of the top 10 is 23%. The three pairs of runs share 4, 2 and 1
cards. So a rerun with fresh LLM calls gives a mostly different list.

I did not measure the cause stage by stage. My reading rests on two counts of ties:

- The clusters for the label and the check are selected by a preliminary score with few
  values. 237 clusters share the score 0.38, and the limit of 300 labels falls inside a
  group of 62 clusters with the score 0.31. Fresh extraction words the statements a
  little differently, so the clusters and their order inside such a group change, and
  with them the 35 clusters that are checked.
- The final score ties as well. 13, 11 and 6 of the 15 cards of the three runs share
  the score 0.85.

All three runs used the same pass-1 pages, so the metric does not include the variance
of the first search.

### 6.6 Quote check and ablations

All 267 quotes of the 15 cards are found on their pages. None of the three ablations
changes the top 10 much:

- **Without the solutions check**, 9 of the top 10 stay. The check judged 28 of the 35
  checked clusters as partial, 7 as open and none as solved. So it rejected no cluster,
  and the gap separates few candidates in the ranking. The value of the check is in the
  card itself: the reader gets the existing solutions and what each one leaves unsolved.
- **Without the near-duplicate grouping**, 6 candidates get another source count, and
  the top 10 is the same.
- **Without the demotions**, 155 candidates get another source count. The top 10 is the
  same, and one candidate enters the top 15.

### 6.7 Cost and run time

![Two bar charts of the repeat run: the cost per stage in USD and the wall time per stage in seconds. The solutions check, the venture-fit labels and the pass-2 page read cost the most. The extraction, the page read and the clustering take the most time.](figures/cost_time.png)

The numbers are from a repeat run where every LLM call and every pass-2 search was
paid. It cost $7.69 and took 1,210 s. Its first search came from the cache, so I add 80
queries at $0.007, and a fully fresh run is about $8.25. This is under the limit of $9,
but more than twice my first target of $3.5.

- About 70% of the cost is in three stages: the solutions check ($2.18), the
  venture-fit labels ($1.79) and the page read of pass 2 ($1.43).
- $4.30 of the $7.69 is spent on the 35 checked clusters alone. This is why the number
  of checks is limited, and why the selection before the check matters so much.
- A rerun from the cache took 167 s. About 150 s of it is the clustering stage, because
  the embeddings are the one result that is not cached.

The whole development, with all the development runs and the evaluation, cost $27.84 on
the Claude API and $4.02 on Exa.

### 6.8 Where the specific needs are lost

To find the step where good candidates drop out, I labeled all 1,472 clusters by hand.
The label was set on the cluster statement alone, without looking at how far the cluster
got in the pipeline:

- **A** (414 clusters): the right size, and something to sell. One actor and one
  difficulty, and a company could offer a product or a service against it.
- **B** (215): a good problem, but too broad for one offer.
- **C** (192): a broad theme or a statistic.
- **D** (651): not addressable by a company, or not a problem of this sector.

The table gives the last step that each cluster reached.

| Last step | A | B | C | D | All |
| --- | --- | --- | --- | --- | --- |
| Not among the 300 labeled | 365 | 182 | 152 | 473 | 1,172 |
| Rejected by the fit label | 3 | 20 | 34 | 168 | 225 |
| Labeled yes, not among the 35 checked | 25 | 6 | 3 | 6 | 40 |
| Checked, failed a gate | 1 | 0 | 0 | 2 | 3 |
| Checked, merged into another card | 0 | 2 | 0 | 0 | 2 |
| Passed the gates, below rank 15 | 12 | 1 | 0 | 2 | 15 |
| Card | 8 | 4 | 3 | 0 | 15 |
| All | 414 | 215 | 192 | 651 | 1,472 |

Column A is the one that matters. 414 clusters are specific needs with something to
sell, and only 8 of them became cards.

- 365 of them (88%) were never looked at. They are not among the first 300 clusters by
  preliminary score, so they got no label and no check.
- The fit label rejected 3 of the 49 that it saw. So the label rarely removes a good
  cluster.
- The gates are not the obstacle. 20 of the 21 checked A clusters passed. The 2-source
  rule is not the obstacle either: of the 20 checked clusters that started with one
  site, 17 reached two counted sources in pass 2.
- 12 A candidates passed every gate and rank below 15. They have 2 to 4 counted
  sources, so they score below the cards with 5 or more.

So the specific needs are lost before the check, at the selection, and after it, at the
ranking. Both steps count sources. Clusters with more evidence sites are more often
broad: only 16% of the first 300 clusters are A, against 31% of the other 1,172.

![Stacked bar chart of the hand labels A to D at each step. A clusters are 414 of all 1,472 clusters, 49 of the 300 labeled, 21 of the 35 checked, 20 of the 30 that passed the gates, 8 of the 15 cards and 6 of the top 10 cards. In an earlier run they were 11 of the 35 checked and 5 of the 15 cards.](figures/label_mix.png)

The chart shows the label mix at each step. The last two bars are an earlier run,
before the fit label got its second question ("is it one specific problem"). I added
that question after the first version of this analysis (D61). It raised the A clusters
among the 35 checked from 11 to 21, and among the 15 cards from 5 to 8. In the final
top 10, 6 cards are A. So the label moved the selection toward specific needs, but 7 of
the 15 cards are still B or C.

## 7. Limitations

**The results**

- **The score does not separate the candidates.** 13 of the 15 cards tie at 0.85, so
  the order inside the list is the number of sources, and broad problems come first.
- **The list is not stable.** Two fresh runs share about a quarter of their top 10.
- **The cost figure is often off target.** On 6 of the top 10 cards it is not a cost of
  the card's own problem. A stronger model for the check improved it on only 4 of 35
  clusters (D62). When sources give different figures for one problem, the card shows
  one of them, and I did not measure how often this happens.
- **Broad clusters are dropped or kept, never split.** 6 of the 15 cards are flagged as
  mixed, and a specific need inside a broad cluster never gets its own card.
- **Most clusters are never examined.** 1,172 of the 1,472 clusters get no label,
  because the label and the check are the expensive steps.

**The evaluation**

- **One reviewer, and it is me.** The review, the match labels and the hand labels of
  the clusters are my own judgment. No Flex partner reviewed the cards.
- **A small ground truth that I chose.** With 11 items, one item is about 9% of the
  recall. Three query texts share a topic with an item (workforce, downtime and scrap,
  traceability), so the full recall is optimistic, and the blind recall is the stricter
  number.
- **Consistency is measured on 3 runs**, and without the variance of the first search.

**The sources**

- **The same origin can count twice.** Articles that rewrite one press release in their
  own words count as separate sources. I did not measure how often this happens.
- **The same-problem test is lenient.** The page read of pass 2 decides whether a page
  counts as a source of a cluster. In a sample, 15 of 19 excerpts that it accepted
  state the problem of their cluster.
- **A gap can be judged too open.** The existing solutions come from two searches per
  cluster. One card of the top 10 has a partial gap, and in my review commercial
  products solve its problem. One of these products was missed by the searches and
  appeared only in the "to verify" list.
- **Demotions are sometimes wrong.** About 8 of the 79 demotions are wrong by my own
  rule.
- **Coverage.** No PDFs, no paywalled press, no patents, English only, and one search
  provider.

**The engineering**

- **Untuned values.** The page and quote length limits, the near-duplicate threshold,
  the limit of 2 papers and the score weights were set by hand. The cluster threshold
  rests on 60 pairs.
- **One sector.** The engine is abstract by design, but only the polymers config was
  run. A second sector may show polymer assumptions in the code.
- **No local model provider.** The choice between paid APIs and local models that Flex
  asked for exists as an interface. The second provider, for OpenAI-compatible
  endpoints, was cut for the deadline.
- **Cost and time.** A run costs more than twice the first target, and a cached rerun
  misses its 2-minute limit.

## 8. Integration recommendations for Flex Partners

### 8.1 Using the output as it is

- **Read below the cut.** The 12 candidates in Appendix B passed the same gates as the
  cards and are specific by my labels, but they rank below 15. Until the score is
  fixed, a reviewer should read all 30 passed candidates and not trust the order inside
  the group of ties.
- **Treat the cost figure as a pointer.** Every figure comes with its verbatim quote
  and a link. Read the quote before using the number.
- **Check the "to verify" names before calling a gap open.** In my review this list
  named a commercial product that the searched pages had missed, and it changed my
  answer on that card.
- **Use the rejected lists.** `summary.md` also lists the clusters that the fit label
  rejected, with the reason, and the single-source leads: specific signals that the
  2-source gate holds back.
- **Run it more than once.** A run costs about $8.25. Two runs give mostly different
  lists, so one run shows only a part of what the corpus holds.

### 8.2 What I would change first

1. **The score.** It should separate the candidates and prefer specific statements,
   instead of counting sources up to a cap. I expect this one change to help with the
   granularity at the top, with the ground truth among the cards and with a part of the
   instability. I did not test it.
2. **The selection.** The specificity question should reach all clusters, not the first
   300 by source count. A cheaper model answered it for 300 clusters at $0.09 instead
   of $1.79, with a lower agreement with my labels (252 against 268 of 300). This
   trade-off should be tested.
3. **Split broad clusters** into their specific members, instead of dropping them.
4. **Bind the cost figure to the problem.** The check should accept a figure only when
   it measures the card's own difficulty.

### 8.3 Fitting the engine into the Flex process

- **Interview outcomes as training data.** Flex validates each candidate with the
  industry. If the outcome is recorded per card (the need holds or not), it becomes
  labeled data for the score weights and for the fit label. Today both rest on my own
  judgment.
- **A partner review and known pain points.** A Flex partner who reviews a sample of
  cards on the five questions would replace the weakest part of my evaluation, and a
  list of known needs from Flex would replace my ground truth.
- **Other sectors.** A new sector needs a config file with its value chain, query
  templates and seed domains, and a ground-truth file for the recall. I would add a
  second sector early, to test the abstraction. The cross-sector check that Flex wants
  is a new stage that searches the need of a card in the other sectors.
- **The other two tasks.** Technology Scouting can be added as new stages on the same
  models, providers and cache. Opportunity Scoring replaces the ranker behind its
  interface.
- **Paid API or local models.** One more LLM provider for OpenAI-compatible endpoints
  covers Ollama and hosted open-weight models. It is the first item of the next phase.
- **A service.** A web UI or a scheduled job can call `run_discovery` with a progress
  callback and read the run folders. The pipeline needs no change for this.

## Appendix A: The cards of the final run

The table lists the 15 cards. The last two columns are my review of the top 10. All
cards have a quantified cost. Cards 1 and 15 have an open solution gap, and the others
a partial one. The full cards are in `data/sample_runs/dev-stage15-d/summary.md`.

| # | Id | Title | Score | Counted sources | Passes the review | Worth an interview |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `cl0072` | Pyrolysis and gasification operators turn little plastic waste into new plastic | 0.92 | 4 | no | no |
| 2 | `cl0049` | Recyclers and manufacturers lack PCR feedstock as post-consumer plastic is lost in collection | 0.85 | 9 | no | no |
| 3 | `cl0065` | US MRFs and recyclers cannot economically sort and recover flexible packaging | 0.85 | 9 | no | no |
| 4 | `cl0031` | MRFs: plastic film and flexible packaging jam single-stream sorting equipment | 0.85 | 8 | yes | yes |
| 5 | `cl0007` | Mixed PE/PP recyclers get brittle, low-value blends from immiscible polyolefins | 0.85 | 7 | no | no |
| 6 | `cl0035` | Brand owners and converters cannot prove recycled plastic content without costly audits | 0.85 | 7 | yes | yes |
| 7 | `cl0033` | MRFs and recyclers cannot optically identify film, black and multilayer plastics | 0.85 | 6 | no | no |
| 8 | `cl0058` | E-plastics recyclers cannot optically sort shredded black electronics plastics by polymer | 0.85 | 6 | yes | yes |
| 9 | `cl0078` | Enzymatic PET recyclers face high enzyme costs scaling to industrial bioreactors | 0.85 | 6 | yes | no |
| 10 | `cl0002` | Mechanical recyclers cannot separate multilayer flexible films into quality recyclate | 0.85 | 5 | yes | yes |
| 11 | `cl0043` | Injection molding plants scrap parts because molding defects are detected too late | 0.85 | 5 | - | - |
| 12 | `cl0076` | Mixed polyolefin recyclers cannot afford compatibilizers at viable loadings | 0.85 | 5 | - | - |
| 13 | `cl0125` | PFAS manufacturers and importers face costly TSCA 8(a)(7) retrospective reporting burden | 0.85 | 5 | - | - |
| 14 | `cl0171` | WM Florida MRF struggles with 40% inbound contamination and soaked material | 0.85 | 5 | - | - |
| 15 | `cl0029` | Packaging converters lack recycled polymer feedstock to meet PPWR recycled-content targets | 0.84 | 3 | - | - |

Card 4 follows as it appears in `summary.md`. Every quote is a verbatim span of its
source page.

### 4. MRFs: plastic film and flexible packaging jam single-stream sorting equipment (`cl0031`)

Material recovery facilities cannot efficiently sort post-use plastic film and flexible packaging in single-stream systems because it tangles, wraps and jams sorting equipment, causing downtime, safety risks and contamination of paper and other commodity streams.

- Actor: Material recovery facilities (MRFs)
- Process: Sorting of post-use plastic film and flexible packaging in single-stream recycling
- Cost: Costly equipment downtime and safety risks to workers who clear snags
- Value-chain stage: collection and sorting
- Affected actors: MRF workers who clear snags from machinery, buyers of paper and fiber bales contaminated by film, mechanical recycling facilities downstream of MRFs, communities whose curbside programs cannot accept flexible plastics

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): downtime at least twice daily, averaging 20 minutes per incident, from conveyor jams and entanglement of unsuitable materials

> "Key issues contributing to this problem include conveyor belt jams and the entanglement of unsuitable materials in machinery. Preliminary observations suggest that downtime occurs at least twice daily, averaging 20 minutes per incident." (doi.org)

Existing solutions (gap: partial):

- [LUBO Non-Wrapping screens (Van Dyk Recycling Solutions)](<https://www.recyclingproductnews.com/article/33566/lubo-non-wrapping-screens-part-of-city-of-pheonix-mrf-upgrade>) (product): Keeps film from wrapping screen shafts but does not itself recover the film, which can still travel with paper and contaminate fiber streams.
- [AES Film & Bag Capture Systems](<https://advancedequipmentsales.com/turnkey-systems/film-bag-capture-systems/>) (product): No gap stated by the vendor, but vacuum capture elsewhere still lets many bags pass to the sorters, and it often relies on operators pulling bags at pre-sort.
- [Vacuum nozzles at Cascade Recycling Center (WM)](<https://www.cascadiadaily.com/2024/jul/10/intelligent-robotic-sorting-cuts-landfill-waste-risk-to-human-workers/>) (product): Many bags still get through to the sorters, so wrapping and contamination are only partly prevented.
- [AMP Robotics Vortex system](<https://resource-recycling.com/plastics/2023/02/28/grant-brings-film-recovery-tech-to-southeast-facility/>) (product): Targets only monomaterial PE bags and wraps, not multilayer flexible packaging like pouches and chip bags, and is at an early installation stage.
- [BRS Filmgrabber (Bollegraaf)](<https://www.bollegraaf.com/technologies/filmgrabber/>) (product): Removes just over 70% of film larger than A4, leaving smaller film and the remainder to reach downstream equipment.
- [CPScreen disc screen (CP Group)](<https://cpgrp.com/equipment/disc-screens/cpscreen/>) (product): Reduces wrapping by about 80% per vendor claim, but does not eliminate wrapping or remove film from the fiber stream.
- [Elliptical screen (ballistic separator) from Van Dyk Recycling Solutions](<https://www.recyclingproductnews.com/article/33566/lubo-non-wrapping-screens-part-of-city-of-pheonix-mrf-upgrade>) (product): Scalps residual 2D film from the container stream but does not separate film from paper or recover it as a clean commodity.
- [DATABEYOND FASTSORT-FILM optical sorter](<https://www.databeyond.com/blog/improving-plastic-film-recycling-with-databeyond-fastsort-film-optical-sorter>) (product): Limited to films of 50–300 mm, with no cost or maturity data, and sorts film already separated rather than preventing jams on a single-stream line.

To verify (named by the model, not found on a page): BHS Debris Roll Screen, Nihot Windshifter air separators, TOMRA AUTOSORT, Greyparrot Analyzer, Machinex SamurAI

Clusters with the same problem, merged into this card: `cl0021`

Independent sources (8), one excerpt each:

- "Collection of post-use plastic film presents a challenge, with many MRFs unable to accept the material because it quickly tangles in sorting equipment. This endangers workers tasked with resolving the snags and leads to costly equipment downtime." ([resource-recycling.com](<https://resource-recycling.com/plastics/2025/05/07/apr-training-highlights-challenges-in-film-recycling/>), industry_press, 2025-05-07, 4 more pages)
- "Film and flexible plastics have long been an operational challenge for material recovery facilities (MRFs). They can wrap around equipment, contribute to downtime and contaminate other commodity streams if not recovered properly." ([recyclingtoday.com](<https://www.recyclingtoday.com/article/film-and-flexibles-in-focus-pprc-webinar/>), industry_press, 2026-11-06)
- "But here’s the catch: FFP doesn’t belong in your curbside bin in most communities. That’s because flexible plastics can jam the sorting machines at MRFs, leading to safety risks and costly downtime." ([plasticsrecycling.org](<https://plasticsrecycling.org/resources/are-you-recycling-your-bag-full-of-bags-you-should-be/>), trade_association, 2025-04-10)
- "The North Gateway MRF, operated by Republic Services, was seeing problems with its traditional screening package. Its ONP screens were prone to getting wrapped up with stringy materials (namely plastic film bags, which have become a bane to sorting facilities nation-wide)." ([recyclingproductnews.com](<https://www.recyclingproductnews.com/article/33566/lubo-non-wrapping-screens-part-of-city-of-pheonix-mrf-upgrade>), industry_press, 2020-04-03, 1 more page)
- "If collected and transported to material recovery facilities (MRFs), or beyond to mechanical recycling facilities, film and flexible packaging can disrupt normal operations by clogging and damaging sorting machinery. While advanced technology exists to sort plastic film and flexible packaging, current options are often too expensive for smaller facilities to implement" ([ised-isde.canada.ca](<https://ised-isde.canada.ca/site/innovative-solutions-canada/en/plastics-challenge-improving-collection-andor-sorting-plastic-film-and-flexible-packaging>), government_report, no date)
- "A major issue at the facility is plastic bags and film, which invariably find their way into the recycling stream even though they are not accepted by single-stream curbside haulers. Product wrap, newspaper sleeves, produce bags and Ziplocs frequently get tangled in the sorting equipment, belts and drums at the MRF and can even force operations to temporarily shut down. Pulling bags or film out of machinery is a dangerous task." ([cascadiadaily.com](<https://www.cascadiadaily.com/2024/jul/10/intelligent-robotic-sorting-cuts-landfill-waste-risk-to-human-workers/>), industry_press, 2024-07-10)
- "Key issues contributing to this problem include conveyor belt jams and the entanglement of unsuitable materials in machinery. Preliminary observations suggest that downtime occurs at least twice daily, averaging 20 minutes per incident." ([doi.org](<https://doi.org/10.46254/na09.20240025>), academic_paper, 2024-06-04)
- "Municipal materials recovery facilities (MRFs) routinely experience significant downtime due to jams, mechanical failures, and safety-related stoppages, which limits throughput and undermines sustainability targets." ([doi.org](<https://doi.org/10.1016/j.mfglet.2026.08.022>), academic_paper, 2026-10-01)

## Appendix B: Specific candidates below rank 15

These 12 candidates passed every gate, and I labeled each as a specific need with
something to sell (label A). They are not among the 15 cards, because they have fewer
counted sources. The statements are shortened here. The full candidates are in
`08_candidates.jsonl` of the run folder.

| Id | Counted sources | Cost | Problem |
| --- | --- | --- | --- |
| `cl0032` | 4 | qualitative | Blown film converters get unstable melts and die build-up on recycled polyethylene, because the post-consumer feedstock varies. |
| `cl0046` | 2 | quantified | A film and bag extruder pays high electricity costs, because its outdated extrusion lines use excess energy per unit. |
| `cl0050` | 2 | qualitative | Polyolefin film processors that drop fluoropolymer processing aids face a long, costly qualification of the alternatives. |
| `cl0071` | 3 | quantified | Chemical recyclers of polyolefins get low selectivity and complex byproduct mixtures, with under 25% reusable monomers. |
| `cl0084` | 4 | quantified | Injection molders lose output when machines run slower than their validated cycle times and nobody addresses the cause. |
| `cl0085` | 2 | quantified | Injection molding plants lose machine time during color and material changeovers. |
| `cl0086` | 2 | quantified | An extrusion operation loses production to frequent unplanned downtime: 6,165 hours from January 2024 to October 2025, costing $6.2M. |
| `cl0088` | 2 | quantified | Injection molding plants lose machine time to long stops, because the stop length and cause are not recorded. |
| `cl0117` | 2 | quantified | Molders of high-priced engineering resins lose material in startups, because the resin is not dried before the machine starts. |
| `cl0121` | 2 | quantified | A Tier 1 automotive molder needs seven to eight months of flammability testing to approve a flame-retardant additive. |
| `cl0133` | 4 | quantified | Film converters on single-layer lines produce films with a thickness variation of up to plus or minus 10%. |
| `cl0170` | 3 | quantified | A MRF sent plastic film to the landfill and contaminated its fiber bales, so it paid landfill fees and sold lower-quality bales. |

Two of them are ground-truth items: `cl0050` (PFAS processing aids) and `cl0085` (color
and material changeovers).

## Appendix C: Main config values of the final run

The full config, with a comment on every key, is `configs/run.default.yaml`. The sector
config is `configs/sectors/polymers.yaml`.

| Key | Value |
| --- | --- |
| Search provider | Exa, 10 results per query |
| Embedding model | `BAAI/bge-base-en-v1.5`, local, on CPU |
| Extraction, cluster statement, pass-2 queries, pass-2 page read | Claude Haiku 5.5, low effort |
| Venture fit | Claude Sonnet 5.5, low effort |
| Card grouping | Claude Sonnet 5.5, medium effort |
| Solutions check, card synthesis | Claude Opus 5.5, medium effort |
| `fit_candidates` | 300 clusters get a venture-fit label |
| `top_k_clusters` | 35 clusters get the second search and the check |
| `max_cards` | 15 |
| `max_cost_usd` | 9.0 |
| `discovery_start_date` | 2023-11-16 |
| `cluster_distance`, `cluster_linkage` | 0.17 (cosine), average |
| `near_duplicate_overlap` | 0.6 |
| `min_independent_sources` | 2 |
| `max_paper_sources` | 2 |
| Score weights | sources 0.4, cost 0.3, gap 0.3 |
| `min_page_chars` | 700 |
| `max_chunk_chars` | 40,000 |
| Quote length | 30 to 500 characters |

## Appendix D: Deliverables of the brief

| Deliverable | Where |
| --- | --- |
| Short research report | this document |
| Working prototype or notebook | the package in `src/opportunity_engine/`, the command `opportunity-engine`, and `notebooks/demo.ipynb` |
| Sector corpus and sample dataset | `configs/sectors/polymers.yaml` (seed sources and queries) and `data/sample_runs/dev-stage15-d/` (the pages, statements, clusters and candidates of the final run) |
| Structured cards | `cards.json` and `summary.md` in the same run folder |
| Input and output JSON | Input: the two config files in `configs/`, in YAML. Output: `cards.json` and one JSONL file per stage. The card schema is exported from the `OpportunityCard` model. |
| Evaluation results | section 6, `eval/evaluation.md` in the run folder, and section 3 of the notebook |
| Limitations and integration recommendations | sections 7 and 8 |
