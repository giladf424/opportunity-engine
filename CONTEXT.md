# Project Context: opportunity-engine

Last updated: 2026-11-28

This file is the single source of truth for the project background and decisions.
Section 3 holds what I decided, section 5 holds what is still open.

## 1. Project

### 1.1 Flex Partners AI

- Israeli venture builder (flxpartners.com). It holds an exclusive license from the Israel
  Innovation Authority (IIA) to run the academic knowledge commercialization accelerator.
- Their model is "demand first": they start from a validated industrial need, then source
  a proven technology for it (academia, startups, defense, parallel markets) and build a
  venture around the match.
- Three ways they create value: new ventures, product innovation, and operational
  transformation.
- My contact is Pini Kamri, the chairman. I can ask him questions, but he is not always
  available, so I decide on my own whenever I can.

### 1.2 The course project

- Final project of the NLP course at Afeka, done together with Flex Partners. The full
  brief is in Appendix A.
- The brief asks for a working AI pipeline (not only a market report) that discovers,
  structures, scouts or scores industrial opportunities in construction, polymers/plastics
  or energy.

### 1.3 My scope

- Solo project.
- Sector: polymers / plastics.
- Task: AI Market Need Discovery only. All teams do this task; teams differ only by sector.
  There is no separate cross-sector team.
- Output: structured Opportunity Cards for pain points that a startup could be built
  around.

## 2. What Flex Partners said in the meeting

- They want an engine that runs in the background, takes parameters, and returns a
  prioritized list of needs across a sector that could be strong venture ideas. A need can
  be a market failure inside the sector, or an innovation that a breakthrough venture can
  be built around.
- After the engine, Flex validates the candidates with the industry itself. If the need
  holds, they build a venture. If not, they drop it.
- Cross-sector: after I find a need in one sector, they want to check whether the same
  need exists in other sectors, because that increases the market size. Pini prefers a
  fully abstract engine that I apply to plastics first and to other sectors later (he
  also mentioned food).
- Search and synthesis should be separate stages, possibly with different models. The
  model that searches best is not necessarily the one that synthesizes best. He mentioned
  Perplexity, and search engines that work only through an API, as stronger at search than
  general chat models. The raw search results go to another model for synthesis and
  economic assessment.
- When the engine starts, the user chooses whether to use paid API calls or open-source /
  local models. Working without APIs is also fine.
- He asked which platform I would use and mentioned AWS as an option.
- Working language and sources: English.
- If I also build the other two tasks (Technology Scouting, Opportunity Scoring) they
  will be happy, but the focus is Market Need Discovery.
- He promised to send sources, the Opportunity Card template, example JSON, scoring
  criteria and known pain points. Nothing arrived, so I proceed without them.

## 3. Decisions

### 3.1 Scope and phases

- Phase 1 (course submission): polymers, Market Need Discovery, working end to end.
- Phase 2 (after grading): cross-sector abstraction, Technology Scouting, Opportunity
  Scoring, web UI, and optional regulation and market-size checks. The goal is further
  development and a possible sale to Flex Partners or another company, or portfolio use.
- Phase 2 must also include an LLM provider for local or open-weight models (not built
  in phase 1, see 3.15). A cheap relevance filter before extraction, with Jev as one
  candidate, stays a phase 2 option (see 5.4).
- The design must make phase 2 an extension, not a rewrite (see 3.8).
- The project is standalone. I do not coordinate interfaces with other teams.
- The deadline is 2026-11-29, confirmed by the lecturer (it was 2026-11-19). I prefer
  the simplest option that meets 3.3 and mark the rest as phase 2. I give time
  estimates when relevant.
- Phase 1 runs locally (laptop, WSL). Cloud deployment (for example AWS) is phase 2.

### 3.2 Materials I create myself

- The source corpus: a seed of 10-15 sources and its expansion, including which source
  types I trust. The committed corpus holds URLs, metadata and short quotes. Full page
  text stays in a git-ignored cache, because the repo may be public.
- The Opportunity Card template and the JSON input/output schemas.
- Mock data if needed, and a ground-truth set of known pain points (3.5).
- The evaluation and the human review.

### 3.3 Definition of a win

The pipeline cannot prove that an opportunity is genuine. Flex validates candidates with
the industry. A realistic win is: a Flex partner reads the top 5 cards and agrees that at
least some of them are worth an industry interview. To get there, each card must be backed
by evidence: several independent sources, a stated cost or impact, and an
existing-solutions check.

A Flex review is not available before submission. The acceptance criteria for phase 1
rest on the author's own review of the cards.

### 3.4 Granularity test

A pain point has the right size when it names a specific actor, a specific process and a
measurable cost.

- Too broad: "plastic waste".
- Right size: "Recyclers cannot sort black plastic, because NIR (near-infrared) sorters
  cannot detect carbon-black pigment."

### 3.5 Ground truth

I build a small set of known, well-documented polymer pain points (like the black plastic
example). The pipeline should rediscover them. If it does not, something is broken. This
set also gives me a recall metric for the evaluation.

### 3.6 Existing-solutions check is part of the core

Every candidate is checked for existing solutions (startups, products, research) before it
becomes a card. Without this check, the pipeline surfaces problems that ten startups
already solve. Regulation checks and market sizing stay optional for phase 2.

### 3.7 Search, then synthesize

Retrieval and reasoning are separate stages. Each model and each search engine sits behind
an interface, so I can swap the provider per stage and switch between paid APIs and local
models through config. This also covers the API-or-local requirement from Flex.

### 3.8 Prototype form and extension points

- A Python package with a CLI, plus one demo notebook for the report.
- The core entry point is the library function
  `run_discovery(config, progress, providers, run_id) -> list[OpportunityCard]`. The CLI
  (`opportunity-engine run`) is a thin wrapper around it.
- The pipeline reports progress through a callback that gets one event when a stage
  starts, one after each search or LLM call, and one when the stage finishes (build
  stage 12). Call events exist because the page read alone is about 900 calls.
- The providers can be passed in, so tests and a later UI can run the pipeline with
  their own.
- Every run writes its outputs to a run folder keyed by a `run_id`.
- All data types are Pydantic models.
- Sector-specific content lives in sector config files, so a new sector is a new config,
  not new code.
- Why: a later web UI (for example FastAPI with background tasks and streamed progress) can
  call the same function without changing the pipeline, and the other two tasks can reuse
  the same models and providers.

### 3.9 Constraints from Flex

- No tool constraints, except the API-or-local option.
- No confidentiality limits on what I send to external APIs.
- I may publish the project (GitHub, portfolio).
- The repo has no license file for now, so all rights are reserved while the code can
  still be public. This keeps a later sale possible.

### 3.10 Output size

- "Extract and cluster 10-15 pain points" in the brief describes the deliverable I
  present, not what every run must emit (my reading, not confirmed by Flex).
- The number of cards is a config parameter (`max_cards`, default 15), not a constant.
- The pipeline never pads. If fewer candidates pass the evidence thresholds, it returns
  fewer cards.
- The submitted dataset is the final run, which should give 10-15 cards.
- `summary.md` also lists "single-source leads", apart from the cards and not ranked.
  A lead is a candidate with exactly 1 independent source, a quantified or qualitative
  cost, all three granularity fields, a gap that is not solved, and no "no" on a
  venture-fit label (3.21). Quantified leads come first, and the list is cut at `max_leads`
  (default 20), with the total stated. They are not cards and do not pad the list. They
  show specific signals that the 2-source gate holds back.

### 3.11 Ranking

- Phase 1 ranks cards by evidence strength only. The Project / Venture / Monitor
  recommendation stays in phase 2 (Opportunity Scoring).
- The rank is a transparent formula over card fields: number of independent sources,
  presence and strength of a cost or impact signal, and size of the solution gap. The
  weights live in config.
- It is not an LLM judgment of attractiveness, and it does not include market size,
  feasibility or ROI. Those belong to Opportunity Scoring.
- Every card shows its score breakdown, so the order is explainable.
- Ranking sits behind an interface, so phase 2 Scoring can replace or extend it without
  changing the pipeline.
- Order (build stage 11, see D46): the score total, then the number of counted sources
  (3.12) without the cap of 5, then the cluster id. The list is then cut at
  `max_cards`.

### 3.12 Opportunity Card schema

- Problem: `statement` (one sentence) plus `actor`, `process` and `cost`. A card with an
  empty field fails the granularity test (3.4).
- The card model is strict: `actor`, `process`, `cost` and `score` are required, so the
  exported JSON schema matches what a published card holds. A separate `Candidate` model
  holds the same content with optional fields and the gate that rejected it. The ranker
  turns the passed candidates into cards.
- Evidence item: `id`, `url`, `domain`, `quote`, `published_date`, `source_type`,
  `retrieved_at`. The `id` is the first 8 hex characters of a SHA-256 hash of the URL and
  the quote. The quote is verbatim, and the code checks that it appears in the fetched
  page text. Items that fail the check are dropped.
- Quotes of a pain statement (decided in build stage 7):
  - Extraction returns 1 to 3 excerpts per statement. Each excerpt is one passage of
    consecutive text, and a statement whose problem and cost sit in different places of
    the page uses one excerpt per place. Each excerpt becomes its own evidence item.
  - The check compares normalized text: NFKC, curly quotes and dashes turned into ASCII,
    whitespace collapsed, case kept. When the excerpt is not found as given, it is
    searched again without quote marks at its ends and punctuation at its end.
  - The stored excerpt is the matching span cut from the original page, so it is
    verbatim.
  - An excerpt longer than `max_quote_chars` (default 500) is cut to its leading whole
    sentences. It is rejected only when its first sentence alone is too long, or when the
    result is shorter than `min_quote_chars` (default 30). Both values are untuned
    placeholders.
  - A statement is kept when at least one excerpt passes. Every rejected excerpt is
    recorded with its text and reason, and every cut excerpt with its original text.
  - Measured in build stage 7: D35 and docs/PROMPT_HISTORY.md (extraction, versions 1
    and 2).
- Independent sources (rule set in build stage 10, see D43): the pages of the evidence
  items are grouped by site, except that a page typed `academic_paper` is a source of
  its own, because `doi.org` and the publisher sites hold many unrelated papers. Groups
  are then merged when two of their pages are near-duplicates: at least
  `near_duplicate_overlap` (0.6) of the word 5-grams of the shorter page appear in the
  other. The count of groups is the number of independent sources, and the card lists
  the groups (`source_groups`). So one press release republished on five sites counts
  as one. Known weakness, to be stated in the limitations: articles that rewrite the
  same press release in their own words still count separately.
- Counted sources (build stage 15, see D59): at most `max_paper_sources` (2) academic
  papers count toward the source gate, the score and the tie-break. The card holds both
  numbers, `independent_sources` and `counted_sources`.
- Cost signal: `level` (`quantified`, `qualitative` or `none`), `text`, and the `id` of
  the evidence item that states it.
- Existing solutions: a list of `name`, `url`, `type` (startup, product or research) and
  `gap`, plus an overall `solution_gap` (`open`, `partial` or `solved`). Solved cards stay
  in the run folder but are excluded from the ranked output. The `url` of a solution is
  the pass-2 page it was found on (see 3.20).
- Other fields: `title`, `affected_actors`, `value_chain_stage` (from the sector
  taxonomy), `sector_tags` (a list), optional `why_now` (not scored), `score`, `run`
  metadata (`run_id`, timestamp, config hash, models, `schema_version`), and an `id`.
  The `id` is the cluster id (for example `cl050`), so a card links to the cluster,
  check and candidate files of its run, and the rank is its position in `cards.json`.
  There is no confidence field, because the score breakdown covers it.
- The card carries `mixed` from its cluster (see 3.16). The summary marks a mixed card
  for review, and the flag does not change the score.
- The card lists in `related_clusters` the clusters that were merged into it (3.21).
  With this field and `counted_sources`, `schema_version` is 1.1.
- Card synthesis (build stage 10): the gates run first, and one LLM call per passed
  candidate writes only `title`, `value_chain_stage`, `affected_actors` and `why_now`.
  The statement, actor, process and cost stay as the cluster has them, and
  `sector_tags` is copied from the sector config. A problem that fits no stage of the
  taxonomy gets the stage `other` and stays a card. Only a failed call rejects a
  candidate (gate `synthesis`).
- A candidate records every gate that failed, not only the first. Clusters outside the
  top K are candidates too, rejected by `not_checked`.
- The card also carries `unverified_solutions` (see 3.20), marked as names to verify.
- Score: `w_s * sources + w_c * cost + w_g * gap`, each component between 0 and 1.
  `sources` is min(counted sources, 5) / 5. `cost` is 0 for none, 0.5 for qualitative
  and 1 for quantified. `gap` is 0.5 for partial and 1 for open. Starting weights are 0.4,
  0.3 and 0.3. The card stores the components, the weights and the total.

### 3.13 Fixed pipeline with two search passes

- The pipeline is deterministic plain Python, with no agent loop and no orchestration
  framework.
- Pass 1 is broad discovery from the sector config queries.
- Pass 2 runs after clustering, for the first K clusters by preliminary score that the
  venture-fit label did not reject (K in config, default 35, see 3.21). Each cluster
  gets 2 queries for existing solutions, plus 1 for cost when it has no quantified cost
  signal, plus 1 for corroboration when it has fewer evidence sites than the source
  gate (see 3.20). A cheap LLM writes the queries from the cluster statement, one call
  per cluster.
- A bounded agentic search loop is a phase 2 option, as another query planner behind the
  same search stage.

### 3.14 Search provider and source strategy

- Exa is the only live search provider in phase 1. Its search call returns the page text
  with the results, so the pipeline has no separate fetch-and-clean stage.
- Two implementations sit behind `SearchProvider`: Exa, and a replay provider that reads
  the on-disk cache. Replay is a mode of the configured provider (`search.replay: true`),
  because the cache entries are stored under the name of the provider that wrote them.
  In replay mode no request is sent, no API key is needed, and a query that is not in the
  cache is an error. Tests and the notebook use replay.
- `--replay` on the CLI, and the notebook, also answer every LLM call only from the
  cache, and a missing answer stops the run (build stage 16, see D64). Search replay
  with fresh LLM calls needs `search.replay: true` in the config file. A second live provider (for
  example Tavily) is added only if time remains.
- The Exa request asks for the full page text with no length cap. Extraction sends a
  page whole up to `max_chunk_chars` (default 40,000 characters, an untuned
  placeholder), and splits a longer page at blank lines into parts of at most that size,
  one call per part. Quotes are checked against the full page. The limit rests on 4
  long pages (D36).
- The spend estimate uses the cost that Exa reports in each response, and the configured
  price only when the response has none.
- A run has 80 pass-1 queries and up to 140 pass-2 queries. A quarter of pass 1 is
  open web, and three quarters are restricted to a seed group.
- Pass-1 query texts come from the query templates in the sector config. A template with
  the `{stage}` placeholder gives one text per value-chain stage, and a template without
  it is one text as written, for topics that are not tied to one stage. Each text is
  issued once on the open web and once per seed group, restricted to the domains of
  that group (D53). The polymers groups are press (5 domains), associations (4) and
  institutions (4).
- The polymers config (build stage 13) has 10 templates: 2 with `{stage}` and 8 that
  name a kind of problem (workforce, regulation, quality, downtime, costs, supply,
  testing, equipment). That gives 20 texts and 80 queries. No text names the mechanism
  of a ground-truth item, and a test checks it against the `leak_terms` of the items
  (D49).
- The taxonomy is the six value-chain stages of the dev runs. Workforce is not a stage
  (D51).
- Pages with less than `min_page_chars` characters of text (default 700, an untuned
  placeholder) are dropped before extraction and counted. This removes paywall teasers
  and landing pages.
- A query that still fails after the retries is recorded and skipped. The search stage
  stops the run only when every query fails. In replay mode a query that is not in the
  cache always stops the run.
- A domain in the source-type list also covers its subdomains.
- Evidence sources count toward a card: industry press, trade associations, government and
  EU reports, academic papers, NGO reports and company reports.
- Lead-only sources can surface a pain point but do not count as evidence: forums and
  vendor marketing pages. Vendor pages are still used for the existing-solutions check.
- Patents are skipped in phase 1. They belong to Technology Scouting.
- The source type comes from a domain list in the sector config. The extraction call
  also classifies every page, by who wrote it and why, not by its topic. For unknown
  domains the LLM type is used, with `other` for a page that fits no type. For a listed
  domain the domain type wins, except that an LLM type that is lead-only (forum, vendor
  marketing) replaces an evidence type. The LLM can demote a page, never promote it.
  Every demotion is recorded with the domain type, the LLM type and the number of
  statements. A page of type `other` does not count as evidence (D44), but an LLM
  answer of `other` does not demote a listed domain.
- Vendor marketing means a page written or paid for by the company that sells what it
  presents: product pages, supplier listings, sponsored or contributed articles, case
  studies, and press releases published unchanged. A staff article about one product
  stays industry press. The definition goes by authorship, because a looser one
  demoted staff articles (D33).
- The seed list is 13 domains in three groups in the sector config: Plastics Today,
  Plastics Technology, Recycling Today, Plastics Recycling Update, Sustainable Plastics,
  British Plastics Federation, Plastics Europe, Association of Plastic Recyclers, Plastics
  Recyclers Europe, EU JRC, US EPA, OECD and the Ellen MacArthur Foundation. Plastics
  News was removed because it is paywalled (D50). It keeps its source type.
- Date range: the last 3 years for discovery and for the cost and corroboration queries
  of pass 2, and no date limit for the existing-solutions queries. The config holds the
  discovery range as an absolute start date (`discovery_start_date`, default
  2023-11-16), because a start date computed from the run day would change the search
  cache key every day.
- The Exa smoke test of 2026-11-16 (cost per request, page lengths, dates, relevance)
  is in docs/RUN_LOG.md. One finding limits the corpus: none of the 109 results was a
  PDF, so reports arrive only through their HTML pages or through news about them.

### 3.15 Model per stage

| Stage | Model | Measured on `dev-stage15-d-r2` |
| --- | --- | --- |
| Pain point extraction, 503 pages (see 3.14) | Claude Haiku 5.5, low effort | $0.83 (613 calls) |
| Canonical statement per cluster (see 3.16) | Claude Haiku 5.5 | $0.08 (341 calls) |
| Venture-fit labels, 300 clusters (see 3.21) | Claude Sonnet 5.5, low effort | $1.79 |
| Pass-2 query writing | Claude Haiku 5.5 | $0.01 (35 calls) |
| Pass-2 page read (see 3.20) | Claude Haiku 5.5, low effort | $1.43 (1,284 calls) |
| Existing-solutions and cost check | Claude Opus 5.5 | $2.18 (34 calls) |
| Card grouping, one call (see 3.21) | Claude Sonnet 5.5 | counted with the synthesis |
| Card synthesis (see 3.12) | Claude Opus 5.5 | $0.71 (29 calls with the grouping) |
| Embeddings | local `bge-base-en-v1.5` through `fastembed` on CPU (see 3.16) | free |

- The models are set per stage in config. The costs in the table are measured on the
  repeat run `dev-stage15-d-r2`, where every LLM call was paid (its `usage.json` is in
  `data/sample_runs/`). The costs of the earlier dev runs are in docs/PROMPT_HISTORY.md
  and docs/RUN_LOG.md.
- The effort is set per stage in config too: `low` for extraction, the cluster statement,
  the pass-2 queries and the pass-2 page read, and `medium` for the solutions check and
  the synthesis. Without it Sonnet 5.5 runs at `high` and Haiku 5.5 at `medium`, and the
  thinking tokens are billed as output. The values are untuned.
- An LLM call takes a system prompt (the instructions) and a user message (the page or
  the cluster), so untrusted web text never sits in the same string as the instructions.
- The server-side refusal fallback is not used. A refused or cut-off call raises an error
  that carries its usage, and the stage that called decides what to do (for extraction:
  skip the page). API errors such as a wrong key stop the run.
- Claude Opus 5.5 writes the verdict and the card header since build stage 15 (D62).
  The grouping stays on Sonnet.
- No Batch API in phase 1, because results can take up to an hour.
- Every LLM call returns a Pydantic model through structured outputs, and is cached on
  disk. The cache key holds the model, the effort, the system prompt, the user message
  and the JSON schema of the response, so a changed response model does not match an old
  entry.
- The current Claude models do not accept a temperature setting. Reproducibility rests on
  the on-disk cache, and the consistency metric measures the rest.
- There is no separate relevance filter. Extraction runs on every page, and an irrelevant
  page returns zero pain points. Jev is not used in phase 1 (see 5.4).
- Not built in phase 1, required in phase 2: a second `LLMProvider` for an
  OpenAI-compatible endpoint. The same class covers Ollama on the laptop or the Jetson and
  hosted open-weight models. It was a stretch goal, and it was cut on 2026-11-28 for
  the deadline (D17).

### 3.16 Deduplication and clustering

- Extraction labels each pain statement with a cost level (`quantified`, `qualitative`
  or `none`), and each cluster carries a cost level too. Search pass 2 needs it before
  the solutions check exists.
- Each pain statement is embedded together with its actor and process, as
  "statement Actor: x. Process: y.". On the labeled pairs this beat the statement alone
  for all four models tried (docs/RUN_LOG.md).
- Agglomerative clustering with average linkage on cosine distance groups the
  statements, so the number of clusters is not chosen in advance. The threshold
  (`cluster_distance`) and the linkage (`cluster_linkage`) are in the config.
- The model and the threshold were set in build stage 8 on 60 statement pairs from the
  stage 7 dev run, labeled same or different (labels by Claude, reviewed by the author),
  in `configs/ground_truth/polymers_pairs.yaml`. 12 pairs are same.
  The comparison of the models and of the thresholds is in D37 and docs/RUN_LOG.md.
- Only a cluster with two or more members gets a Haiku call, which writes the canonical
  statement, actor, process and cost. A one-member cluster copies its member's fields,
  because there is nothing to combine and a rewrite could drift from the excerpts. A
  one-member cluster still competes for search pass 2 and stays in the run folder.
- The call sees at most `max_cluster_members` members (default 12, an untuned
  placeholder), those with the most concrete cost first. It also returns `mixed`: true
  when the members describe more than one problem. The flag is reported only; the LLM
  does not split or merge clusters in phase 1. A failed call leaves the cluster with the
  fields of its top member, and the failure is recorded.
- The cost level of a cluster is the strongest level among its members, set by the code.
- The preliminary score that selects the top K clusters for search pass 2 is
  `w_sources * min(evidence sites, 5) / 5 + w_cost * cost value`, with the card weights.
  An evidence site is the registrable domain of a member that is not lead-only, so
  subdomains count as their site (`tldextract` with its bundled suffix list, no
  network). Near-duplicate grouping stays in build stage 10.
- Cluster ids are `cl001` and up, in the order of preliminary score, then size, then the
  position of the first member.
- The dev run of build stage 8 is in docs/PROMPT_HISTORY.md (cluster statement,
  version 1).

### 3.17 Evaluation

- Ground truth: 11 known pain points, each with 1-2 reference URLs, written before
  looking at any pipeline output. All were confirmed as documented by a web search on
  2026-11-15:
  1. Black plastic is not sortable by NIR.
  2. Multilayer flexible packaging cannot be recycled mechanically.
  3. Food-grade recycled polyolefins are scarce.
  4. Recycled polyolefins have an odor that limits their use.
  5. PVC traces degrade PET during recycling.
  6. Pellet loss, and the new EU rules on it.
  7. PFAS processing aids are being phased out in film extrusion.
  8. Recyclate quality varies between batches.
  9. Buyers cannot check recycled-content claims, because they rest on mass-balance
     accounting.
  10. Color and material changeovers cost molders and extruders machine time and purge
      scrap.
  11. Injection molders cannot find skilled process technicians.
- Lithium battery fires at sorting plants were dropped from the list, because it is a
  waste-sector problem and not a polymer one. Items 10 and 11 were added to balance a list
  that leaned toward recycling.
- The items are in `configs/ground_truth/polymers.yaml`, each with a statement, an
  actor and a process (embedded like a cluster), its reference URLs and its
  `leak_terms`. The URLs were not stored on 2026-11-15, so they were collected again on
  2026-11-20, after dev outputs existed. The 11 items did not change.
- Recall: ground-truth items found among all clusters, and among the top 15 cards. A match
  is proposed by embedding similarity and confirmed by hand.
- Matching (build stage 14, see D54): the unit is the statement. An item gets as
  proposals its 10 nearest statements, its 5 nearest statements from blind pages, its
  10 nearest statements that contain one of its `leak_terms`, its 3 nearest cards and
  the cards of its proposed statements. The proposals are in `eval/matches.yaml` in the
  run folder, where I set `confirmed` on each. Only confirmed matches count, and a
  report with unreviewed proposals is marked provisional. A label is keyed by a hash of
  the page URL and the statement text, so it can be carried to a later run. Claude
  fills `suggested` as a first label, true only when the statement names the specific
  difficulty of the item and not its wider topic, and I decide `confirmed`.
- A page is blind when at least one `{stage}` text returned it.
- Blind recall (D52): the same count on statements from pages that the 12 `{stage}`
  texts returned. Three problem-kind texts share a topic with an item (workforce,
  downtime and scrap, traceability), so the full recall is optimistic.
- Precision: the author reviews the top 10 cards on four yes/no questions (the problem is
  real, the granularity is right, the evidence supports it, it is not already solved). A
  card passes with four yes. A fifth question, "worth an industry interview", measures
  usefulness (3.3) and is reported apart. The answers are in `eval/review.yaml`.
- Quote check: the evaluation tests again that every quote of every card is a
  substring of its page text in the search cache (A5).
- Consistency (changed in build stage 14, see D55): 3 runs with fresh LLM calls,
  measured as the average overlap of the top 10 of every two runs. The final run is run
  1, and 2 more runs use `--no-llm-cache`. Pass 1 comes from the search cache. Pass 2
  is searched live, because the rewritten queries are not in the cache, so `--replay`
  cannot be used. A consistency run costs about $7.7. The metric does not include the
  variance of the pass-1 search.
- Cost and time are logged per stage in the run folder.
- Ablations, all free: re-rank without the existing-solutions check, count sources
  without near-duplicate grouping, and count sources without the demotions of the
  extraction stage (the domain type is in `02_pages.jsonl`, the final type on each
  statement). The third shows how much evidence the demotion rule removes and which
  candidates change gate or rank. It adds the demoted pages back by site, without the
  near-duplicate test, so it is an upper bound.
- Cards of different runs are paired by embedding distance and confirmed by hand
  (`eval/consistency.yaml`), because cluster ids differ between runs.
- The commands are `opportunity-engine evaluate propose` and `evaluate report`.
- An LLM judge compared against the author's labels was a stretch goal. It is cut
  (section 7).
- Evaluation budget: about $10 to $15.
- Targets (proposals with no data behind them yet): at least 70% of the ground truth in
  the clusters and 50% in the top 15 cards, at least 6 of the top 10 cards passing the
  review, and an average top-10 overlap of at least 60% across 3 runs. They are targets,
  not conditions for submitting. A missed target is reported with its measured value and
  the likely reason.

### 3.19 Card gates and run limits

- A cluster becomes a card only if it has at least 2 counted sources (3.12), a cost
  signal that is quantified or qualitative, all three granularity fields filled, and a
  solution gap that is open or partial. The thresholds live in config. Since build
  stage 15 it must also not be labeled not addressable or not specific, and not repeat
  a better-ranked card (3.21).
- A fresh run costs at most $9 (D63) and takes at most 30 minutes. The first target of
  $3.5 is not met: a fresh run is about $8.25 (4.3). A run stops when its estimated
  spend passes `max_cost_usd` from config.
- The budget is checked before every search and LLM call, not between stages (D47). A
  stopped run keeps its finished stage files, `usage.json` and `diagnostics.json`, and
  has no `cards.json`.
- A fully cached rerun makes no API call, takes under 2 minutes, and gives an identical
  `cards.json`, apart from `run.run_id` and `run.timestamp` on each card. Measured in
  build stage 16: no paid call and identical cards, but about 170 s, because the
  embeddings are computed again on every run. The time limit is missed and stays. The run
  metadata stays on every card, so a card copied out of the file can still be traced to
  its run and config.
- The LLM cache can be turned off per run while the search cache stays on, for the
  consistency metric. Off means that the run neither reads nor writes LLM entries, so
  the consistency runs do not replace the entries of an earlier run.
- The prices for the spend estimate live in the run config, per model and per search
  provider. A config that names a model or a search provider without a price is
  rejected.
- `usage.json` holds, per stage, the paid calls, the cached calls, the tokens, the cost
  and the wall time.
- The full requirements list (F1 to F12, A1 to A7) is in docs/REQUIREMENTS.md.

### 3.18 Storage and report

- Files only, no database. Each run has a folder with a config snapshot, one JSONL file
  per stage, `cards.json`, a readable summary and a usage file.
- Build stage 12 added three files that the evaluation needs: the pass-2 queries, the
  page notes of pass 2 (the excerpts of a demoted pass-2 page exist only there), and
  `diagnostics.json` with everything a stage skipped, dropped, cut or failed on (D48).
  The layout is in docs/ARCHITECTURE.md.
- The search and LLM cache is shared across runs and git-ignored.
- The final run is committed as the sample dataset, without full page text, in
  `data/sample_runs/<run_id>/`: the final run whole, and the cards, config and usage of
  its two consistency runs. The folder names are the run ids, because the evaluation
  files name the runs by id.
- The report is `docs/report.md`, written in Markdown: introduction and Flex context,
  problem definition and definition of a win, pipeline design, corpus and sources, card
  schema, evaluation method and results, limitations and integration recommendations
  for Flex. The body is 11 pages (the plan was 8-10). Its numbers and its three charts
  come from the notebook and are not computed again.
- The appendices hold the table of the 15 cards, one card in full, the 12 specific
  candidates below rank 15, the main config values and the deliverables of the brief.
  The 15 full cards are in `summary.md` of the final run.
- The delivered format is a PDF, `docs/report.pdf`, committed (build stage 18).
  `scripts/build_report.py` turns the Markdown into an HTML page, and a Chromium browser
  prints the page. The command is in the script. The page is not committed, because it
  loads Mermaid from a CDN to draw the pipeline diagram.

### 3.20 Search pass 2 and the solutions check

Decided in build stage 9.

- Query writing: one Haiku call per top-K cluster returns 2 existing-solutions queries
  (one for products sold today, one for startups, pilots and research), a cost query
  when the cluster has no quantified cost, and a corroboration query when the cluster
  has fewer evidence sites than `min_independent_sources`. The code decides which
  queries are wanted. All queries go to the open web.
- Corroboration is a config switch (`search.corroboration`, default on). It exists
  because a one-member cluster fails the 2-source gate unless pass 2 brings a second
  source, and specific, buyer-level pains were mostly one-member clusters on the dev
  run. With the switch off, the same run gives a free ablation.
- A failed query-writing call is recorded, and its cluster gets no pass 2.
- The check has two steps:
  1. Page read (Haiku, low effort): one call per cluster and page. It notes whether the
     page states the same problem (with 0 to 2 excerpts), a cost with its excerpt, the
     named solutions (name, type, what it does, the stated limit, one excerpt) and the
     page type. The code verifies every excerpt as in extraction, and drops a solution
     or a cost whose excerpt is not on the page. A long page is split as in extraction.
  2. Verdict (Opus, medium effort): one call per cluster on the page notes, not on the
     pages. It returns the existing solutions with their gap, the overall
     `solution_gap` and the cost signal.
- Why two steps: one Sonnet call that reads 30 pages of about 7,000 tokens costs about
  $0.40 per cluster, so about $14 for 35 clusters, against a run limit of $9 (it was
  about $10 for 25 clusters against $5 when this was decided).
- Solutions come only from pass-2 pages. The `url` of a solution is the page it was
  found on, and the code drops a solution whose url is not a page of the cluster with a
  noted solution. The reasons: no invented names or links, current data, the same
  result on every run, and the same behavior with a weaker local model.
- The price of that rule is a false "open" when the searches miss a known solution. So
  the verdict also returns `unverified_solutions`: names the model knows from its own
  knowledge that no page showed. They are stored on the check and shown to the reviewer
  as "to verify". They do not change the gap or the score.
- The cost signal cites one excerpt by its id: an excerpt of a cluster member, or a
  problem or cost excerpt of a pass-2 page. Excerpts from lead-only sources cannot be
  cited. An id that is not in the list gives level `none`, and the case is recorded.
- The source type of a pass-2 page follows the extraction rule: the domain list, and
  the LLM can demote a page, never promote it. Demotions are recorded.
- The evidence that a check adds to its cluster is the problem and cost excerpts of the
  pass-2 pages that are not lead-only.
- A cluster whose solutions queries all failed gets no verdict, because "no results"
  must not read as "open". A solutions query that returns zero pages still counts as a
  search, and the gap can then be `open` with an empty solutions list.
- A failed page read or verdict is recorded and skipped.
- The dev run of build stage 9 is in docs/PROMPT_HISTORY.md (test setup of the build
  stage 9 prompts) and docs/RUN_LOG.md. Known weaknesses after two prompt versions:
  the same-problem test of the page read is still lenient, and the cost choice of the
  verdict still accepts figures about a neighboring problem.

### 3.21 Venture fit, atomic statements and card grouping

Decided in build stage 15. The prompts and their measurements are in
docs/PROMPT_HISTORY.md.

- Atomic statements (D57): extraction returns one entry per problem and cause, and the
  statement starts with the actor.
- Venture fit (D56, D61): the first `fit_candidates` clusters (300) get one Sonnet
  call with two labels. Addressable: can a company sell something that removes the
  named cause, and is it a problem of this sector. Specific: is the statement one
  difficulty that one offer could work on, and not a list of difficulties or a broad
  theme. A cluster with a "no" gets no pass 2 and fails the gate `not_addressable` or
  `not_specific`. `summary.md` lists the first 20 of each kind with the reason. A
  cluster without a label can still be selected. `fit_candidates: 0` turns the labels
  off.
- Why the second label: D61. The funnel check behind it is in docs/RUN_LOG.md.
- Card grouping (D60): one Sonnet call groups the candidates that passed the gates and
  describe the same problem. The best-ranked one becomes the card, and the others get
  the gate `duplicate`. `group_duplicate_cards: false` turns it off.
- The label and its reason are stored on the candidate, not on the card.

## 4. Environment and budget

### 4.1 Development environment

- Windows laptop: Intel i7-10750H, 16 GB RAM, NVIDIA GTX 1650 with 4 GB.
- WSL2 with Ubuntu 24.04. The repo is in ~/projects/opportunity-engine.
- Python 3.12 managed by uv. git and the GitHub CLI (account giladf424).
- Claude Code CLI inside VS Code (Remote-WSL), on a Claude Pro subscription.
- GPU passthrough works in WSL (driver 591.44, CUDA 13.1). No CUDA toolkit is installed in
  WSL; PyTorch wheels bring their own CUDA runtime.

### 4.2 Local models

- GTX 1650 (4 GB): local embedding models (also fine on CPU), and LLMs up to about 4B
  parameters, quantized. Good for testing the no-API path, not for quality synthesis.
- Jetson Orin Nano Super (8 GB): optional local model server for about 7B quantized models
  through Ollama, which exposes an OpenAI-compatible endpoint over the LAN. Optional, not
  part of phase 1.

### 4.3 Budget

- Total API budget for development: about $100, as a soft cap. Up to about $130 is
  acceptable if needed. $40 is loaded in the Claude Console so far.
- Since 2026-11-26 the Max plan adds $100 of API credits per month, which expire each
  month. So cost no longer limits the development runs; time does.
- The Claude Code subscription is separate from this budget.
- Prices checked on 2026-11-14, except where a row says otherwise:

| Service | Price |
| --- | --- |
| Claude Haiku 5.5 | $0.10 input / $0.50 output per 1M tokens (prompts up to 100K tokens), $0.50 / $2.50 above that |
| Claude Sonnet 5.5 | $2 input / $10 output per 1M tokens |
| Claude Opus 5.5 | $4 input / $20 output per 1M tokens |
| Claude Batch API | 50% off input and output |
| Claude web search tool | $10 per 1,000 searches, plus tokens (October 2026, not re-checked) |
| Exa search with contents | $7 per 1,000 requests (10 results with text) |
| Exa lite search | $4 per 1,000 requests |
| Parallel search | $1 per 1,000 (Turbo and Fast), $5 per 1,000 (Basic and Advanced), $5 monthly credit |
| Tavily | 1,000 free credits per month, then about $0.008 per credit (basic search is 1 credit) |
| Brave search | $5 per 1,000, plus a $5 monthly credit |
| Perplexity Search API | $5 per 1,000 (a $1 fast tier is reported by one source) |
| Jev (TypeSafe AI) | $0.042 per 1M input tokens, output free (third-party figure, no pricing page, waitlist) |

- Measured on `dev-stage15-d-r2` (final config, fresh LLM calls, pass 1 from the search
  cache): $7.69 and 1,210 s, the sum of the stage times in `usage.json`. The cost per
  LLM stage is in 3.15, and the pass-2 search was $0.68. Pass 1 is 80 queries at
  $0.007, so $0.56, and a fully fresh run is about $8.25. The first full run, with 25
  checked clusters and Sonnet for the check, cost $3.13.

## 5. Open decisions for the design phase

### 5.1 Search provider(s)

Decided, see 3.14.

### 5.2 Model per stage

Decided, see 3.15.

### 5.3 Pipeline or agents

Decided, see 3.13.

### 5.4 Jev by TypeSafe AI (phase 2 option)

Decided for phase 1: not used, and there is no separate relevance filter (see 3.15). It
stays an option for phase 2, as a new stage before extraction. The notes below are kept
for that.

What it is: a hosted "decision model" launched on 2026-09-15. It does not generate text.
I send it a state (text or JSON) and typed questions, and it returns probabilities:
yes/no, one choice out of up to 255 options, or a score on a scale of 2 to 10 levels.
It is API-only, has a Python SDK (`typesafe-sdk`), costs $0.042 per 1M input tokens
(output is free), answers in about 100 ms, and has a default context of about 64K tokens.

Possible uses in my pipeline:
- Relevance filter: "Does this page describe an industrial pain point in polymers?"
  (yes/no), before the expensive extraction step.
- Classification: value-chain stage of a pain point, or source type.
- Routing between stages or agents.
- Phase 2: "How relevant is this need to sector X?" (score) for the cross-sector check.

Concerns:
- Cost is not a reason at my scale. Filtering 200 pages of about 4K tokens is about
  $0.03 with Jev and about $0.08 with Haiku 5.5. The gain would be speed, not money.
- Reported sensitivity to steering text inside the input. My input is arbitrary web
  pages, including marketing pages written to persuade.
- Reported bias toward the first option in a Choice question.
- It returns no explanation, while my cards must be explainable. So it fits only
  filtering and routing, never card writing.
- Accuracy claims come mostly from the vendor. One third-party review reported 72.5% on a
  200-item benchmark, against 84.0% for Claude Fable 5.1.
- Access: on 2026-11-14 it was still behind a waitlist, with keys issued in batches and no
  pricing page. Check typesafe.ai before planning around it.

Possible role in phase 2: one implementation of a `Classifier` interface for a relevance
filter, compared against Haiku on my own labeled sample.

### 5.5 Opportunity Card and JSON schemas

Decided, see 3.12.

### 5.6 Source strategy

Decided, see 3.14.

### 5.7 Deduplication and clustering

Decided, see 3.16.

### 5.8 Evaluation

Decided, see 3.17.

### 5.9 Storage

Decided, see 3.18.

### 5.10 Report outline

Decided, see 3.18.

## 6. Pipeline and architecture

The approved pipeline stages, modules, interfaces and run folder layout are in
docs/ARCHITECTURE.md.

## 7. Build plan and status

Update the status column at the end of every build stage.

| # | Stage | Hours | Status |
| --- | --- | --- | --- |
| 1 | Scaffold and tooling | 1.5 | done |
| 2 | Models and config | 2 | done |
| 3 | Cache, run store, costs | 2 | done |
| 4 | Providers (Anthropic, Exa, replay, fastembed) | 3 | done |
| 5 | Exa smoke test (5 queries, about $0.04, needs approval) | 0.5 | done |
| 6 | Queries and search stage | 1.5 | done |
| 7 | Extraction and quote check | 3 | done |
| 8 | Clustering | 4.5 | done |
| 9 | Pass 2 and solutions check | 3 | done |
| 10 | Cards, gates, near-duplicate grouping | 2.5 | done |
| 11 | Ranking and summary renderer | 2 | done |
| 12 | Pipeline, CLI, progress | 1 | done |
| 13 | Sector config and ground-truth content | 2 | done |
| 14 | Evaluation code | 3 | done |
| 15 | Prompt tuning on real data | 4 | done |
| 16 | Notebook | 2 | done |
| 17 | README and ARCHITECTURE.md update | 2 | done |
| 18 | Report | 5 | done |

- Each stage follows the workflow in the CLAUDE.md files: plan, approval, code with tests,
  checks, memory review, commit draft.
- The LLM judge (stretch goal of 3.17) is cut. The notebook and the report are ordered
  by metric, so a judge section can be added without a rewrite.
- The sample dataset (3.18) was copied in stage 16, because the notebook reads it.
- Build stage 16: `notebooks/demo.ipynb` reruns the pipeline from the cache and then
  reads `data/sample_runs/`. Its section 4 follows the hand labels of the funnel
  check (`eval/funnel_labels.json` of the final run) through the final run: of the
  414 specific clusters, 365 got no label and 8 are cards.
- Run folders made before 2026-11-27 (`dev-stage15` and older) cannot be read by
  `evaluate`, because their config snapshot and candidates lack newer fields. Their
  match labels still carry over with `--labels-from`.
- Card review, for the final run: Claude suggests the answers in chat, with the note, 2
  links to open and a prompt for Claude in Chrome per card, and I decide. Evidence
  pages are read from the search cache. New searches may use Exa, up to 40 queries
  (about $0.28).
- Final run: `dev-stage15-d`, with the repeat runs `-r2` and `-r3` for the consistency.
  All three are in `data/sample_runs/`. All labels were confirmed by the author.
  - Funnel: 503 pages, 1,982 statements, 1,472 clusters, 300 labels (195 not
    addressable, 172 not specific), 35 checks, 30 candidates passed, 15 cards. Of the
    20 checked clusters with one site, 17 reached 2 counted sources.
  - Ground truth: 10 of 11 items in the clusters, 10 of 11 blind, 3 of 11 in the
    cards (gt01, gt02, gt09). gt07 and gt10 passed the gates below rank 15. gt05 has
    no statement.
  - Review of the top 10: 5 pass the four questions (real 10, granularity 6,
    evidence 10, not solved 9), and 4 are worth an interview. On 6 of the 10 cards
    the cost figure is not a cost of the card's problem.
  - Consistency: average top-10 overlap of 23% (4, 2 and 1 shared cards). Fresh
    extraction changes the clusters, 237 clusters tie at a preliminary score of 0.38
    and 62 at 0.31, and most cards tie on the final score.
  - Quote check: 267 of 267. Without the solutions check, 9 of the top 10 stay.
  - Main findings for the limitations: the score does not separate the candidates (13
    of 15 cards tie at 0.85, so the order is the source count, and broad clusters have
    more sources), 12 specific candidates passed the gates below rank 15, and the list
    changes between runs.
- The history of the dev runs, the funnel check and the result of every open item of
  build stage 15 (W1 to W6, untuned values, demotions, seed spread) are in
  docs/RUN_LOG.md. The notebook holds more numbers of the final run (sections 2.1, 3.5,
  3.8 and 4).
- Cut for the deadline: the LLM judge, and on 2026-11-28 the OpenAI-compatible
  provider. CI, the notebook and the Opus comparison (D62) are done.

## Appendix A: Project brief (full text)

Flex Partners AI x Afeka

### Objective

Produce practical AI-based outputs for Flex Partners AI. The student will build a small AI
pipeline that discovers, structures, scouts or scores industrial opportunities in one of
three sectors: Construction, Polymers/Plastics and Energy.

### Core Design Principle: Parallel Work, Shared Method

All teams receive the following materials: sector brief, 10-15 initial sources, a common
Opportunity Card template, example input/output JSON, mock data, scoring criteria and a
short explanation of Flex Partners AI.

### Recommended Structure: 3 Sectors x 3 AI Tasks + 1 Cross-Sector Team

| Sector | AI Task | Expected Output |
| --- | --- | --- |
| Construction / Energy / Polymers | AI Market Need Discovery | Extract and cluster 10-15 construction pain points into structured Problem / Opportunity Cards. |
| | AI Technology Scouting | Build a semantic search/RAG prototype matching construction needs to relevant technologies. |
| | AI Opportunity Scoring | Rank opportunities and recommend Project / Venture / Monitor with explainable criteria. |

### Directions

- AI pipeline: Each team must implement a working pipeline, not only write a market report.
- Methods: Acceptable methods include LLM extraction, RAG, embeddings, semantic search,
  clustering, classification, ranking, explainable scoring or agent/tool orchestration.
- Structured output: All teams produce machine-readable Opportunity, Technology or Scoring
  Cards using the same template.
- Evaluation: Each team evaluates usefulness, accuracy, consistency and limitations,
  ideally with a small human review set.

### Common Deliverables

1. Short research report.
2. Working prototype or notebook.
3. Sector corpus and sample dataset.
4. Structured cards in the shared template.
5. Input/output JSON.
6. Evaluation results.
7. Limitations and integration recommendations for Flex Partners AI.
