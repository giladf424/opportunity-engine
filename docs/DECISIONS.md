# Decision log

Each entry records one important choice and its trade-off, in a form that is quick to
recall when presenting the project. CONTEXT.md (in the repo root), section 3, holds what
was decided in full detail. This file holds only why, and what it cost.

Entry format:

- Chose: I chose X over Y because of constraint Z.
- Downside: what the choice costs.
- Accepted because: why the downside is acceptable.
- If the project grew: what I would change.

New entries go at the end. When a decision changes, the old entry is marked
"Superseded by Dnn" and stays in the file.

## D01. One sector and one task for phase 1

Date: 2026-11-12. Details: CONTEXT.md 1.3, 3.1.

- Chose: I chose polymers and Market Need Discovery only, over building all three tasks
  or a cross-sector engine, because this is a solo project with a deadline.
- Downside: the engine is tested on one sector, and it does not scout technologies or
  recommend Project / Venture / Monitor.
- Accepted because: Flex said the focus is Market Need Discovery, and one task that works
  end to end is worth more than three partial ones.
- If the project grew: I would add sectors as config files, and the other two tasks on
  the same data models and providers.

## D02. A win is evidence-backed cards, not proven opportunities

Date: 2026-11-12. Details: CONTEXT.md 3.3.

- Chose: I chose "a reviewer finds some of the top 5 cards worth an industry interview"
  as the goal, over "the pipeline finds real opportunities", because no pipeline can
  prove a need without talking to the industry.
- Downside: the success measure is a human judgment, and in phase 1 the reviewer is me,
  not a Flex partner.
- Accepted because: it matches how Flex works (they validate candidates with the
  industry), and a Flex review was not available before submission.
- If the project grew: I would collect the outcome of the Flex interviews per card, and
  use it as labeled data.

## D03. The existing-solutions check is part of the core

Date: 2026-11-12. Details: CONTEXT.md 3.6.

- Chose: I chose to check every candidate for existing solutions before it becomes a
  card, over leaving this to the human reviewer, because a pain point that ten startups
  already solve is not an opportunity.
- Downside: it needs a second search pass and the most expensive LLM stage, more than
  half of the run cost ($4.30 of $7.69 on the final config).
- Accepted because: without it the top of the list fills with known, solved problems, and
  the reviewer loses trust in the output.
- If the project grew: I would add startup and patent databases as sources for this
  check, not only web search.

## D04. Structured problem statement

Date: 2026-11-14. Details: CONTEXT.md 3.4, 3.12.

- Chose: I chose three required fields (actor, process, cost) plus one sentence, over a
  free-text problem description, because the granularity test must be checkable by code.
- Downside: some real pain points do not fit the three fields well, and the LLM may fill
  a field with a weak value to pass the check.
- Accepted because: a card with an empty field is rejected mechanically, which removes
  broad topics such as "plastic waste" without an LLM opinion.
- If the project grew: I would add a quality check on each field, not only on its
  presence.

## D05. Verbatim quotes, checked by code

Date: 2026-11-14. Details: CONTEXT.md 3.12.

- Chose: I chose to require a verbatim quote for every evidence item and to check it
  against the page text, over trusting the LLM summary, because LLMs can invent evidence.
- Downside: correct evidence is dropped when the model changes a few words of the quote.
- Accepted because: losing some true evidence is cheaper than showing a reviewer a quote
  that does not exist.
- If the project grew: I would use fuzzy matching, to keep quotes with small differences.

## D06. Independent sources counted by domain and near-duplicate text

Date: 2026-11-15. Details: CONTEXT.md 3.12.

- Chose: I chose to group evidence by domain and by near-duplicate page text, over
  counting URLs or asking an LLM, because the count feeds the score and must be cheap,
  deterministic and explainable.
- Downside: articles that rewrite the same press release in their own words still count
  as separate sources.
- Accepted because: text overlap catches the common case (one release republished on many
  sites) at no cost.
- If the project grew: I would add an LLM check for "same origin" on the top cards only.

## D07. No confidence field

Date: 2026-11-14. Details: CONTEXT.md 3.12.

- Chose: I chose to leave out an LLM confidence value, over including one, because
  self-reported confidence is poorly calibrated.
- Downside: the card has no single "how sure are we" number from the model.
- Accepted because: the score breakdown already shows how well the card is backed, and it
  comes from countable facts.
- If the project grew: I would calibrate a confidence value against review outcomes.

## D08. Ranking by a transparent formula

Date: 2026-11-14. Details: CONTEXT.md 3.11, 3.12.

- Chose: I chose a weighted formula over three card fields (sources, cost signal,
  solution gap), over an LLM judgment of attractiveness, because the order must be
  explainable and reproducible.
- Downside: the rank measures evidence strength only. It ignores market size, feasibility
  and ROI, and the weights are set by hand.
- Accepted because: those factors belong to Opportunity Scoring (phase 2), and with only
  11 ground-truth items, tuning weights would be overfitting.
- If the project grew: I would replace the ranker with the phase 2 scorer behind the same
  interface, and fit the weights on review data.

## D09. The number of cards is a parameter, and the pipeline never pads

Date: 2026-11-14. Details: CONTEXT.md 3.10.

- Chose: I chose a `max_cards` parameter with no padding, over always returning 10-15
  cards, because I read "10-15 pain points" in the brief as the deliverable, not as a
  rule for every run.
- Downside: a run can return fewer cards than the brief mentions. The reading of the
  brief was not confirmed by Flex.
- Accepted because: a weak card added only to reach a number lowers the trust in all the
  cards.
- If the project grew: I would confirm the expected output size with Flex.

## D10. Fixed pipeline with two search passes

Date: 2026-11-14. Details: CONTEXT.md 3.13.

- Chose: I chose a fixed pipeline with a second, targeted search pass per cluster, over
  an agent loop or an agent framework, because I need predictable cost, a consistency
  evaluation, and a build that fits one week.
- Downside: the follow-up queries are a fixed number per cluster, so the pipeline cannot
  dig deeper into a promising lead the way an agent could.
- Accepted because: the second pass gives the main benefit of an agent (follow-up queries
  for cost and solutions) with the same steps on every run.
- If the project grew: I would add a bounded agent as another query planner inside the
  search stage.

## D11. Search and synthesis are separate, and providers sit behind interfaces

Date: 2026-11-12. Details: CONTEXT.md 3.7.

- Chose: I chose separate retrieval and reasoning stages with a provider interface for
  each, over one LLM with a built-in web search tool, because Flex asked for it and
  because they want to choose between paid APIs and local models.
- Downside: more code than a single call to a model with web search.
- Accepted because: each stage can use the best or cheapest tool, and the raw search
  results are saved, so synthesis can be rerun without paying for search again.
- If the project grew: I would add more providers, not change the pipeline.

## D12. Exa as the only search provider

Date: 2026-11-15. Details: CONTEXT.md 3.14.

- Chose: I chose Exa, over Tavily, Parallel, Brave, Perplexity and the Claude web search
  tool, because it returns the full page text in the search call and has domain and date
  filters.
- Downside: it is not the cheapest ($7 per 1,000 against $1 to $5), and the pipeline
  depends on one vendor's index and text extraction.
- Accepted because: it removes the fetch-and-clean stage (about half a day of work), and
  search is about $1.24 per run.
- If the project grew: I would add a second provider and compare recall on the ground
  truth, and add my own fetcher for sources that Exa covers badly.

## D13. Evidence sources and lead-only sources

Date: 2026-11-15. Details: CONTEXT.md 3.14.

- Chose: I chose two source classes (evidence, and lead-only for forums and vendor
  marketing), over a trust weight per source type, because vendor pages are written to
  persuade and I had no data to set weights.
- Downside: a true pain point that appears only in forums or vendor pages gets no
  evidence and ranks low. Patents are not searched at all.
- Accepted because: the rule is simple to explain, and it keeps marketing text out of the
  evidence count.
- If the project grew: I would learn trust weights from review outcomes, and add patents
  with Technology Scouting.

## D14. A cheap model for extraction and a stronger model for reasoning

The check and the card writing moved to Claude Opus in D62.

Date: 2026-11-15. Details: CONTEXT.md 3.15.

- Chose: I chose Haiku 5.5 for extraction and Sonnet 5.5 for the solutions check and the
  card writing, over one strong model for everything, because extraction is high volume
  (about 400 pages) and simple, and the other stages are low volume and need judgment.
- Downside: Haiku may miss pain points that are only implied in the text. Opus 5.5 is not
  the default for the final run.
- Accepted because: a run costs about $3 to $3.5, and Opus is used only if a comparison
  on 5 cards shows better cards.
- If the project grew: I would measure extraction recall per model on a labeled sample,
  and use the Batch API for scheduled runs.

## D15. No relevance filter and no Jev in phase 1

Date: 2026-11-15. Details: CONTEXT.md 3.15, 5.4.

- Chose: I chose to run extraction on every page, over a separate relevance filter (with
  Jev or Haiku), because extraction on 400 pages costs under $0.50, so a filter would
  save cents.
- Downside: every page goes through the extraction model, which is slower than a
  100 ms classifier, and I lose an interesting model comparison for the report.
- Accepted because: one stage less to build and evaluate, and Jev is still behind a
  waitlist with accuracy figures mostly from the vendor.
- If the project grew: at thousands of pages per run, I would add a filter stage before
  extraction and compare Jev against Haiku on a labeled sample.

## D16. Local embeddings on CPU through fastembed

Date: 2026-11-15. Details: CONTEXT.md 3.15.

- Chose: I chose a small local embedding model on CPU through `fastembed`, over PyTorch
  on the GPU or an embedding API, because the workload is a few hundred short sentences,
  which takes seconds on CPU.
- Downside: `fastembed` supports a limited list of models, and it cannot fine-tune.
- Accepted because: it avoids a PyTorch and CUDA install of several GB, it is free, and
  it works on any machine without a GPU.
- If the project grew: I would move to a larger model on a GPU or an API, behind the same
  `EmbeddingProvider` interface.

## D17. The local LLM provider is a stretch goal

Not built for the submission: the provider was cut on 2026-11-28 for the deadline.

Date: 2026-11-15. Details: CONTEXT.md 3.1, 3.15.

- Chose: I chose to build the Anthropic provider first and to leave the provider for
  local and open-weight models as a stretch goal, over building both for the submission,
  because of the deadline.
- Downside: the "paid API or local model" choice that Flex asked for may exist only as an
  interface at submission.
- Accepted because: a 4B model on my GPU gives poor cards, so this path would not appear
  in the results anyway. It is required in phase 2.
- If the project grew: one provider for any OpenAI-compatible endpoint would cover
  Ollama, the Jetson and hosted open-weight models.

## D18. A library with a thin CLI and a notebook

Date: 2026-11-12. Details: CONTEXT.md 3.8.

- Chose: I chose a Python library with one entry function, a thin CLI and a demo
  notebook, over a notebook-only prototype or a web app, because phase 2 must be an
  extension and not a rewrite.
- Downside: more structure than a course prototype needs, and no user interface.
- Accepted because: a later web UI can call the same function, and progress callbacks and
  run folders are already there for it.
- If the project grew: I would add a FastAPI service with background tasks on top of the
  same function.

## D19. Sector content in config files, and data as Pydantic models

Date: 2026-11-12. Details: CONTEXT.md 3.8.

- Chose: I chose to keep queries, seed sources and the taxonomy in a sector config file,
  and to pass Pydantic models between stages, over hard-coding polymers and passing
  dicts, because Flex wants an abstract engine that moves to other sectors.
- Downside: the abstraction is designed from one sector, so a second sector may show
  that some polymer assumptions leaked into the code.
- Accepted because: it costs little now, and typed models make the JSON output and the
  schemas a by-product.
- If the project grew: I would add a second sector early, to test the abstraction.

## D20. Reproducibility through an on-disk cache

Date: 2026-11-15. Details: CONTEXT.md 3.15.

- Chose: I chose to cache every search result and every LLM response on disk, over
  relying on temperature 0, because the current Claude models do not accept a
  temperature setting.
- Downside: a fresh run without the cache can give different cards, so the pipeline is
  repeatable but not deterministic.
- Accepted because: the cache also saves money on reruns, and the consistency metric
  reports how much fresh runs differ.
- If the project grew: I would report consistency over more runs, and pin model versions.

## D21. The committed corpus holds no full page text

Date: 2026-11-14. Details: CONTEXT.md 3.2.

- Chose: I chose to commit URLs, metadata and short quotes, over committing the full
  fetched pages, because the repo may be public and the pages are copyrighted.
- Downside: someone who clones the repo cannot rerun the pipeline from the cache without
  paying for search again.
- Accepted because: short quotes with a link are enough to check every card.
- If the project grew: I would store the full corpus in private storage.

## D22. Embedding clusters, then one LLM statement per cluster

Superseded by D38.

Date: 2026-11-15. Details: CONTEXT.md 3.16.

- Chose: I chose embeddings with agglomerative clustering, followed by one LLM call that
  writes the statement of each cluster, over letting an LLM merge all the statements,
  because the grouping must be repeatable and cheap to debug.
- Downside: one distance threshold decides everything. Too low splits one pain point into
  several clusters, too high merges different ones, and the LLM does not fix either.
- Accepted because: the threshold is set on hand-labeled pairs, and a wrong cluster is
  easy to see in the run folder.
- If the project grew: I would let an LLM review the borderline clusters and split or
  merge them.

## D23. Evaluation by ground truth, my own review, and repeated runs

The consistency part is superseded by D55.

Date: 2026-11-15. Details: CONTEXT.md 3.17.

- Chose: I chose recall on 11 known pain points, precision from my own review of
  the top 10 cards, and consistency over 3 runs on the same cached search results, over a
  large labeled benchmark or an LLM judge alone, because no benchmark exists for this
  task and I am the only reviewer.
- Downside: the ground truth is small, one reviewer is
  subjective, and consistency does not include search variance.
- Accepted because: each metric answers one clear question (does it find known problems,
  are the top cards usable, is it stable), and the whole evaluation costs about $10 to
  $15.
- If the project grew: I would add a second reviewer from Flex, measure agreement between
  reviewers, and repeat the search too.

## D24. Files per run, no database

Date: 2026-11-15. Details: CONTEXT.md 3.18.

- Chose: I chose a run folder with one JSONL file per stage, over SQLite or another
  database, because every stage output must be easy to open, diff and commit as the
  sample dataset.
- Downside: there are no queries across runs, for example "how did this cluster change
  over ten runs".
- Accepted because: phase 1 compares a handful of runs, which a notebook can load from
  the files.
- If the project grew: I would add a database for cross-run queries and for the web UI.

## D25. The second LLM provider targets any OpenAI-compatible endpoint

Date: 2026-11-15. Details: CONTEXT.md 3.15.

- Chose: I chose one provider for any OpenAI-compatible endpoint (base URL, model and key
  in config), over an Ollama-specific client, because the same class then covers the
  laptop, the Jetson and hosted open-weight models of 70B class.
- Downside: structured output support differs between servers and models, so the provider
  needs JSON validation and a retry.
- Accepted because: a 4B local model alone gives poor cards, and a hosted open model is
  the fastest way to better quality without a paid closed model.
- If the project grew: I would test each endpoint on a labeled sample before offering it
  as an option.

## D26. Hard gates before a cluster becomes a card

Three more gates were added in D56, D60 and D61.

Date: 2026-11-15. Details: CONTEXT.md 3.19.

- Chose: I chose four hard gates (at least 2 independent sources, a cost signal, all
  granularity fields, and an open or partial solution gap), over ranking every cluster
  and letting the score sort out the weak ones, because every card a reviewer reads must
  already meet the definition of a win.
- Downside: a new pain point with one source and no stated cost is dropped, and those can
  be the earliest signals.
- Accepted because: the dropped clusters stay in the run folder, so they are not lost,
  and the thresholds are in config.
- If the project grew: I would add a second output list of "weak signals" for monitoring.

## D27. Ground truth of 11 items, balanced by hand

Date: 2026-11-15. Details: CONTEXT.md 3.17.

- Chose: I chose 11 known pain points that I verified by web search, over a larger set or
  one taken from a single report, because Flex did not send known pain points and each
  item needs a reference I checked myself. I dropped battery fires as a waste-sector
  problem and added two processing items, because the first list leaned toward recycling.
- Downside: I selected the items, so the set reflects what I already knew, and 11 items
  give a coarse recall number (one item is about 9%).
- Accepted because: the set was fixed before any pipeline output existed, and its job is
  to show that the pipeline is not broken, not to rank pipelines.
- If the project grew: I would ask Flex and industry contacts for their own list.

## D28. No license file for now

Date: 2026-11-15. Details: CONTEXT.md 3.9.

- Chose: I chose to publish the repo with no license file, over an open license such as
  MIT, because the project may later be sold to Flex Partners or another company.
- Downside: without a license nobody may legally reuse the code, which is unusual for a
  public portfolio repo and blocks outside contributions.
- Accepted because: an open license cannot be taken back for code already published, and
  adding one later is easy.
- If the project grew: I would choose a license together with the buyer, or MIT if the
  project stays a portfolio piece.

## D29. A strict card model and a separate candidate model

Date: 2026-11-16. Details: CONTEXT.md 3.12.

- Chose: I chose a strict `OpportunityCard` (actor, process, cost and score are required)
  plus a separate `Candidate` model with optional fields, over one loose card model that
  also represents rejected candidates, because the JSON schema of the deliverable is
  exported from the card model and must not say that these fields can be empty.
- Downside: one more model, and the ranker now builds the cards from the passed
  candidates, so its interface takes candidates and returns cards.
- Accepted because: a card that reaches Flex is valid by construction, and a rejected
  candidate can still be stored with the gate that rejected it.
- If the project grew: I would version the card schema and publish it as a contract for
  the systems that read the cards.

## D30. An absolute start date for discovery

Date: 2026-11-16. Details: CONTEXT.md 3.14.

- Chose: I chose an absolute start date in the config for the discovery search, over a
  rolling "last 3 years" window computed on the run day, because the start date is part
  of the search cache key, and a date that moves every day would make every rerun pay
  for search again.
- Downside: the window does not move by itself. Someone has to update the date in the
  config, or old results slowly leave the 3-year range.
- Accepted because: a cached rerun that makes no API call is a requirement, and the
  date is one line in the config.
- If the project grew: I would keep the rolling window for scheduled runs, and round
  the start date to the month, so the cache still works within a month.

## D31. No refusal fallback, and a failed call is a skipped item

Date: 2026-11-16. Details: CONTEXT.md 3.15.

- Chose: I chose to treat a refused or cut-off LLM call as a failed item that the stage
  skips and counts, over the server-side fallback that reruns a refused request on
  another model, because every stage must run on the model that the config names.
- Downside: a page that the model refuses is lost for that run, and nothing retries it
  on a second model.
- Accepted because: the input is trade press about plastics, so refusals should be
  rare, and a silent model switch would make the cost and the model record of a run
  wrong.
- If the project grew: I would log the refusal rate per source, and add a fallback only
  if it turns out to hide real pain points.

## D32. One seed filter per query

Superseded by D53.

Date: 2026-11-17. Details: CONTEXT.md 3.14.

- Chose: I chose to restrict each seed query to all seed domains in one filter, over one
  filter per source type (press, associations, institutions), because the engine then
  returns the most relevant trusted pages for each query text, and the number of
  queries stays at two per text.
- Downside: a few strong domains can take most of the 10 results, as in the smoke test,
  so weaker seed domains may rarely appear.
- Accepted because: I have no data yet on whether this happens across many different
  query texts, and the spread is measured on the first real run.
- If the project grew: I would split the filter by source type, or cap the results per
  domain.

## D33. The extraction model can demote a page to lead-only, never promote it

Date: 2026-11-17. Details: CONTEXT.md 3.14.

- Chose: I chose to let the extraction call classify every page and to replace the
  domain type with its answer only when the answer is vendor marketing or forum, over
  a source type taken from the domain list alone or URL path rules in the sector
  config, because trade press and association sites also publish product pages and
  case studies, and the domain list would count them as evidence. The model decides
  by who wrote the page and why, not by its topic.
- Downside: the model can wrongly demote a real article, and its answer can change
  between prompt versions. With a first, looser definition it demoted two staff
  articles about black plastic sorting, which are evidence for a ground-truth item.
- Accepted because: a demotion never adds evidence, so a mistake removes evidence
  instead of inventing it. Every demotion is recorded, and a free ablation counts the
  sources without demotions. With the definition based on authorship, the two staff
  articles were no longer demoted.
- If the project grew: I would label a sample of pages by hand and measure how often
  the model demotes a page wrongly, and per site.

## D34. Quotes are matched on normalized text, and the page's own text is stored

Date: 2026-11-17. Details: CONTEXT.md 3.12.

- Chose: I chose to compare quotes after normalizing quote marks, dashes and whitespace,
  and to store the matching span from the original page, over an exact string match or
  fuzzy matching, because 90 of 109 smoke-test pages contain curly quotes, dashes or
  non-breaking spaces that the model often writes in plain ASCII.
- Downside: a quote that differs by a word is still rejected, as in D05.
- Accepted because: the match stays exact on the words, and the stored quote is cut
  from the page, so every quote in a card can be found in its source.
- If the project grew: I would add fuzzy matching, as planned in D05.

## D35. One to three excerpts per statement, and long excerpts are cut, not dropped

Date: 2026-11-17. Details: CONTEXT.md 3.12.

- Chose: I chose 1 to 3 verbatim excerpts per statement, each checked on its own, with
  long excerpts cut to whole sentences, over one quote per statement that is dropped
  when it fails, because the model often joins sentences from different places of the
  page. With one quote, 33 of 249 statements (13%) were lost, and 23 of them contained
  no invented text (18 joined sentences, 5 just over the 500-character limit).
- Downside: a statement can carry up to 1,500 characters of quotes, and when one excerpt
  fails, the kept excerpts may no longer show the cost that the model saw.
- Accepted because: with excerpts, 3 of 257 statements (1.2%) were lost, every stored
  excerpt is still verbatim, and the solutions and cost check reads the evidence again.
- If the project grew: I would check that the cost text of a statement appears in one
  of its excerpts.

## D36. Long pages are split into parts for extraction

Date: 2026-11-17. Details: CONTEXT.md 3.14.

- Chose: I chose to send a page whole up to 40,000 characters and to split longer pages
  at blank lines, one call per part, over truncating long pages or always sending the
  whole page, because Exa returns pages with no length cap, and on the 4 longest
  smoke-test pages the split version found more pain points and found them further down
  the page.
- Downside: more calls per long page, and a pain point that spans two parts may be
  missed. The 40,000 limit rests on 4 pages.
- Accepted because: the cost difference is under a cent per run, truncation would lose
  the end of every report, and the limit is in the config.
- If the project grew: I would tune the part size on a labeled sample of long reports.

## D37. bge-base embeddings and a threshold of 0.17, set on labeled pairs

Date: 2026-11-18. Details: CONTEXT.md 3.16.

- Chose: I chose `bge-base-en-v1.5` with the statement, actor and process as the text,
  and a cosine threshold of 0.17, over `bge-small` and the placeholder of 0.35, because
  on 60 hand-labeled pairs bge-base separated same from different best (AUC 0.84,
  against 0.76 to 0.80 for bge-small, bge-large and mxbai-large), and 0.35 merged 200 of
  248 statements into one cluster. Between 0.16 and 0.17, which both get 53 of the 60
  pairs right, I took 0.17: it splits 5 same pairs and merges 2 different ones, against
  7 splits and no merge at 0.16. A split can make a cluster fail the 2-source gate with
  no trace, while a merge shows up in the `mixed` flag.
- Downside: 60 pairs with 12 same pairs is a small sample, and the threshold rests on a
  few pairs near the boundary. At 0.17, 5 of the 12 same pairs are still split, three of
  them on ground-truth items. The pairs come from one dev run with a temporary sector
  config.
- Accepted because: the choice is measured instead of guessed, the model is 0.21 GB and
  runs on CPU, and the threshold is a config value that the real run in build stage 15
  checks against recall.
- If the project grew: I would label pairs from several runs, and compare models and
  thresholds on recall of the ground truth, not only on pairs.

## D38. Embedding clusters, and an LLM statement only for clusters with several members

Date: 2026-11-18. Details: CONTEXT.md 3.16. Replaces D22.

- Chose: I chose embeddings with agglomerative clustering (average linkage), followed by
  one LLM call per cluster with two or more members, over a call for every cluster or an
  LLM that merges all statements. A one-member cluster copies its member's fields. The
  call also reports `mixed` when the members describe more than one problem.
- Downside: one threshold still decides the grouping, and the LLM does not fix a wrong
  cluster. A one-member cluster keeps the wording of the extraction call.
- Accepted because: a one-member cluster has nothing to combine, and a rewrite could
  drift from its excerpts. The `mixed` flag makes merges visible (9 of 30 on the dev
  run), and average linkage does not chain unrelated statements the way single linkage
  does.
- If the project grew: I would let an LLM split the clusters flagged `mixed`.

## D39. Cluster cost level and preliminary score from the members, by site

Date: 2026-11-18. Details: CONTEXT.md 3.16.

- Chose: I chose the strongest member cost level as the cluster cost level, and a
  preliminary score from the number of evidence sites (registrable domains, through
  `tldextract` with its bundled suffix list) and that cost level, over an LLM judgment or
  a count of member statements, because both are free, repeatable and explainable.
- Downside: one strong member lifts the whole cluster's cost level. Rewrites of one press
  release on different sites still count as separate sites until build stage 10 groups
  near-duplicates.
- Accepted because: the score only picks the clusters for search pass 2, and the
  solutions and cost check that follows looks at the evidence itself.
- If the project grew: I would weight a cost level by how many members support it.

## D40. A cheap page read, then a verdict on the notes

The verdict model is Claude Opus since D62.

Date: 2026-11-19. Details: CONTEXT.md 3.20, 3.15.

- Chose: I chose to split the solutions check into a Haiku call per page that only takes
  notes (does the page state the problem, a cost, named solutions and their limits, with
  verified excerpts) and one Sonnet call per cluster that judges the notes, over one
  Sonnet call that reads all the pages of a cluster, because 30 pages of about 7,000
  tokens cost about $0.40 per cluster on Sonnet, which is about $10 for 25 clusters.
- Downside: one more LLM stage and prompt, and the verdict sees only what the cheap
  model wrote down. If Haiku misses a solution on a page, Sonnet never sees it.
- Accepted because: the alternative was to cut pages short, which loses the end of every
  report. Measured on 5 clusters, the page reads cost $0.15 and the verdicts $0.14 to
  $0.17, and the page read reuses the excerpt check of extraction.
- If the project grew: I would measure on labeled pages how many solutions the page read
  misses, and send the pages with the most solutions to the stronger model in full.

## D41. Solutions come only from pages, and the model's own knowledge is a separate list

Date: 2026-11-19. Details: CONTEXT.md 3.20.

- Chose: I chose to accept an existing solution only when it was found on a fetched page
  with a verified excerpt, over letting the model also list solutions from its own
  knowledge, because a model can invent a company or a link, its knowledge stops at its
  training date and changes between models, and the solution gap is a gate and 30% of
  the score.
- Downside: when the two searches miss a well-known solution, the pain point comes out
  as open, although the model may know the solution.
- Accepted because: the verdict also returns the names it knows that no page showed, as
  `unverified_solutions`. They are shown to the reviewer as leads to check and do not
  change the gap or the score. On the dev run this list mixed fitting names with
  unrelated ones, which confirms that it should not feed the gap.
- If the project grew: I would run one more search for each unverified name, so that a
  real one becomes a verified solution.

## D42. A corroboration query for clusters below the source gate

Date: 2026-11-19. Details: CONTEXT.md 3.13, 3.20.

- Chose: I chose to add one corroboration query in search pass 2 for each top-K cluster
  with fewer evidence sites than the gate needs, over searching only for solutions and
  cost, or a corroboration query for every cluster, because on the dev run the specific,
  buyer-level pains were mostly one-member clusters, and each of them fails the 2-source
  gate unless pass 2 brings a second source.
- Downside: a search for the statement itself looks for agreement, so it can return
  rewrites of the same story, and the page read accepted some pages that only cover the
  wider topic. Both inflate the source count. It also adds up to 35 queries and 350 page
  reads, about $0.60 per run.
- Accepted because: on the dev run, the evidence pages for the three clusters that got
  the query all came from it and none from the solutions queries. It is a config switch,
  so the run without it is a free ablation.
- If the project grew: I would label corroborating excerpts as same problem or not, and
  require a minimum precision before they count as sources.

## D43. Sources grouped by site, papers counted per page, near-duplicates by word 5-grams

The number of papers that count is limited by D59.

Date: 2026-11-19. Details: CONTEXT.md 3.12. Refines D06.

- Chose: I chose to group evidence pages by site, to count each academic paper as its
  own source, and to merge pages when 60% of the word 5-grams of the shorter page appear
  in the other, over grouping every page by domain, because `doi.org` and publisher
  sites hold many unrelated papers. On the dev run, three different papers under
  `doi.org` counted as one source.
- Downside: a page that the model wrongly types as a paper counts on its own. The 0.6
  threshold rests on three duplicate pairs (0.71 to 0.89, against 0.44 for the closest
  other pair).
- Accepted because: the same paper under `doi.org`, the publisher and PubMed Central is
  still merged by its text, and the placeholder of 0.8 would have missed two of the
  three real duplicates. Resolving each DOI needs the network and still merges papers
  of one publisher.
- If the project grew: I would label more page pairs and tune the threshold on them.

## D44. Pages of type `other` do not count as evidence

Date: 2026-11-19. Details: CONTEXT.md 3.14.

- Chose: I chose to leave pages that fit no source type out of the evidence, over
  counting them, because the evidence types are a list of trusted kinds of publisher,
  and `other` is by definition none of them.
- Downside: a good source that the type list does not cover, for example a general
  newspaper that the model does not read as business press, adds no evidence.
- Accepted because: a wrong exclusion removes evidence instead of inventing it, as in
  D33. On the dev run no statement and no corroborating page had this type, so nothing
  changed.
- If the project grew: I would review the `other` pages of real runs and add a source
  type when one kind keeps appearing.

## D45. Gates before synthesis, and a narrow synthesis call

Date: 2026-11-19. Details: CONTEXT.md 3.12.

- Chose: I chose to apply the gates in code first and to let the LLM write only the
  title, the value-chain stage, the affected actors and "why now" of the candidates that
  passed, over a synthesis call that rewrites the whole card, because the statement and
  the cost are what the solutions check judged, and a rewrite could drift from them.
- Downside: a card keeps the wording of the cluster, which can be long. A problem that
  fits no stage of my taxonomy gets the stage `other`.
- Accepted because: rejected candidates cost nothing, every other card field comes from
  checked data, and a missing label should not remove a card with good evidence. The
  card also shows the solutions the model knows but no page confirmed, marked "to
  verify", because a false "open" gap is the main risk of D41.
- If the project grew: I would let the model propose new taxonomy stages from the cards
  marked `other`.

## D46. Ties broken by the uncapped source count, and the card id is the cluster id

Date: 2026-11-19. Details: CONTEXT.md 3.11, 3.12.

- Chose: I chose to order cards with the same score by their number of independent
  sources without the cap of 5, and then by cluster id, over leaving ties in input
  order, because three of my five dev cards had the same score and the order must be
  the same on every run. I also chose the cluster id as the card id, over an id made
  from the rank, because it links a card to the cluster, check and candidate files, and
  it does not change when I change the weights.
- Downside: the source count decides between equal scores although the cap exists to
  limit its weight. The rank is not written on the card, only its place in the file.
- Accepted because: the tie-break acts only between cards with an equal score, and a
  card copied out of the file still names its run and its cluster.
- If the project grew: I would replace the cap with a smooth curve, so that 6 and 12
  sources do not give the same score.

## D47. The budget is checked before every call

Date: 2026-11-19. Details: CONTEXT.md 3.19.

- Chose: I chose to check the estimated spend before every search and LLM call, in a
  guard around the providers, over a check between stages, because one stage can cost
  $0.80, so a run at $4.90 could end near $5.70 with a limit of $5.
- Downside: the calls that were already sent still end, so the run can pass the limit
  by a few calls. A stopped run has no cards.
- Accepted because: the overshoot is at most a few cents, the stages did not change,
  and the stopped run keeps its finished stage files and its usage file, so I can see
  where the money went.
- If the project grew: I would estimate the cost of a stage before it starts, and stop
  before a stage that cannot fit in the budget.

## D48. One diagnostics file per run

Date: 2026-11-19. Details: CONTEXT.md 3.18.

- Chose: I chose to write everything a stage skipped, dropped, cut or failed on into one
  `diagnostics.json`, over one file per list (about 15 files) or leaving these lists out
  of the run folder, because I read them together when I review a run, and the
  demotion ablation needs the demoted pages.
- Downside: the file mixes several stages, and it is written once at the end of the
  run, not stage by stage.
- Accepted because: the main output of each stage still has its own JSONL file, and
  after a stopped run the file covers the stages that finished.
- If the project grew: I would move the diagnostics to a database table with the stage
  and the kind as columns.

## D49. Discovery queries name kinds of problems, not known pain points

Date: 2026-11-20. Details: CONTEXT.md 3.14, 3.17.

- Chose: I chose 20 query texts that name a value-chain stage or a kind of problem
  (workforce, downtime, regulation, quality), over texts that name specific problems
  such as black plastic sorting, because a query that names a ground-truth item finds
  it by construction, and then recall measures my query and not the pipeline. Each
  ground-truth item lists the words that name its mechanism, and a test fails when a
  query text contains one.
- Downside: generic queries return more off-topic pages, and the word list catches only
  the wording I thought of. Three texts still share a topic with a ground-truth item
  (see D52).
- Accepted because: Flex wants an engine that finds needs nobody pointed it at, and a
  generic text moves to another sector by changing the sector name.
- If the project grew: I would let a second person write the ground truth, so that the
  queries and the known items come from different heads.

## D50. plasticsnews.com is not a seed domain

Date: 2026-11-20. Details: CONTEXT.md 3.14.

- Chose: I chose to remove plasticsnews.com from the seed domains and to keep its
  source type, over keeping all 14 seeds, because the site is paywalled: its pages come
  back with 250 to 640 characters and no article body, so each one is dropped and still
  takes one of the 10 result places of a seed query.
- Downside: the largest trade paper of the sector is missing from the trusted search.
  Its stories reach the run only when another site reports them.
- Accepted because: a page without a body cannot give a verbatim quote, and a page from
  this site found on the open web with full text is still typed as industry press.
- If the project grew: I would add a paid subscription or a licensed feed as another
  search provider.

## D51. The taxonomy stays a value chain, with no workforce stage

Date: 2026-11-20. Details: CONTEXT.md 3.14.

- Chose: I chose to keep the six value-chain stages, over adding a stage for workforce
  problems, because a stage says where in the chain a problem sits and workforce says
  what kind of problem it is. A technician shortage at a molder belongs to conversion.
- Downside: the synthesis prompt still gave the workforce cluster the stage `other` on
  the dev run, so the fix moves to the prompt (build stage 15).
- Accepted because: a mixed list would give one problem two fitting labels, and the
  stage also fills the `{stage}` query templates, where "workforce" is not a place.
- If the project grew: I would add a second card field for the kind of problem.

## D52. A blind recall next to the full recall

Date: 2026-11-20. Details: CONTEXT.md 3.17.

- Chose: I chose to keep the query texts that share a topic with a ground-truth item
  (workforce, downtime and scrap, traceability) and to report a second, blind recall
  that counts only statements from pages returned by the 12 `{stage}` texts, over
  removing these texts, because labor, downtime and traceability are problem kinds any
  analyst would search, and removing them would harm discovery to protect a metric.
- Downside: two recall numbers to explain, and the blind one rests on 48 of the 80
  queries, so it is lower for reasons other than the leak too.
- Accepted because: the gap between the two numbers shows how much the topic queries
  help, instead of hiding it, and it is free: each page record lists the query texts
  that returned it.
- If the project grew: I would measure recall on a sector where someone else wrote the
  known pain points after the queries were fixed.

## D53. One seed filter per source group

Date: 2026-11-20. Details: CONTEXT.md 3.14. Replaces D32.

- Chose: I chose to search each query text once per seed group (press, associations,
  institutions), over one filter with all seed domains, because on the first run with
  the polymers config three press sites took 137 of the 162 seed pages, and epa.gov and
  sustainableplastics.com gave none. The institutions publish the reports with
  measured costs, and independent sources are counted by site.
- Downside: 80 discovery queries instead of 40, about $0.65 more per run (about $4.0,
  above my $3.5 target), and a longer extraction. Institution pages may be off-topic
  for texts about plant operations.
- Accepted because: the run stays under the $5 limit, and the groups are named lists in
  the sector config, so regrouping needs no code change. I grouped by hand instead of
  by source type, because the one NGO seed would get a filter of its own.
- If the project grew: I would cap the results per domain instead of grouping, if the
  search provider offered it.

## D54. Ground-truth matches are proposed per statement and confirmed by hand

Date: 2026-11-24. Details: CONTEXT.md 3.17.

- Chose: I chose to propose matches between a ground-truth item and single statements
  (nearest by embedding, plus statements that contain a leak term of the item), and to
  confirm each one by hand in a file inside the run folder, over an automatic match by
  a distance threshold or a match against cluster statements, because the threshold of
  0.17 already splits 5 of my 12 labeled same pairs, and a mixed cluster can hold the
  item without being about it.
- Downside: about 160 yes/no labels per run, and the recall depends on my judgment. A
  statement that is neither near the item nor contains a leak term is never proposed.
- Accepted because: on the build stage 13 run the 10 nearest statements missed every
  statement about odor, and the leak terms brought them in. Labels are keyed by page
  and text, so they carry over to a rerun, and the statement level gives the blind
  recall and shows in how many clusters an item is spread.
- If the project grew: I would let a second reviewer label the same proposals and
  measure the agreement.

## D55. Consistency runs repeat every LLM stage, with pass 2 searched live

Date: 2026-11-24. Details: CONTEXT.md 3.17. Replaces the consistency part of D23.

- Chose: I chose 3 runs with fresh LLM calls in every stage, where pass 1 comes from the
  search cache and pass 2 is searched again, over runs that keep the cached extraction,
  clusters and queries and repeat only the page read, the verdict and the synthesis,
  because the differences between runs start in extraction and clustering. Frozen
  clusters give the same 25 checked clusters in every run, so the top 10 would overlap
  almost by construction.
- Downside: about $3.5 per run instead of about $1.85 when I decided (a run of the
  final config costs about $7.7), the runs need the API and cannot
  use replay, and the overlap includes pass-2 search differences, so it is not pure
  LLM variance. The plan of D23, the same cached search results for all runs, was not
  possible: new statements give new clusters and new pass-2 queries, which are not in
  the cache.
- Accepted because: the number answers the question a user has, whether a rerun gives
  the same cards. The final run counts as run 1, so only 2 more runs are paid, about $7
  when I decided and about $15 with the final config.
- If the project grew: I would also report the overlap with frozen clusters, to show
  how much of the difference comes from the late stages.

## D56. A venture-fit label before search pass 2, used as a gate

The pool of 70 labeled clusters became 300 in D61.

Date: 2026-11-26. Details: CONTEXT.md 3.21, 3.13, 3.19.

- Chose: I chose one cheap LLM label per cluster before the clusters of pass 2 are
  selected (can a company sell something that removes the cause, and is it a problem of
  this sector), over the same question at the solutions check, a lower score for a card
  with no solution found, or no filter at all, because 6 of the top 25 clusters of a
  dev run were sector economics or policy, and one of them reached the maximum score.
  A venture cannot solve cheap imports or a missing regulation.
- Downside: an LLM judgment now decides which clusters get the expensive check, from
  the statement alone. A wrong "no" removes a cluster before any evidence is collected.
- Accepted because: a label at the check would still spend a quarter of the checks on
  rejected cards, and a lower score for "no solution found" would also punish the truly
  unsolved problems. The rejected clusters are listed with their reason in the summary,
  and `fit_candidates: 0` turns the gate off. I check 35 clusters and label 70, because
  half of the labeled clusters come out as not addressable.
- If the project grew: I would let a Flex partner label a sample, and measure how often
  the model rejects a problem that a partner would keep.

## D57. One problem with one cause per extracted statement

Date: 2026-11-26. Details: CONTEXT.md 3.21.

- Chose: I chose to tell the extraction model to return one entry per cause, and to
  start the statement with the actor, over keeping statements that list several causes,
  because a statement with three causes clusters with other broad statements and ends
  as a card that no single venture can address.
- Downside: 15% more statements and clusters, the split is only partial, and all
  earlier statement labels and the labeled pairs behind the cluster threshold come from
  the older wording.
- Accepted because: on the same 324 pages the clusters with two or more evidence sites
  went from 75 to 101, and the largest economics cluster lost more than half of its
  members. I made the change before the first full run, so no confirmed label of a full
  run was lost.
- If the project grew: I would label statement pairs again on the new wording and set
  the cluster threshold again.

## D58. The cost limit of a run is $7

Date: 2026-11-26. Details: CONTEXT.md 3.19. Superseded by D63.

- Chose: I chose to raise the limit of a fresh run from $5 to $7, over keeping $5,
  because the seed groups doubled the discovery queries and I wanted the first full run
  to finish and be measured instead of stopping at the limit.
- Downside: the stop protects less. A run that goes wrong can spend $2 more.
- Accepted because: the first full run cost $3.13, the target stays $3.5, and the
  development budget grew to $100 a month.
- If the project grew: I would set the limit per stage, from the measured cost of each
  stage.

## D59. At most two academic papers count as sources

Date: 2026-11-27. Details: CONTEXT.md 3.12. Refines D43.

- Chose: I chose to count at most two academic papers toward the source gate and the
  score of a card, over counting every paper as its own source, because on the first
  full run three of the top four cards had 11 to 14 papers among their sources, and the
  number of papers decided the order of the list.
- Downside: a problem that is documented mainly in research ranks lower, and the limit
  of two is not tuned on data.
- Accepted because: many papers show that a technical problem is studied, not that an
  industry pays for it. The card still lists every source, and shows both numbers.
- If the project grew: I would weight sources by type, from the outcome of the Flex
  interviews.

## D60. An LLM call merges cards that describe the same problem

Date: 2026-11-27. Details: CONTEXT.md 3.21.

- Chose: I chose one LLM call that groups the candidates that passed the gates, with
  the code keeping the best-ranked one of each group, over a merge by embedding
  distance or leaving the repeats, because 5 of my 15 cards were about film and
  flexible packaging, and the distances cannot tell repeats from different problems:
  two different problems were at 0.149 and two repeats at 0.151.
- Downside: the evidence of the merged clusters is not added to the kept card, the
  checks spent on them are lost, and the grouping can differ between runs. One of the
  first five groups joined two problems that I would keep apart.
- Accepted because: a reader of the top 15 sees each problem once, the merged clusters
  are named on the card and stay in the run folder, and a config switch turns it off.
- If the project grew: I would merge repeated clusters before pass 2, so that their
  evidence is joined and no check is spent twice.

## D61. A second label, "one specific problem", decides which clusters are checked

Date: 2026-11-27. Details: CONTEXT.md 3.21, 3.13, 3.19. Extends D56.

- Chose: I chose to add a second answer to the venture-fit call (is the statement one
  difficulty that one offer could work on), to label the first 300 clusters, and to
  check the first 35 that get both labels, over a wider pool with the old selection or
  a specificity term in the ranking, because I labeled all 1,472 clusters of a run by
  hand and 403 of the 414 specific ones never entered the pool of 70. The pool was the
  first clusters by number of sites and cost, and broad clusters have more sites.
- Downside: 300 label calls cost about $1.8 per run, more than the search of pass 2.
  The label agrees with my hand labels on 268 of 300 clusters, so about one checked
  cluster in three is still broad, and a different prompt version flipped the label of
  one ground-truth cluster.
- Accepted because: the checked clusters that I labeled specific went from 11 to 21 of
  35, and in the top 10 cards from 2 to 6. The gates and the 2-source rule were not
  the obstacle: 17 of 20 one-site clusters reached two sources in pass 2.
- If the project grew: I would rank by more than the source count, because 13 of the
  15 cards tie on the score and the broad ones still come first, and I would split a
  broad cluster into its specific members instead of dropping it.

## D62. Claude Opus writes the verdict and the card header

Date: 2026-11-27. Details: CONTEXT.md 3.15.

- Chose: I chose Opus 5.5 for the solutions and cost check and for the card synthesis,
  and kept Sonnet 5.5 for the card grouping, over Sonnet for all three, because on the
  same 35 clusters and pages Opus chose a better-fitting cost figure for 4 clusters
  and a worse one for none, and 1 of 15 titles passed the 12-word limit against 11.
- Downside: about $1.5 more per run. A better-fitting cost figure can be qualitative,
  which lowers the score of its card. The gap verdicts differ on only 3 of 35
  clusters, so the gain is in two fields, not in the judgment.
- Accepted because: the cost signal was the weakest card field in my trial review, and
  the grouping was not better on Opus, so it stays on the cheaper model.
- If the project grew: I would test the comparison on more clusters and on a second
  sector before fixing the model.

## D63. The cost limit of a run is $9

Date: 2026-11-27. Details: CONTEXT.md 3.19, 4.3. Supersedes D58.

- Chose: I chose to raise the limit of a fresh run from $7 to $9, over a label pool of
  200 clusters or Sonnet for the check, because a run with the final config measured
  $7.69 with pass 1 from the cache, so a fully fresh run is about $8.25 and would stop
  just before the cards are written.
- Downside: the run costs more than twice the first target of $3.5, and the limit
  followed the measured cost twice instead of holding it down.
- Accepted because: the two cheaper options give up what the measurements favored (the
  300 labels that find the specific clusters, and the better cost figures of Opus),
  and the development budget is $100 a month.
- If the project grew: I would cut the cost where it is, in the 300 label calls (a
  cached system prompt or a cheaper model after tuning) and in the page read of long
  pages.

## D64. `--replay` answers LLM calls from the cache too

Date: 2026-11-28. Details: CONTEXT.md 3.14.

- Chose: I chose to make `--replay` and the notebook use providers that read only the
  cache, for searches and for LLM calls, over a replay that covers only the search,
  because a replayed run with one LLM answer missing from the cache paid for that call
  with no warning, while the flag reads as "no API call".
- Downside: the flag can no longer replay the search and pay for fresh LLM calls. That
  mode, which I used for prompt tests, now needs `search.replay: true` in the config
  file. `--replay` together with `--no-llm-cache` is an error. The config snapshot of
  a run does not record that the LLM calls were replayed.
- Accepted because: a rerun of the final run must not be able to cost anything. It
  needs no API key, and a miss stops the run and names the missing call. The rerun in
  the notebook gave the same 15 cards with no paid call.
- If the project grew: I would add an LLM replay switch to the run config, next to
  `search.replay`, so that the snapshot records it.
