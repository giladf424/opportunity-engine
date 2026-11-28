# Opportunity Cards: polymers and plastics

Run `dev-stage15-d` at 2026-11-27T20:35:30+00:00, config `36b3e4d978ef05cd`.

- Clusters: 1472
- Passed the card gates: 30
- Cards listed: 15
- Single-source leads: 743

Rejections per gate (a cluster can fail several gates):

| Gate | Clusters |
| --- | --- |
| not_addressable | 195 |
| not_specific | 172 |
| not_checked | 1437 |
| sources | 1353 |
| cost | 143 |
| granularity | 196 |
| duplicate | 2 |

## Ranking

| # | Id | Title | Score | Sources | Cost | Gap |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `cl0072` | Pyrolysis and gasification operators turn little plastic waste into new plastic | 0.92 | 4 | quantified | open |
| 2 | `cl0049` | Recyclers and manufacturers lack PCR feedstock as post-consumer plastic is lost in collection | 0.85 | 9 | quantified | partial |
| 3 | `cl0065` | US MRFs and recyclers cannot economically sort and recover flexible packaging | 0.85 | 9 | quantified | partial |
| 4 | `cl0031` | MRFs: plastic film and flexible packaging jam single-stream sorting equipment | 0.85 | 8 | quantified | partial |
| 5 | `cl0007` | Mixed PE/PP recyclers get brittle, low-value blends from immiscible polyolefins | 0.85 | 7 | quantified | partial |
| 6 | `cl0035` | Brand owners and converters cannot prove recycled plastic content without costly audits | 0.85 | 7 | quantified | partial |
| 7 | `cl0033` | MRFs and recyclers cannot optically identify film, black and multilayer plastics | 0.85 | 6 | quantified | partial |
| 8 | `cl0058` | E-plastics recyclers cannot optically sort shredded black electronics plastics by polymer | 0.85 | 6 | quantified | partial |
| 9 | `cl0078` | Enzymatic PET recyclers face high enzyme costs scaling to industrial bioreactors | 0.85 | 6 | quantified | partial |
| 10 | `cl0002` | Mechanical recyclers cannot separate multilayer flexible films into quality recyclate | 0.85 | 5 | quantified | partial |
| 11 | `cl0043` | Injection molding plants scrap parts because molding defects are detected too late | 0.85 | 5 | quantified | partial |
| 12 | `cl0076` | Mixed polyolefin recyclers cannot afford compatibilizers at viable loadings | 0.85 | 5 | quantified | partial |
| 13 | `cl0125` | PFAS manufacturers and importers face costly TSCA 8(a)(7) retrospective reporting burden | 0.85 | 5 | quantified | partial |
| 14 | `cl0171` | WM Florida MRF struggles with 40% inbound contamination and soaked material | 0.85 | 5 | quantified | partial |
| 15 | `cl0029` | Packaging converters lack recycled polymer feedstock to meet PPWR recycled-content targets | 0.84 | 3 | quantified | open |

## Cards

### 1. Pyrolysis and gasification operators turn little plastic waste into new plastic (`cl0072`)

Pyrolysis and gasification plant operators converting plastic waste into new plastic recover only a small share of the waste as new plastic and suffer economic and environmental metrics far worse than virgin polymers.

- Actor: Pyrolysis and gasification plant operators processing plastic waste
- Process: Pyrolysis or gasification of plastic waste into new plastic
- Cost: Only 0.1 to 6 percent of the waste becomes new plastic; economic and environmental metrics 10 to 100 times worse than virgin polymers
- Value-chain stage: recycling

Score 0.92: `0.40 * 0.80 (sources) + 0.30 * 1.00 (cost) + 0.30 * 1.00 (gap)`

Cost signal (quantified): only 0.1 to 6 percent of this plastic waste can become new plastic

> "Yet pyrolysis can't actually recycle much—if any—plastic. A 2023 study by scientists from the Department of Energy's National Renewable Energy Lab (NREL) found that when pyrolysis is used to process plastic waste, only 0.1 to 6 percent of this plastic waste can become new plastic." (plasticstoday.com)

Existing solutions (gap: open):

- [Axens Rewind Mix process](<https://www.axens.net/resources-events/news/pr-borealis-selects-axens-rewindr-mix-process-its-plastics-pyrolysis-oil>) (product): It purifies pyrolysis oil for steam cracking but does not raise the low share of waste that ends up as new plastic or close the cost and emissions gap to virgin polymers, and its claims come only from vendor marketing.
- [Gasification integrated with mechanical recycling](<https://pubs.rsc.org/gc/article/28/5/2294/1247440/Enhancing-circularity-of-polyolefins-via>) (research): It is a research process concept, not a deployed solution, and it improves circularity by adding mechanical recycling rather than fixing the yield of gasification itself.

To verify (named by the model, not found on a page): Honeywell UpCycle Process Technology, Mura Technology HydroPRS, Plastic Energy TAC, Agilyx

Clusters with the same problem, merged into this card: `cl0188`

Independent sources (4), one excerpt each:

- "Yet pyrolysis can't actually recycle much—if any—plastic. A 2023 study by scientists from the Department of Energy's National Renewable Energy Lab (NREL) found that when pyrolysis is used to process plastic waste, only 0.1 to 6 percent of this plastic waste can become new plastic." ([plasticstoday.com](<https://www.plasticstoday.com/advanced-recycling/chemical-recycling-technologies-face-challenges-in-plastic-sustainability-goals>), industry_press, 2026-07-10)
- "This is primarily due to the high energy demand of gasification and syngas reforming, the need for additional process inputs such as pure O 2, and the relatively low product yield." ([pubs.rsc.org](<https://pubs.rsc.org/gc/article/28/5/2294/1247440/Enhancing-circularity-of-polyolefins-via>), academic_paper, 2025-12-05)
- "Nonetheless, high capital and operational costs challenge its feasibility, particularly for small-scale operations." ([doi.org](<https://doi.org/10.31603/mesi.14149>), academic_paper, 2025-07-13)
- "Most of the old plastic that goes into pyrolysis doesn’t actually become new plastic." ([propublica.org](<https://www.propublica.org/article/delusion-advanced-chemical-plastic-recycling-pyrolysis>), industry_press, 2024-06-20)

### 2. Recyclers and manufacturers lack PCR feedstock as post-consumer plastic is lost in collection (`cl0049`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

Plastics recyclers and manufacturers cannot secure enough PCR feedstock because post-consumer plastic is lost during collection and handling, so brands fall short of PCR goals and mandates.

- Actor: Plastics recyclers and manufacturers needing PCR feedstock
- Process: Collecting and supplying post-consumer plastic as PCR feedstock
- Cost: Millions of tons of potential PCR feedstock never enter the system; brands cannot meet PCR goals or mandates
- Value-chain stage: collection and sorting
- Affected actors: Brand owners with PCR content goals, Packaging producers needing food-grade PCR, PET reclaimers
- Why now: The US is falling short of its 2025 plastics packaging goals, and brand commitments and state-level recycled-content requirements are pulling up rPET demand while collection is not delivering more material. Smithers estimates that meeting global recycled-content targets would need almost 25 million tonnes of PCR by 2030, leaving an 18.4 million-tonne gap.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): more than 2 million tonnes of PET bottles a year never reach the collection system in the United States

> "more than 2 million tonnes of PET bottles a year never reach the collection system in the United States." (dontwasteit.hu)

Existing solutions (gap: partial):

- [GPT Circular feedstock supply programs](<https://www.gptcircular.com/>) (startup): It covers only a few regions (Australia, Indonesia, USA, Singapore, SE Asia), mainly PE and PP, and the receiving facility still has to sample and test whether the feedstock is suitable.
- [ReCircle](<https://linkedin.com/company/recircle>) (startup): It only processes soft LDPE waste at sites that generate it, so post-consumer plastic lost in household and municipal collection is not addressed, and the claim appears only on its own marketing page.
- [PureCycle Technologies purification process](<https://www.waste360.com/plastics/eunomia-report-details-plastics-recycling-in-north-america>) (startup): It purifies polypropylene that has already been recovered but does not stop losses during collection, and it is still in early stages of ramping up production.
- [Impact Recycling flexible plastics facility funded by Nestlé](<https://about.bnef.com/insights/finance/companies-circular-plastic-ambitions-slow-as-costs-bite/>) (startup): It adds reprocessing capacity for flexible plastics at a single UK facility but does not increase the amount of post-consumer plastic that is collected.

To verify (named by the model, not found on a page): TOMRA reverse vending machines, AMP Robotics AI sorting, Closed Loop Partners infrastructure funds, Greyparrot waste analytics

Independent sources (9), one excerpt each:

- "For the plastics industry, these access gaps represent millions of tons of potential PCR feedstock that never enters the collection system. The report noted multifamily housing, which represents a growing share of US households, particularly in urban markets, remains largely unserved by convenient recycling programs." ([plasticstoday.com](<https://www.plasticstoday.com/packaging/us-recycling-crisis-only-21-recovery-rate>), industry_press, 2026-06-24, 1 more page)
- "In the U.S., about 24 percent of PET is collected for recycling, with 19 percent actually making it into new packaging, as 5 percent is lost during collection or sorting, according to Eunomia." ([waste360.com](<https://www.waste360.com/plastics/eunomia-report-details-plastics-recycling-in-north-america>), industry_press, 2025-07-16)
- "A significant share is lost at collection and sorting, before it ever becomes recyclate." ([packaginginsights.com](<https://www.packaginginsights.com/news/systemiq-earth-action-packaging-data-hub.html>), industry_press, 2026-11-23)
- "Supply Gaps Remain: Despite added reclamation capacity, the U.S. will still fall short in meeting 2025 plastics packaging goals, especially for PET, unless collection rates and advanced recycling capabilities increase significantly." ([plasticsindustry.org](<https://www.plasticsindustry.org/newsroom/new-study-reveals-progress-and-challenges-in-meeting-recycled-content-goals-for-packaging/>), trade_association, 2025-04-24)
- "more than 2 million tonnes of PET bottles a year never reach the collection system in the United States." ([dontwasteit.hu](<https://dontwasteit.hu/en/napcor-pet-recycling-report-2025/>), industry_press, 2026-11-17)
- "For PET bottles, an estimated 27 % of the collected materials are lost -13 % occurring at the sorting facility and 14 % at the processor facility (Eunomia 2021) . HDPE bottles, PP plastic, rigid plastics (resin codes #3-#7), and PET other rigid plastics have losses of 28 %, 41 %, 44 %, and 68 % respectively facility (Eunomia 2021 ). Most of the losses occur at the sorting facility." ([doi.org](<https://doi.org/10.6028/nist.ams.100-64>), government_report, 2024-10-24)
- "Smithers calculates that meeting global recycled-content targets would require almost 25 million tonnes of PCR polymer by 2030." ([packagingnews.com.au](<https://www.packagingnews.com.au/news/research-and-analysis/pcr-demand-heads-for-supply-crunch>), industry_press, 2026-11-10)
- "Despite momentum, several structural barriers explain why companies miss 2025 recycled content goals." ([plasticsengineering.org](<https://www.plasticsengineering.org/2025/10/why-2025-post-consumer-recycled-pcr-targets-are-slipping-009836/>), industry_press, 2025-10-09)
- "The undersupply of high-grade recycled plastic in many markets is stifling brand owners’ ability to achieve their targets, resulting in some delaying or revising their goals." ([about.bnef.com](<https://about.bnef.com/insights/finance/companies-circular-plastic-ambitions-slow-as-costs-bite/>), industry_press, 2024-10-03)

### 3. US MRFs and recyclers cannot economically sort and recover flexible packaging (`cl0065`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

US MRFs and FFP recyclers leave film and flexible packaging largely unrecovered because processing and sorting it costs more than its commodity value and contamination and sortation challenges limit what can be recovered from mixed streams.

- Actor: MRFs and FFP recyclers in the US
- Process: processing and sorting film and flexible packaging in recycling systems
- Cost: less than 1% of FFP recycled nationwide
- Value-chain stage: collection and sorting
- Affected actors: local recycling programs, buyers of paper and plastic commodity bales, MRF workers, households without curbside film recycling access, brand owners funding recycling subsidies
- Why now: Flexible packaging production is growing about 4% a year (2025), so the unrecovered volume keeps rising while less than 1% is recycled nationwide.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): less than 1% of FFP is recycled nationwide

> "Despite 4% annual growth in FFP production, less than 1% is recycled nationwide, a gap consisting of interconnected challenges across the recycling system, said Katherine Huded, executive director of material systems at The Recycling Partnership, during a recent webinar." (resource-recycling.com)

Existing solutions (gap: partial):

- [AMP Robotics Vortex system](<https://resource-recycling.com/plastics/2023/02/28/grant-brings-film-recovery-tech-to-southeast-facility/>) (product): It targets only monomaterial PE bags and wraps, not multilayer pouches and chip bags, and its first installation was still only scheduled.
- [AMP ONE (AMP Smart Sortation)](<https://ampsortation.com/applications/film>) (startup): The 95% purity claim comes only from vendor marketing, and the page does not address whether sorted film bales cover their processing cost given weak commodity value.
- [AUTOSORT SPEEDAIR (TOMRA)](<https://f.nordiskemedier.dk/2r9ylsxwsic6ljaa.pdf>) (product): It improves the mechanics of sorting lightweight film, but it does not solve the gap between processing cost and commodity value or the contamination of mixed streams; no limit is stated beyond the vendor's own claims.
- [FCC Environmental Houston MRF upgrade with TOMRA optical sorters](<https://resource-recycling.com/plastics/2025/09/03/fcc-gets-single-largest-trp-grant-for-film-collection/>) (product): It is a single grant-funded MRF retrofit, which shows that the upgrade depends on outside funding rather than being economically viable for MRFs generally.
- [US Flexible Film Initiative (USFFI)](<https://resource-recycling.com/plastics/2025/10/15/ffp-barriers-continue-to-restrict-recycling-systems/>) (product): It relies on brand-funded subsidies to bridge the cost gap, because most operators cannot recycle FFP without the incentive, and it does not address the technical sorting challenges.
- [DATABEYOND FASTSORT-FILM Optical Sorter](<https://www.databeyond.com/blog/improving-plastic-film-recycling-with-databeyond-fastsort-film-optical-sorter>) (product): It is limited to items of 50–300 mm, and its performance is supported only by vendor claims, with no economic viability shown.
- [Digimarc digital watermarking for flexible packaging sorting](<https://www.digimarc.com/blog/digimarcs-digital-watermarking-technology-validated-advanced-sorting-flexible-packaging>) (product): It works only on packaging that carries watermarks, so it depends on brand adoption, and the notes show no broad MRF deployment.
- [Hefty ReNew program with Dow](<https://www.packworld.com/sustainable-packaging/reusable-returnable/article/22884281/packaging-recycling-summit-focuses-on-value-chain-collaboration>) (product): It is a regional, consumer-paid bag program that keeps film out of the MRF line instead of making MRF film sorting viable, and it is described as an intermediate step.

To verify (named by the model, not found on a page): STEINERT UniSort Film, Pellenc ST Mistral+, Bulk Handling Systems Max-AI, Greyparrot, Trex (store drop-off film recycling into composite decking), Brightmark (chemical recycling of film)

Independent sources (9), one excerpt each:

- "Despite 4% annual growth in FFP production, less than 1% is recycled nationwide, a gap consisting of interconnected challenges across the recycling system, said Katherine Huded, executive director of material systems at The Recycling Partnership, during a recent webinar." ([resource-recycling.com](<https://resource-recycling.com/plastics/2025/10/15/ffp-barriers-continue-to-restrict-recycling-systems/>), industry_press, 2025-10-15, 2 more pages)
- "Flexible plastic or plastic film waste from packaging, agriculture, and construction applications grows at a rate of at least 92 million metric tons a year, is considered challenging to recycle, and is typically landfilled." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC13517727/>), academic_paper, 2026-08-21)
- "However, the sortation of film, dark plastics, and plastics comprising multiple types of polymers remains challenging. Improvements and/or new solutions in the automated sorting of plastics are forthcoming." ([mdpi.com](<https://www.mdpi.com/2313-4321/9/4/59>), academic_paper, 2024-07-15)
- "An estimated 7 million tons of multi-material, film or flexible packaging is tossed annually in the U.S. alone, but the current recycling rate is less than 5 percent because most curbside recycling programs can’t handle it, Banatao said. One big sticking point is the inability of recycling equipment to recognize and separate clear films from other materials on conveyor belts." ([trellis.net](<https://trellis.net/article/alphabet-x-dow-complex-plastics-database/>), industry_press, 2025-04-30)
- "Flexible films remain one of the most problematic materials in the recycling stream. Their lightweight, multi-layered, multi-material nature makes them difficult to both sort and reprocess." ([packagingnews.co.uk](<https://www.packagingnews.co.uk/features/biffas-scaling-ambition-for-uks-recycling-targets-06-08-2025>), industry_press, 2025-08-06)
- "Shared De Bigit, flexible film, such as monolayer PE film, is a particular anathema to MRFs and reprocessors, as it wraps around the sorting equipment and causes jams, many times resulting in time-consuming shutdowns." ([packworld.com](<https://www.packworld.com/sustainable-packaging/reusable-returnable/article/22884281/packaging-recycling-summit-focuses-on-value-chain-collaboration>), industry_press, 2024-01-25)
- "Capturing flexible plastics is not the problem. We do not have a market that makes processing them economically viable, Read told the conference." ([pulpapernews.com](<https://www.pulpapernews.com/20260821/18089/recycling-debate-flexible-plastics-expose-gaps-system>), industry_press, 2026-08-21)
- "Their complex material composition, lack of viable end markets, and disruptive impacts on recycling operations make them costly and problematic for recycling operators to manage." ([ambr-recyclers.org](<https://ambr-recyclers.org/2025/10/the-costs-and-complications-of-flexible-and-film-plastics-in-single-stream-curbside-recycling/>), ngo_report, 2025-10-03)
- "Current UK facilities can process only 25,000 to 50,000 tonnes annually against projected demand, while gate fees varied from £80 to over £1,000 per tonne during the trial period, highlighting the lack of both market value and stability for FPP that could be a deterrent for further investment in infrastructure." ([resourcemedia.eco](<https://resourcemedia.eco/article/flexcollect-results-show-blueprint-flexible-plastic-packaging-collections>), industry_press, 2025-09-01)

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

### 5. Mixed PE/PP recyclers get brittle, low-value blends from immiscible polyolefins (`cl0007`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

Recyclers of mixed polyolefin waste (PE and PP) face immiscible blends after melt-blending that have poor interfacial adhesion, brittleness and reduced elongation, so the recycled resin has diminished mechanical properties and low commercial value.

- Actor: Recyclers of mixed postconsumer polyolefin plastics
- Process: Melt-blending and mechanical recycling of mixed PE/PP polyolefin waste
- Cost: Elongation at break below 20% and low-value recycled material
- Value-chain stage: recycling
- Affected actors: plastic processors using recycled polyolefins

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): intrinsically brittle PE/iPP blends (εb < 20%)

> "In this study, we have achieved significant toughness in intrinsically brittle PE/ i PP blends (ε b < 20%) by incorporating small amounts (ca. 1 wt%) of strategically designed EXE triblock block copolymers." (pnas.org)

Existing solutions (gap: partial):

- [Dow Engage POE compatibilizer (grade 8100)](<https://www.ptonline.com/articles/compatibilizers-for-recycling-upcycling-polyolefins-and-other-volume-commodity-plastics>) (product): Industry press reports a threefold gain in elongation for HDPE/PP 70/30. Related academic work shows elastomer compatibilizers like EOC work less well in real recycled blends with contaminants, so recycled resin still deforms less than virgin.
- [Olefin block copolymers (INFUSE OBC, Dow)](<https://pubs.acs.org/chreay/article/124/16/9609/154643/Advances-in-Nonreactive-Polymer-Compatibilizers>) (product): Needs high loadings (over 8 wt% in some blends) and lowers modulus, and the page says compatibilizer cost limits economic viability for low-value recycled resin.
- [ExxonMobil Vistamaxx](<https://www.ptonline.com/articles/compatibilizers-for-recycling-upcycling-polyolefins-and-other-volume-commodity-plastics>) (product): Covers PE/PP but needs grafted grades for streams with polar contaminants, and the notes give no data on how far it restores elongation in real recycled feeds.
- [Kraton CirKular+ Compatibilization Series (C1000, C1010)](<https://www.ptonline.com/articles/compatibilizers-for-recycling-upcycling-polyolefins-and-other-volume-commodity-plastics>) (product): Reported gains are in impact and yield strength rather than elongation, and a related academic study saw tensile and impact strength drop at larger processing scales.
- [Interface Polymers Polarfin di-block copolymer additive](<https://www.ptonline.com/articles/compatibilizers-for-recycling-upcycling-polyolefins-and-other-volume-commodity-plastics>) (startup): No performance data or adoption level stated; the claims are reported only as the company's own.
- [Ampacet 1000889-S compatibilizer masterbatch](<https://doi.org/10.5185/amlett.2020.111572>) (product): Tested only on LLDPE/PP blends, and the authors note compatibilizers' relatively high cost and that no universal compatibilizer is cost-effective for every blend.
- [EXE triblock copolymer compatibilizer](<https://www.pnas.org/doi/10.1073/pnas.2508921122>) (research): Restores near-virgin toughness at 1 wt% but is still research, with hydrogenation solubility challenges for industrial production.
- [RockyTech WeCAN reactive compatibilizers (RevLink-101/201)](<https://www.sbir.gov/awards/196954>) (research): Still a prototype; masterbatch development, certification and pilot scale-up are not yet done.

To verify (named by the model, not found on a page): Mitsui Chemicals Tafmer, Dow INTUNE

Independent sources (17, 7 counted (the limit on academic papers applies)), one excerpt each:

- "For example, just eight weight percent (wt %) of iPP with HDPE results in an immiscible polymer melt blend and brittle materials that are of low value." ([pubs.acs.org](<https://pubs.acs.org/chreay/article/124/16/9609/154643/Advances-in-Nonreactive-Polymer-Compatibilizers>), academic_paper, 2024-08-28)
- "Commercially recycled PE and i PP typically exhibit purities ranging from 70 to 90% (16), resulting in materials with diminished toughness due to the weak PE/ i PP interfacial strength rooted in phase separation driven by intrinsic thermodynamic incompatibility (17, 18)." ([pnas.org](<https://www.pnas.org/doi/10.1073/pnas.2508921122>), academic_paper, 2025-07-18)
- "To counter mechanical recycling's degradation (e.g., chain scission reducing tensile strength by 20–40%), innovations like compatibilizers and solid-state polymerization restore properties, enabling multi-cycle use." ([pubs.rsc.org](<https://pubs.rsc.org/ra/article/15/48/40541/908544/Advanced-technologies-for-plastic-waste-recycling>), industry_press, 2025-10-20)
- "During the recycling of polyethylene (PE)-based agricultural film waste, the presence of small amounts of polypropylene (PP)-containing films can significantly deteriorate the mechanical properties of the recycled material. This is primarily due to the immiscibility between PE and PP in such complex multiphase systems." ([pubs.rsc.org](<https://pubs.rsc.org/en/content/articlepdf/2026/va/d5va00186b>), academic_paper, no date)
- "Scanning electron microscopy (SEM) shows that (i) recycled compounds have smaller domain sizes than virgin compounds, and (ii) addition of a compatibilizer is much more effective on domain sizes reduction in virgin compounds than in recycled ones." ([doi.org](<https://doi.org/10.1002/pen.24125>), academic_paper, 2015-06-30)
- "The problem is emphasized in the case of recycled blends which suffer irreversible thermo-oxidative degradation during successive manufacturing processes, i.e., these recycled blends usually present lower thermal and mechanical properties compared to virgin ones [7] ." ([doi.org](<https://doi.org/10.5185/amlett.2020.111572>), academic_paper, 2020-10-20)
- "Compatibilizing effects of ethylene/propylene (EPR) diblock copolymers on the morphology and mechanical properties of immiscible blends produced from recycled low-density polyethylene (PE-LD) and high-density polyethylene (PE-HD) with 20 wt.-% of recycled poly(propylene) (PP) were investigated." ([exa.ai](<https://exa.ai/library/publication/fm1rxqcb1mh>), academic_paper, 2002-02-01)
- "Two different recycled PP/PE blends were used: a 50/50 by weight PP/HDPE white blend (0 W), and a black blend (0B) comprising 85/15 PP/LLDPE by weight. The mechanical properties, thermal properties, and morphology of these injection‐moldable blends indicate that compatibilization took place." ([doi.org](<https://doi.org/10.1002/pat.6645>), academic_paper, 2024-11-01)
- "Zhang explains that while the presence of PP in HDPE typically improves stiffness as measured by flexural modulus, it compromises toughness as indicated by impact strength and tensile elongation, due to the incompatibility of the two components." ([ptonline.com](<https://www.ptonline.com/articles/compatibilizers-for-recycling-upcycling-polyolefins-and-other-volume-commodity-plastics>), industry_press, 2022-07-14)
- "Immiscible and incompatible binary blends of commercial polypropylene (PP)/polyethylene (PE) display poor mechanical properties. The addition of compatibilizer to reinforce and enhance an adhesion at the interfaces between PE–PP mixtures has been conducted." ([doi.org](<https://doi.org/10.1002/app.25945>), academic_paper, 2007-03-27)
- "PE and PP are immiscible and their simple blends have poor mechanical properties." ([sbir.gov](<https://www.sbir.gov/awards/196954>), government_report, no date)
- "Polyethylene (PE) and polypropylene (PP), which alone account for more than half of the world's primary polymer production and waste generation, are the most critical example, with an estimated 95% loss of value after recycling." ([anr.fr](<https://anr.fr/Project-ANR-24-CE06-2357>), government_report, no date)
- "The differences in molecular chain structure, polarity, and crystallinity among mixed polyolefins severely weaken interfacial adhesion in their blends, posing a critical barrier to the efficient upcycling of mixed waste polyolefin plastics." ([pubs.acs.org](<https://pubs.acs.org/iecred/article/65/38/20507/5432840/Upcycling-of-Mixed-Polyolefins-via-a-Grafting>), academic_paper, 2026-09-18)
- "Since both polymers can not be separated but are also not miscible on the molecular scale, they form low-quality blends upon recycling." ([nwo.nl](<https://www.nwo.nl/en/projects/uwigx31672>), government_report, no date)
- "Plastic waste management poses significant challenges due to the inefficiency of traditional recycling methods, particularly for mixed polyolefins. Herein, we introduce a bismaleimide-based dynamic cross-linker (DTBMI) featuring disulfide bonds, specifically designed to compatibilize and upcycle polypropylene (PP) and polyethylene (PE) blends." ([doi.org](<https://doi.org/10.1021/acs.iecr.5c03426>), academic_paper, 2025-11-10)
- "This is because such mixed plastics, especially polar/apolar polymer mixtures, are typically incompatible and phase separate, leading to materials with substantially inferior properties. To address this key barrier, here we introduce a new compatibilization strategy that installs dynamic crosslinkers into several classes of binary, ternary and postconsumer immiscible polymer mixtures in situ." ([nature.com](<https://www.nature.com/articles/s41586-023-05858-3>), academic_paper, 2023-04-26)
- "The second barrier in r-PO recycling is their low mechanical properties due to poor interfacial adhesion between different polymers of the r-POs. This issue is traditionally addressed by using compatibilizers." ([doi.org](<https://doi.org/10.1021/acsomega.4c10910>), academic_paper, 2025-04-11)

### 6. Brand owners and converters cannot prove recycled plastic content without costly audits (`cl0035`)

Manufacturers and brand owners of plastic products cannot visually or by lab test distinguish recycled from virgin plastic, so they cannot credibly substantiate recycled-content claims without independent third-party verification of the supply chain, and many self-certify instead, which risks misleading claims.

- Actor: Manufacturers, brand owners and converters of plastic products with recycled content
- Process: Verifying and communicating recycled (PCR) content claims to customers and consumers through audits and certification
- Cost: Audit costs and time spent on audits; loss of advertising credibility and risk of misleading recycled-content claims
- Value-chain stage: use in packaging and products
- Affected actors: consumers, business customers, recyclers, polymer suppliers, UK importers
- Why now: Recycled-content laws such as California SB 54 make certification essential for compliance, and governments increasingly require third-party verification. Reports from 2026 say UK rules could add audit and documentation requirements for recyclers, polymer suppliers, converters and importers.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): packaging labelled as containing between 30% and 100% recycled plastic, while the actual share of recovered polymers does not exceed around 5%

> "sold in packaging labelled as containing between 30% and 100% “recycled plastic”. However, supply-chain analysis showed that the actual share of recovered polymers does not exceed around 5%." (investigativejournalismforeu.net)

Existing solutions (gap: partial):

- [flustix RECYCLED certification](<https://flustix.com/en/faq/>) (product): Assessment takes four to twelve weeks at individually priced cost, so the audit time and cost burden the pain point names remains.
- [flustix sub-licence model](<https://flustix.com/en/faq/>) (product): Avoids duplicated audits only when an upstream supplier is already certified, and it cannot extend beyond the parent certification's scope.
- [RecyClass certification](<https://projetcelsius.com/en/blog/ppwr-recycled-content-verification/>) (product): Works only when recyclers are themselves EN 15343 certified and must be renewed yearly, so annual audit effort continues.
- [ISCC PLUS mass balance chain of custody](<https://www.sonoco.com/na/sustainability/sustainability-unpacked/how-sonoco-tracks-measures-certifies-recycled-content>) (product): Allocates recycled content on paper rather than physically and requires every supplier to be certified; the page admits it is not a perfect system, and press reports misleading claims under mass balance.
- [Circularise Trace and Collect software](<https://www.eiceu.com/report/circularise-eic-accelerator-plastics-traceability>) (startup): Digital records still rely on data entered by supply chain parties and on existing auditors, and the volume it certifies is unpublished.
- [Kamilo traceability software](<https://resource-recycling.com/plastics/2025/03/12/materials-traceability-tools-add-pcr-accountability-trust/>) (startup): No gap stated.
- [Certified Recycled Plastic](<https://www.certifiedrecycledplastic.com/home>) (product): No gap stated, but the claim comes only from vendor marketing and relies on records rather than physical verification.
- [demi (mass balance proof agent)](<https://godemi.com/en-us/use-cases/prove-your-recycled-content>) (startup): Only prepares mass balance calculations and declarations; it does not provide independent verification, and the legal assessment stays with the customer.

To verify (named by the model, not found on a page): SCS Global Services Recycled Content Certification, UL 2809 Environmental Claim Validation, Global Recycled Standard (GRS) / Recycled Claim Standard (Textile Exchange), EuCertPlast, SMX (Security Matters) molecular marker technology, Polysecure tracer-based sorting and marking

Independent sources (7), one excerpt each:

- "Weil einem Kunststoff jedoch grundsätzlich nicht angesehen werden kann, ob es sich um Recycling- oder „virgin“-Kunststoff handelt, und selbst Labortests hierüber nicht sicher Auskunft geben können, bedarf es für eine glaubwürdige Kommunikation des Rezyklatgehaltes gegenüber Verbraucherinnen*Verbrauchern oder gewerblichen Kundinnen*Kunden einer Überprüfung der Lieferkette und Herstellungsprozesse" ([umweltbundesamt.de](<https://www.umweltbundesamt.de/themen/zertifikate-fuer-recycling-kunststoffe-hohe>), government_report, 2026-08-26)
- "“Traceability isn’t expensive from our perspective, but audits are, and they’re time-consuming,” Robberson said. And although many companies are making good-faith efforts at transparency, “a lot of them are self-certifying.”" ([resource-recycling.com](<https://resource-recycling.com/plastics/2025/03/12/materials-traceability-tools-add-pcr-accountability-trust/>), industry_press, 2025-03-12, 1 more page)
- "Unfortunately, you can’t tell whether plastic is recycled or new just by looking at it. That’s why certification is essential to comply with recycled content requirements in laws like California SB 54." ([plasticsrecycling.org](<https://plasticsrecycling.org/how-certification-builds-confidence-in-recycled-content/>), trade_association, 2026-06-04)
- "Recycled plastic looks like virgin plastic. Once it is melted into a car part or a suitcase, no test on the finished product shows how much of it was recycled, so buyers have to trust paperwork from suppliers they often do not know." ([eiceu.com](<https://www.eiceu.com/report/circularise-eic-accelerator-plastics-traceability>), industry_press, 2026-10-07)
- "RECOUP argues that weak verification systems are allowing virgin plastic to be sold under false recycled content claims, undermining both the tax and the industry it was meant to support." ([resourcemedia.eco](<https://resourcemedia.eco/article/uk-plastic-packaging-tax-undermined-fraudulent-recycled-content-claims>), industry_press, 2025-09-22)
- "At the heart of the issue is an accounting method known as “mass balance”, used under certification schemes such as ISCC (International Sustainability and Carbon Certification). Under this system, “recycled content” can be allocated on paper across batches of plastic based on overall inputs and estimated yields, rather than the physical share of recycled material in each product." ([investigativejournalismforeu.net](<https://investigativejournalismforeu.net/projects/plastic-on-fire/>), industry_press, 2026-02-05)
- "Recyclers, polymer suppliers and converters could face additional audit and documentation requirements, while UK importers could need certification from overseas suppliers." ([packaging-gateway.com](<https://www.packaging-gateway.com/features/could-recycled-content-certification-become-mandatory-across-uk-plastic-packaging/>), industry_press, 2026-10-03)

### 7. MRFs and recyclers cannot optically identify film, black and multilayer plastics (`cl0033`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

Material recovery facilities and recyclers running automated optical sorting of mixed plastic waste by polymer type cannot reliably identify certain plastics, such as film, dark plastics, multi-polymer items and additive-loaded plastics, so sorting accuracy stays limited on real-world feedstock.

- Actor: Recyclers and operators of Materials Recovery Facilities
- Process: Automated optical sorting of plastic waste by polymer type
- Cost: Limited sorting accuracy on real-world plastics
- Value-chain stage: collection and sorting
- Affected actors: buyers of recycled plastic material, users needing food-grade recyclate
- Why now: New MWIR and hyperspectral sorting systems reached early testing and customer trials in 2025-2026, which makes the gap more addressable now. In 2024, 55% of the black plastic packaging that Greyparrot detected still ended up in residue lines.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): 55% of the black plastic packaging detected, by mass, showed up in residue lines bound for disposal

> "In 2024, 55% of the black plastic packaging that Greyparrot's technology detected, by mass, showed up in residue lines bound for disposal instead of being captured for recycling." (packagingdive.com)

Existing solutions (gap: partial):

- [TOMRA AUTOSORT BLACK, GAINnext](<https://veriprajna.com/solutions/materials-recovery-ai>) (product): It handles only black plastics, is sold bundled at EUR 450-650K and cannot be retrofitted onto non-TOMRA lines, so many MRFs cannot afford or adopt it.
- [UniSort Black (STEINERT)](<https://steinertglobal.com/us/sorting-systems/sensor-sorting/nir-sorting-systems/unisort-black/>) (product): It covers only dark and black objects, not film, multilayer or additive-loaded plastics, and its MWIR variant is reported as a flake finishing sorter at about 1 t/h rather than a whole-object MRF sorter.
- [Sesotec VARISORT+ CARBON BLACK](<https://www.circular-economy-news.com/index.php/technology/sorting-technologies/sesotec-targets-the-blind-spot-in-plastics-sorting-black-plastics>) (product): It addresses only carbon-black plastics on pre-shredded material and is still at the customer-testing stage, not proven in routine operation.
- [Machinex AI optical sorters](<https://www.packagingdive.com/news/recycling-technology-advancements-black-rigid-plastic-packaging/759439/>) (product): It is in early testing and cannot yet identify black plastics by discrete polymer.
- [FASTSORT-FILM-AI-SPEC (DATABEYOND)](<https://www.databeyond.com/news/chinas-first-ai-hyperspectral-film-sorter-achieving-precise-film-sorting-from-msw>) (product): It covers film only, at about 90% accuracy that varies with input composition, and the claim rests only on vendor marketing.
- [TOMRA AUTOSORT with optical and near-infrared detection (applied with Syensqo)](<https://www.syensqo.com/en/press-release/syensqo-partners-tomra-advance-sorting-multilayer-pvdc-packaging-waste>) (product): It targets PVDC multilayer films only and reaches just over 80% selectivity on post-consumer mixed plastics.
- [Metaspectral hyperspectral vision system with Fusion software](<https://www.plasticsmachinerymanufacturing.com/recycling/article/55322695/metaspectrals-hyperspectral-vision-tech-boosts-plastics-recycling-accuracy>) (startup): Material coverage beyond its examples is not shown, and methods for harder streams such as shredded automotive residue are still in development.
- [Veriprajna MWIR Black Plastic Recovery Module](<https://veriprajna.com/solutions/materials-recovery-ai>) (startup): It covers black polymers only, at 88-93% field accuracy, and cooler life limits continuous operation to about 14-18 months between swaps.

To verify (named by the model, not found on a page): Pellenc ST Mistral+, AMP Robotics, HolyGrail 2.0 digital watermarks initiative, Redwave (BT-Wolfgang Binder), Recycleye

Independent sources (15, 6 counted (the limit on academic papers applies)), one excerpt each:

- "They sort using automated sorting technologies (such as infrared signature, image recognition, or embedded tags) or through manual labor based on product type (for example, PET drink bottles, HDPE milk jugs, PP yogurt pots), but cannot typically distinguish additive composition beyond, in some instances, an item’s color (for example, natural (uncolored) vs. colored HDPE containers)." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC11483869/>), academic_paper, 2024-08-13)
- "To conclude, our findings are that optic recognition methods have limited success in accurate sorting of real-world plastics at MRFs, primarily because they rely on physical properties such as color and shape." ([arxiv.org](<https://arxiv.org/abs/2505.16513>), academic_paper, 2025-05-22)
- "However, the sortation of film, dark plastics, and plastics comprising multiple types of polymers remains challenging." ([mdpi.com](<https://www.mdpi.com/2313-4321/9/4/59>), academic_paper, 2024-04-30)
- "A typical U.S. materials recovery facility’s optical sorters with near-infrared sensors can't distinguish black packaging items from the dark conveyors they travel on through sorting lines, said Brent Bell, vice president of recycling at WM." ([packagingdive.com](<https://www.packagingdive.com/news/recycling-technology-advancements-black-rigid-plastic-packaging/759439/>), industry_press, 2025-09-09)
- "In contrast to post-industrial MPP, post-consumer MPP still ends up in incinerators or as low-quality products, mainly because of the lacking ability to sort. This study investigates the detectability of post-consumer MPP with near-infrared spectroscopy, the state-of-the-art technology for sensor-based waste sorting." ([pubmed.ncbi.nlm.nih.gov](<https://pubmed.ncbi.nlm.nih.gov/33556715/>), academic_paper, 2021-03-15)
- "One of the main challenges in plastic sorting is that the detection and separation of multilayer packaging from other materials is not possible yet." ([digital.detritusjournal.com](<https://digital.detritusjournal.com/File/Download?code=6b55fa0f-a360-46ec-9b30-3575d1f25a06>), academic_paper, no date)
- "Besides, they can not be separated from recyclable monolayer films using near-infrared spectroscopy in material recovery facilities." ([mdpi-res.com](<https://mdpi-res.com/d_attachment/polymers/polymers-14-03926/article_deploy/polymers-14-03926.pdf?version=1663670674>), academic_paper, no date)
- "Unlike conventional Near-Infrared (NIR) systems, which can struggle to identify black plastics because carbon black absorbs near-infrared radiation, the new system uses Mid-Wave Infrared (MWIR) technology to detect material-specific spectral signatures." ([circular-economy-news.com](<https://www.circular-economy-news.com/index.php/technology/sorting-technologies/sesotec-targets-the-blind-spot-in-plastics-sorting-black-plastics>), industry_press, 2026-09-01)
- "A typical sensor used in conveyor belts works with near-infrared lights that are not able to detect the colour black. The colour comes from a pigment called carbon black. You can add this pigment to any type of plastic. That’s why you can’t tell the difference between plastics made black with this pigment: they are the same to the sensors." ([vttresearch.com](<https://www.vttresearch.com/en/news-and-ideas/applying-sensors-and-hyperspectral-imaging-sorting-plastics>), government_report, no date)
- "The process eventually led to separating black plastics. Doumet said the company is currently working on separating shredded automotive residue." ([plasticsmachinerymanufacturing.com](<https://www.plasticsmachinerymanufacturing.com/recycling/article/55322695/metaspectrals-hyperspectral-vision-tech-boosts-plastics-recycling-accuracy>), industry_press, 2025-11-20)
- "Sensor-based sorters operating in the Near-Infrared (NIR) range are commonly used to sort post-consumer plastics. However, this method fails, when the NIR light is fully absorbed by carbon black pigments, which are present in black plastics." ([doi.org](<https://doi.org/10.1016/j.wasman.2025.115175>), academic_paper, 2025-10-09)
- "Technically, NIR sorting systems encounter difficulties with multilayer films, black plastics, moist or stacked materials, and rapid conveyor speeds, while labels obstruct detection and current systems cannot distinguish between food and non-food products (CEFLEX, 2025; Hahladakis et al. 2018; Horodytska et al. 2018; Neubauer et al. 2021; Ragaert et al. 2017; Schmidt et al. 2022; Strangl 2021; Wotruba and Feil 2022)." ([link.springer.com](<https://link.springer.com/article/10.1007/s42824-026-00266-0>), academic_paper, 2026-09-16)
- "Despite the advancements, challenges remain in sorting certain types of plastics, such as films, dark plastics, and process of polymers with different chemical polarities [98, 99] ." ([researchgate.net](<https://www.researchgate.net/publication/394872305_A_review_of_the_pathways_limitations_and_perspectives_of_plastic_waste_recycling>), academic_paper, 2025-08-22)
- "Although some recycling facilities have begun implementing hyperspectral imaging for plastic classification, most still rely on older, less accurate technologies such as near‑infrared sensors and RGB cameras. These systems are used during the sorting stage, after plastic loads have been screened for metal or other non‑plastic contaminants." ([research.wsu.edu](<https://research.wsu.edu/news/wsu-researchers-test-ai-driven-spectral-imaging-for-identifying-recyclable-plastics>), academic_paper, 2026-04-09)
- "In this context, NIR spectroscopy encounters practical limitations associated with black plastics due to carbon black absorption and the distinction between food-grade and non-food-grade packaging [14]." ([mdpi.com](<https://www.mdpi.com/2227-9717/14/7/1144>), academic_paper, 2026-03-09)

### 8. E-plastics recyclers cannot optically sort shredded black electronics plastics by polymer (`cl0058`)

E-plastics recyclers must run multiple specialized separation steps, such as sink-float and electrostatic separation, to sort shredded electronics plastics by polymer and produce consistent resin, because optical sorters cannot detect black plastic.

- Actor: E-plastics recyclers
- Process: Sorting of shredded electronics plastics by polymer
- Cost: Expensive specialized processing; equipment investment of $20 million at one company
- Value-chain stage: recycling
- Affected actors: Buyers of recycled e-plastics resin

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): $20 million invested in equipment to process and compound e-plastics

> "Brandon Shaw, president of Plastic Recycling Inc. (PRI), said his company has invested $20 million in equipment to process and compound e-plastics, creating “probably one of the best labs in the US.”" (resource-recycling.com)

Existing solutions (gap: partial):

- [TOMRA AUTOSORT BLACK / GAINnext](<https://veriprajna.com/solutions/materials-recovery-ai>) (product): Sold only as a bundled line at EUR 450-650K with closed software that cannot be retrofitted onto existing non-TOMRA hardware, a high cost for many e-plastics recyclers.
- [STEINERT UniSort BlackEye](<https://steinertglobal.com/sorting-systems/sensor-sorting/nir-sorting-systems/unisort-blackeye/>) (product): Limited to a 10-40 mm fraction at about 1 t/h as a finishing sorter, so it does not replace the primary separation steps for all shredded e-plastics.
- [Sesotec VARISORT+ with MWIR sensors](<https://unser-handel.de/handel/handelsbranchen/schwarzes-plastik-sieht-schick-aus-und-scheitert-oft-an-der-sortieranlage/>) (product): Targets larger black parts before the flake stage; the notes show no evidence on purity for shredded electronics plastics or on whether it removes the need for sink-float and electrostatic steps.
- [Specim FX50 MWIR imaging](<https://resource-recycling.com/plastics/2024/10/23/black-plastics-are-hard-to-sort-newer-tech-may-help/>) (product): It is a camera component that needs integration into a sorting line, and the notes show no e-plastics-specific adoption.
- [Picvisa MWIR hyperspectral imaging sorting](<https://recyclinginternational.com/technology/technology-news/breaking-the-black-plastics-barrier-picvisas-advances-in-ai-driven-detection-and-sorting/63934/>) (startup): Results come from development-phase tests, and industrial throughput and scaling challenges are still being addressed.
- [BlackEye hyperspectral sensor (Inventech / Headwall)](<https://www.inventech.nl/en/real-time-contactless-sorting-of-plastics-for-recycling-with-hyperspectral-imaging>) (product): Only a vendor claim with no stated limits, and nothing shows industrial e-plastics deployment or polymer-grade purity.
- [BlackIndustry SWIR 1.7 camera series (HAIP Solutions)](<https://ieee-whispers.com/program/papers/WHISPERS_2026_paper__35.pdf>) (product): Only preliminary industrial evaluations, and it classifies only some black grades of PE, PP, PS/ABS, PC and PA.
- [Veriprajna MWIR Black Plastic Recovery Module](<https://veriprajna.com/solutions/materials-recovery-ai>) (startup): Field accuracy is only about 88-93%, cooler life requires maintenance, and there is no installed base or field service organization.

Independent sources (6), one excerpt each:

- "And while optical sorters can separate plastic items by polymer, they do not work well on black items – common to electronics." ([resource-recycling.com](<https://resource-recycling.com/e-scrap/2026/09/30/domestic-e-plastics-recovery-picks-up-pace/>), industry_press, 2026-09-30, 2 more pages)
- "A key obstacle is the detection of dark-coloured plastics. The near-infrared spectroscopy (NIRS) typically used has so far reached its limits with carbon black-coloured materials, as carbon black absorbs NIR radiation almost completely, meaning that the characteristic reflection spectra are not available for classification." ([ikk.uni-hannover.de](<https://www.ikk.uni-hannover.de/en/research/current-research/research-projects/projects/hypresort-use-of-fused-hyperspectral-cameras-for-the-recycling-of-sorted-weee-materials>), academic_paper, no date)
- "The problem is that mixed plastics cannot be recycled well. These materials need to be sorted before being finally melted and manufactured into new material" ([vttresearch.com](<https://www.vttresearch.com/en/news-and-ideas/applying-sensors-and-hyperspectral-imaging-sorting-plastics>), government_report, no date)
- "Black plastics have long been one of the most persistent challenges in mechanical recycling. Widely used in packaging, electronics housings and automotive components, they are often invisible to conventional optical sorting technologies." ([recyclinginternational.com](<https://recyclinginternational.com/technology/technology-news/breaking-the-black-plastics-barrier-picvisas-advances-in-ai-driven-detection-and-sorting/63934/>), industry_press, 2026-04-25)
- "Der Grund liegt häufig im Ruß, der in schwarzen Kunststoffen das Nahinfrarotlicht absorbiert. Herkömmliche optische Sortiersysteme erhalten dadurch keine verwertbaren Rückstrahlungen und können die Materialien kaum unterscheiden." ([unser-handel.de](<https://unser-handel.de/handel/handelsbranchen/schwarzes-plastik-sieht-schick-aus-und-scheitert-oft-an-der-sortieranlage/>), industry_press, 2026-11-04)
- "Currently, the recycling rate for black plastic is very low because traditional sorting technologies used in recycling facilities to sort plastics cannot "see" the black color." ([vision-systems.com](<https://www.vision-systems.com/cameras-accessories/non-visible/article/55265292/using-mwir-hyperspectral-imaging-to-battle-black-plastic-pollution>), industry_press, 2025-02-04)

### 9. Enzymatic PET recyclers face high enzyme costs scaling to industrial bioreactors (`cl0078`)

Developers of enzymatic PET recycling face high enzyme production costs and added operating expenses when scaling depolymerization from pilot to industrial bioreactors, which limits scalability.

- Actor: developers of enzymatic plastic recycling
- Process: enzyme production and scaling enzymatic depolymerization from pilot to industrial bioreactors
- Cost: enzyme costs of $100–500 per kg and 20–30% higher operating expenses
- Value-chain stage: recycling
- Why now: Enzymatic PET recycling is moving from pilots to industrial plants. A 2025 source reports a 50,000 t/yr Carbios plant under construction, and industry press targets 50,000 t/yr enzymatic capacity by 2027. That shift makes enzyme production cost at scale a near-term barrier.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): enzyme costs ($100–500 per kg)

> "Challenges: enzyme costs ($100–500 per kg) and specificity for additives, but AI-driven evolution (e.g., AlphaFold predictions) promises 2–5 x improvements by 2030." (pubs.rsc.org)

Existing solutions (gap: partial):

- [Carbios and Novozymes exclusive enzyme supply partnership](<https://www.carbios.com/newsroom/en/carbios-and-novozymes-strengthen-collaboration-with-long-term-exclusive-strategic-partnership-to-secure-worldwide-leadership-in-biorecycling-of-pet/>) (product): An exclusive supply deal tied to Carbios and its licensees, claimed only on a vendor page; it does not lower enzyme cost for other developers, and other sources say activity and pretreatment still limit cost-effectiveness.
- [Carbios enzymatic PET depolymerization](<https://pmc.ncbi.nlm.nih.gov/articles/PMC11148140/>) (product): Improved enzyme activity and removal of pretreatment steps are still needed for cost-effective depolymerization at larger commercial scale.
- [Birch Biosciences engineered PETase enzyme](<https://carpetrecovery.org/wp-content/uploads/2026/06/Johan-Kers-Birch_Biosciences_CARE_presentation_2026_vF.pdf>) (startup): Proven only in a 50 L reactor, with 5,000 L scale-up still anticipated, so industrial-scale cost is unproven.
- [PHL7 enzyme by ESTER Biotech](<https://www.goodnewsnetwork.org/plastic-recycling-enzyme-discovered-in-compost-heap-close-to-commercialization-through-german-startup/>) (startup): Low enzyme dose, but only at bathtub-sized pilot scale and not yet industrial.
- [Optimized extracellular E. coli fermentation process for PHL7 and PHL7mut3](<https://pmc.ncbi.nlm.nih.gov/articles/PMC11465579/>) (research): Shown only in benchtop bioreactors up to 2 L, with no industrial-scale performance or cost data; unpurified supernatant needs higher enzyme loadings.
- [ENZYCLE two-step continuous culture process with protein-engineered enzymes](<https://cordis.europa.eu/article/id/454262-innovative-enzyme-technology-leads-the-fight-against-plastic-waste>) (research): A research project whose scaling of the laboratory process to industrial levels remains a stated challenge.
- [Cyclezyme and RISE Processum enzyme scale-up project](<https://news.cision.com/se/cyclezyme-ab/r/cyclezyme-och-rise-tar-nasta-steg-mot-industriell-enzymproduktion,c4428014>) (research): Still evaluating scalable fermentation and purification, with no demonstrated industrial cost reduction.
- [Solid-state fermentation using agricultural byproducts](<https://www.plasticsengineering.org/2025/05/enzymatic-polymer-degradation-how-does-it-work-008609/>) (research): Described only as an emerging method that could reduce costs, with no deployment.

To verify (named by the model, not found on a page): Samsara Eco, Protein Evolution, Epoch Biodesign, Novonesis

Independent sources (12, 6 counted (the limit on academic papers applies)), one excerpt each:

- "Challenges: enzyme costs ($100–500 per kg) and specificity for additives, but AI-driven evolution (e.g., AlphaFold predictions) promises 2–5 x improvements by 2030." ([pubs.rsc.org](<https://pubs.rsc.org/ra/article/15/48/40541/908544/Advanced-technologies-for-plastic-waste-recycling>), industry_press, 2025-10-20)
- "However, challenges remain in producing sufficient amounts of highly active PET-degrading enzymes without costly downstream processes." ([link.springer.com](<https://link.springer.com/article/10.1186/s12934-024-02551-6>), academic_paper, 2024-10-10, 1 more page)
- "Industrial-scale enzymatic degradation requires the production of large amounts of functional enzymes, which are laboriously purified from microbial cultures grown in fed-batch or continuous fermenters (Xu et al. 2023)." ([link.springer.com](<https://link.springer.com/article/10.1007/s11157-024-09688-1>), academic_paper, 2024-05-14)
- "The challenge has been cost: industrial enzyme production tends to be expensive." ([sbir.org](<https://sbir.org/awards/usda-2023-00875-1>), company_report, no date)
- "One major barrier is the cost of enzyme production. Current biotechnological systems, such as recombinant Escherichia coli, yield PETase at a significantly higher cost than chemical catalysts, with recombinant enzyme production costs often reaching several dollars per gram due to complex fermentation and purification processes" ([link.springer.com](<https://link.springer.com/article/10.1007/s11157-025-09737-3>), academic_paper, 2025-07-28)
- "While efforts have demonstrated the ability to fully depolymerize PET back to original monomers and repolymerize them back into virgin plastic, other polymer chemical structures are not amenable to such a cycle." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC11148140/>), academic_paper, 2024-06-03)
- "Enzyme production at a large scale does not seem to be a cost driver—at least not for the PET-recycling process developed by Carbios—as an indus trial plant at the 50,000 MT yr −1 scale is currently under construction with Novozymes (now named Novonesis) as the enzyme supplier." ([doi.org](<https://doi.org/10.1038/s44286-024-00171-w>), academic_paper, 2025-02-17)
- "Most critically, enzyme production costs remain high. However, emerging solid-state fermentation methods using agricultural byproducts could reduce costs by up to tenfold." ([plasticsengineering.org](<https://www.plasticsengineering.org/2025/05/enzymatic-polymer-degradation-how-does-it-work-008609/>), industry_press, 2025-05-02)
- "Currently, recycling technologies face five main challenges" ([mdpi.com](<https://www.mdpi.com/2079-9276/14/11/176>), academic_paper, 2025-10-21)
- "it is evident that enzymatic recycling processes must significantly reduce costs to compete effectively with established market prices." ([pubs.rsc.org](<https://pubs.rsc.org/sc/article/16/16/6573/909802/Biocatalytic-recycling-of-plastics-facts-and>), academic_paper, 2025-03-31)
- "Two major factors constrain the economic viability of industrial-scale enzymatic PET recycling. The first is the necessity for extensive pretreatment of PET waste, including extrusion and micronization [32]." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC11509169/>), academic_paper, 2024-09-26)
- "One of the main obstacles was scaling the enzyme production process to an industrial level while keeping costs in check. By adopting a two-step continuous culture process and enhancing enzyme stability through protein engineering, the project successfully made large-scale enzyme production industrially viable." ([cordis.europa.eu](<https://cordis.europa.eu/article/id/454262-innovative-enzyme-technology-leads-the-fight-against-plastic-waste>), government_report, 2024-11-01)

### 10. Mechanical recyclers cannot separate multilayer flexible films into quality recyclate (`cl0002`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

Mechanical recyclers cannot cleanly separate or reprocess multilayer flexible films made of incompatible polymers, so the recycled output is inferior in quality and often ends up in landfill or incineration.

- Actor: Mechanical recyclers of multilayer flexible packaging films
- Process: Mechanical recycling and separation of multilayer film packaging waste
- Cost: Service fee of typically 150 Euro/ton and inferior recycled product quality; films diverted to landfill or incineration
- Value-chain stage: recycling
- Affected actors: Sorting plants that classify multilayer films as mixed plastic waste, Food packaging producers using multilayer barrier films
- Why now: New water-based delamination technology is moving from prototype to industry, with an EU-backed project targeting 19 industrial ReMLP plants by 2029.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): service fee of typically 150 Euro/ton

> "So, the Mix-recycling facilities demand a fairly high “service fee” of typically 150 Euro/ton to deal with the material and to convert it into pallets, garden fence posts, jetty’s, etc." (cambridge.org)

Existing solutions (gap: partial):

- [saperatec separation process for composite flexible packaging waste](<https://saperatec.de/en/plant-service/>) (startup): Runs as an industrial pilot with one planned facility, and each new composite needs its own feasibility study, so it is not yet a broadly available service for recyclers.
- [Fych Technologies ReMLP water-based delamination](<https://cordis.europa.eu/project/id/101188563>) (startup): Still a 100 kg/day prototype being scaled to industrial capacity, and its recycled output still needs food-contact approval.
- [Perpetuity (Evertis)](<https://www.evertis.com/news/perpetuity-making-closed-loop-systems-for-multilayer-pet-material-a-reality>) (product): Covers only multilayer PET materials rather than flexible films of other incompatible polymers, and its claims come only from vendor marketing.
- [CreaSolv Process (Lober pilot plant, LÖMI, Fraunhofer IVV)](<https://www.creasolv.de/en/plants-projects/circular-packaging.html>) (research): At TRL 5-6, its pilot plant was dismantled, and it is economic only from about 8,000 t/yr after further scale-up.
- [MultiCycle industrial recycling pilot plant](<https://multicycle-project.eu/>) (research): Still a pilot demonstration whose industrial readiness and techno-economics are pending.
- [CIMPA value chain (NIR and CurvCode sorting, mechanical and physical dissolution recycling, VAREX process)](<https://cordis.europa.eu/project/id/101003864/reporting>) (research): Needs scale-up and industrial partners, uses TRL5 equipment, and some waste families remain hard to return to food contact.
- [PA/PE compatibilization framework (REDOL WP4)](<https://www.redolproject.eu/wp-content/uploads/2025/12/REDOL_D6.1_New-value-chains-configuration-implemented_CIRCE.pdf>) (research): A research approach limited to PA/PE multilayers and not shown at commercial scale.
- [Green solvent and surfactant-assisted delamination (REDOL)](<https://www.redolproject.eu/wp-content/uploads/2025/12/REDOL_D6.1_New-value-chains-configuration-implemented_CIRCE.pdf>) (research): A research process limited to removing aluminium from metallized films and not shown at industrial scale.

To verify (named by the model, not found on a page): APK Newcycling, Dow RETAIN polymer modifiers, Mura Technology HydroPRS

Independent sources (7, 5 counted (the limit on academic papers applies)), one excerpt each:

- "some polymers and applications, such as multi-layer plastics or lightweight films, are inherently difficult or impossible to recycle currently, with existing technologies." ([oecd.org](<https://www.oecd.org/en/publications/regional-plastics-outlook-for-southeast-and-east-asia_5a8ff43c-en/full-report/a-roadmap-for-turning-ambition-into-action_d8dfc961.html>), government_report, 2025-07-30)
- "However, mechanical recycling faces substantial challenges, particularly due to the diverse range of plastic products and additives, as well as the complexity of multilayer film packaging." ([doi.org](<https://doi.org/10.1016/j.jece.2026.121559>), academic_paper, 2026-02-01, 1 more page)
- "Finally, the complex multilayer structure poses serious challenges for recycling. Because multilayer films typically consist of different polymers that are chemically incompatible, separating them for recycling is technically difficult and often economically unfeasible. Therefore, many multilayer films are classified as non-recyclable and end up in landfills or incineration facilities [22, 122]." ([mdpi.com](<https://www.mdpi.com/2073-4360/17/24/3314>), academic_paper, 2025-10-20, 1 more page)
- "So, the Mix-recycling facilities demand a fairly high “service fee” of typically 150 Euro/ton to deal with the material and to convert it into pallets, garden fence posts, jetty’s, etc." ([cambridge.org](<https://www.cambridge.org/core/journals/cambridge-prisms-plastics/article/plastic-circularity-challenges-opportunities-and-future-pathways/06F3DA112B640B0790871173D23F29E4>), academic_paper, 2025-10-28)
- "These polymers are frequently incompatible when melt blended by mechanical recycling, and the physical separation of discrete layers remains functionally impractical." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC12886869/>), academic_paper, 2026-02-03)
- "Conventional mechanical recycling systems are unable to efficiently separate the different layers, since these structures are permanently laminated and the polymers involved are typically immiscible. As a result, MMPP entering sorting plants is usually classified as mixed plastic waste and directed either to low-grade downcycling routes or to waste-to-energy recovery due to their pellets with poor mechanical, optical, and thermal properties." ([redolproject.eu](<https://www.redolproject.eu/wp-content/uploads/2025/12/REDOL_D6.1_New-value-chains-configuration-implemented_CIRCE.pdf>), company_report, no date)
- "Thanks to its different layers, that provide unique functionalities including barrier properties, multilayer plastic is widely used to keep food items fresh. However, separating these multiple layers for recycling is quite challenging and most single-use packaging products made with them end up at illegal dump sites." ([cordis.europa.eu](<https://cordis.europa.eu/project/id/101188563>), government_report, 2025-01-07, 1 more page)

### 11. Injection molding plants scrap parts because molding defects are detected too late (`cl0043`)

Mixed cluster: the statements behind this card may describe more than one problem. Review before use.

Injection molding plants lose material, press time, labor and revenue on scrapped parts because molding defects such as flash, sink marks, warpage, short shots and burn marks are not diagnosed or detected quickly during production and inspection.

- Actor: Injection molding plants
- Process: Injection molding production, defect diagnosis and quality inspection of molded parts
- Cost: 5% scrap on a 100,000-part run means 5,000 wasted parts, plus lost machine time, energy and rework labor
- Value-chain stage: conversion (molding, extrusion, film)
- Why now: A 2026 industry report says injection molders must maintain quality control amid a skilled labor shortage, which makes slow manual defect diagnosis and inspection harder to sustain.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): annual scrap costs ranged from roughly EUR 5000 to 1.5 million, with scrap rates from under 1 to 30 %

> "Reported annual scrap costs ranged from roughly EUR 5000 to 1.5 million, with scrap rates from under 1 to 30 % (Fig. 3)." (en.kunststoffe.de)

Existing solutions (gap: partial):

- [Krevera AI vision system](<https://www.plasticsmachinerymanufacturing.com/injection-molding/article/55413461/kreveras-ai-vision-system-enables-autonomous-injection-molding-quality-control>) (startup): No limit is stated, but this startup system covers visible surface defects and has no stated reach to warpage or adoption at scale.
- [Cognex AI-powered vision inspection (In-Sight 3900)](<https://www.plasticstoday.com/injection-molding/ai-powered-vision-systems-transform-plastics-quality-control>) (product): It detects defects but does not diagnose their process cause or correct the machine, and the same article says traditional vision needs frequent recalibration and suffers false flags.
- [Sentinel Vision 3D LaserScan system with Zebra AltiZ sensors](<https://www.zebra.com/us/en/resource-library/success-stories/sentinel-vision-transforms-plastic-injection-molding-inspection-with-zebra-technologies-and-clearview.html>) (product): It detects defects after ejection but does not diagnose or prevent them, and the claim rests only on vendor marketing.
- [MinebeaMitsumi integrated mold sensing system](<https://product.minebeamitsumi.com/en/promotion/mold_press/index.html>) (product): It needs sensors in each cavity of multi-cavity molds, and it targets pressure-linked defects such as short shots and sink marks rather than flash, burns or warpage.
- [In-mold cavity pressure sensors with real-time process monitoring](<https://rjginc.com/top-5-injection-molding-quality-issues-and-what-theyre-really-costing-you/>) (product): It mainly verifies cavity fill and catches short shots, leaving cosmetic defects and warpage largely undetected.
- [APCplus (KraussMaffei)](<https://en.kunststoffe.de/a/specialistarticle/how-the-plastics-industry-can-finally-ta-8140397>) (product): It addresses only shot-weight consistency, leaves streaking and warpage unaddressed, and has not reached a meaningful share of molders.
- [Hopper (plus10)](<https://en.kunststoffe.de/a/specialistarticle/how-the-plastics-industry-can-finally-ta-8140397>) (startup): It gives recommendations from process signals but does not inspect parts, and no adoption scale is stated.
- [SORSYS RT-306 automated vision inspection system](<https://sorsys.ca/en/Article/Common-injection-molding-defects>) (product): Its detection depends on defect depth, location, part color and surface finish, and it sorts parts without diagnosing the root cause.

To verify (named by the model, not found on a page): Kistler ComoNeo, Priamus FILLCONTROL, ENGEL iQ weight control, Autodesk Moldflow, Keyence CV-X vision systems

Independent sources (5), one excerpt each:

- ""We focus on three problems: scrap, labor, and machine uptime. Those are really the three killers to our clients. For our typical client, we can reduce their scrap by about 70% to 90%. We can reduce their direct labor by roughly 80% because of automation improvements. These numbers come from directly from the finance teams of our clients."" ([plasticstoday.com](<https://www.plasticstoday.com/injection-molding/ai-powered-vision-systems-transform-plastics-quality-control>), industry_press, 2026-08-17, 1 more page)
- "Krevera officials identified several major problems facing injection molders that its technology could address: reducing scrap, maintaining quality control amid a skilled labor shortage, increasing machine uptime, and creating a fully autonomous work cell." ([plasticsmachinerymanufacturing.com](<https://www.plasticsmachinerymanufacturing.com/injection-molding/article/55413461/kreveras-ai-vision-system-enables-autonomous-injection-molding-quality-control>), industry_press, 2026-11-09)
- "Plastic injection molding is a widely used manufacturing process for producing plastic components. However, achieving optimal process stability and part quality remains a persistent challenge due to limited real-time feedback during production." ([mdpi.com](<https://www.mdpi.com/2227-9717/13/9/3010>), academic_paper, 2025-09-21)
- "Shrinkage and warpage of molded parts that often occur in injection molding can be attributed to part geometry, material properties and processing parameter settings." ([pmc.ncbi.nlm.nih.gov](<https://pmc.ncbi.nlm.nih.gov/articles/PMC7464357/>), academic_paper, 2020-08-12)
- "Reported annual scrap costs ranged from roughly EUR 5000 to 1.5 million, with scrap rates from under 1 to 30 % (Fig. 3)." ([en.kunststoffe.de](<https://en.kunststoffe.de/a/specialistarticle/how-the-plastics-industry-can-finally-ta-8140397>), industry_press, 2026-10-02)

### 12. Mixed polyolefin recyclers cannot afford compatibilizers at viable loadings (`cl0076`)

Recyclers of mixed postconsumer polyolefin plastics cannot afford expensive compatibilizers at useful loadings, because the cheap mixed feedstock cannot absorb compatibilizer costs and the feedstock lacks single-grade resins that would allow simpler, matched compatibilizer selection.

- Actor: Recyclers handling mixed postconsumer plastics
- Process: Compatibilization of recycled mixed plastic blends
- Cost: Expensive compatibilizers (about 10 $/kg) require very low loadings (<1 wt %) to remain economically viable
- Value-chain stage: recycling
- Affected actors: producers of blends from recycled polymers

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): expensive compatibilizers (~10 $/kg) mandate enhanced performance at very low loadings (<1 wt %)

> "When additives are low cost (e.g., ∼2 $/kg), more significant amounts can be tolerated under more scenarios; however, expensive compatibilizers (e.g., ∼10 $/kg) mandate enhanced performance at very low compatibilizer loadings (e.g., <1 wt %)." (pubs.acs.org)

Existing solutions (gap: partial):

- [Granula compatibilizer masterbatch](<https://www.granula.eu/en/products/compatibilizer-masterbatch-polyolefin-recyclates>) (product): It needs about 2-3 % loading and per-stream dosing trials, well above the <1 wt % that expensive compatibilizers need to stay viable, and only vendor marketing supports it.
- [Olefin block copolymer INFUSE (Dow)](<https://pubs.acs.org/chreay/article/124/16/9609/154643/Advances-in-Nonreactive-Polymer-Compatibilizers>) (product): It needed more than 8 wt % to compatibilize HDPE/iPP recyclate, which the paper calls the costly route, so it does not fit cheap mixed feedstock economics.
- [Intermix Performance Materials multi-block copolymer (MBCP) additive](<https://www.inknowvation.com/sbir/companies/intermix-performance-materials-inc>) (startup): It claims compatibilization at 0.5 % loading, but no cost is stated, only vendor marketing supports the claim, and the related government project shows it is still scaling to pilot volumes.
- [Intermix Performance Materials tapered block copolymer (TPB) compatibilizer](<https://pamspublic.science.energy.gov/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?PRoleId=10&rtc=24&rv=4ec6bc41-4b79-4ca4-bf4f-37ae804b95ca>) (research): It is still in development, with commercial feasibility and multi-kilogram scale-up not yet established, and it was shown at 2 wt % rather than below 1 wt %.
- [RockyTech RevLink-202 and RevLink-M202 polyolefin compatibilizers](<https://www.sbir.gov/awards/214154>) (startup): These are still MVPs in customer testing, with no production-ready formulation and no stated cost or loading level.
- [Multiblock PP-PE copolymers (Eagan et al. / Xu et al.)](<https://pubs.acs.org/chreay/article/124/16/9609/154643/Advances-in-Nonreactive-Polymer-Compatibilizers>) (research): They work at about 1 wt %, but synthesis with stoichiometric living catalysts makes them too costly for economic viability.
- [Cornell organic alkyl peroxide-derived graft copolymer compatibilizer](<https://phys.org/news/2025-05-happy-peroxide-incompatible-polymers-recycling.html>) (research): It is low-cost in principle but made only at gram scale, with kilogram-scale production still unproven.

To verify (named by the model, not found on a page): ExxonMobil Vistamaxx performance polymers, Dow RETAIN polymer modifiers, BYK SCONA compatibilizers

Independent sources (5), one excerpt each:

- "However, mixed plastics, which would benefit most significantly from compatibilizer technology, are almost always cheaper than virgin feedstocks." ([pubs.acs.org](<https://pubs.acs.org/chreay/article/124/16/9609/154643/Advances-in-Nonreactive-Polymer-Compatibilizers>), academic_paper, 2024-08-28)
- "existing compatibilizers require high additive loadings (5-10 wt%), resulting in plasticization, which deteriorates the physical properties of produced blends and effectively relegates them to limited or downcycling purposes." ([pamspublic.science.energy.gov](<https://pamspublic.science.energy.gov/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?PRoleId=10&rtc=24&rv=4ec6bc41-4b79-4ca4-bf4f-37ae804b95ca>), government_report, no date)
- "PE and PP are immiscible and their simple blends have poor mechanical properties. How the problem being addressed: To improve the quality of post-consumer or post-industrial recycled polyolefin blends (mainly PE and PP) for their reuse" ([sbir.gov](<https://www.sbir.gov/awards/196954>), company_report, no date)
- "Recycled plastics are often mechanically weaker than virgin polymers. The producers of blends from recycled polymers must add agents for slowing down accelerated thermal and thermo-oxidative degradation during processing" ([revmaterialeplastice.ro](<https://www.revmaterialeplastice.ro/articles/12747>), academic_paper, 2025-11-10)
- "Because they have similar densities and physical properties, the polymers are difficult—and expensive—to separate when mechanically recycled together. What results is a weak, degraded material that really isn't good for anything." ([phys.org](<https://phys.org/news/2025-05-happy-peroxide-incompatible-polymers-recycling.html>), industry_press, 2025-05-20)

### 13. PFAS manufacturers and importers face costly TSCA 8(a)(7) retrospective reporting burden (`cl0125`)

Manufacturers and importers of PFAS face a nearly billion-dollar compliance burden to meet the one-time TSCA section 8(a)(7) PFAS reporting and recordkeeping requirement.

- Actor: Manufacturers and importers of PFAS
- Process: Reporting PFAS data to EPA under TSCA section 8(a)(7)
- Cost: Nearly $1 billion in implementation and compliance costs
- Value-chain stage: other
- Affected actors: Suppliers asked to provide historical PFAS data, Small businesses importing or using PFAS
- Why now: The October 11, 2023 TSCA section 8(a)(7) final rule requires retrospective PFAS data back to 2011. In November 2025 EPA proposed amendments projecting $786–843 million in savings, yet 6–12% of the costs have already accrued and the scope of the obligation remains contested into 2026.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): 11.6 million hours, or approximately $800 million, to gather the information needed for compliance

> "The final rule estimated that it will actually cost the industry 11.6 million hours, or approximately $800 million, to gather the information needed for compliance." (manufacturingdive.com)

Existing solutions (gap: partial):

- [CompliChem](<https://complichem.com/>) (startup): Automates PFAS detection from SDSs, invoices and BOMs into prefilled submission packs, but it depends on what supplier documents disclose and does not address trace-level retrospective data back to 2011 that documents do not contain; this is a vendor claim only.
- [Source Intelligence TSCA solution](<https://www.sourceintelligence.com/solution/tsca>) (startup): Streamlines supplier data collection and validation, but the underlying burden of gathering historical PFAS data from suppliers remains; it is a vendor claim with no stated limit or proven cost reduction.
- [Assent Supply Chain Sustainability Platform (PFAS solution)](<https://www.assent.com/newsroom/assent-launches-end-to-end-solution-to-mitigate-pfas-risks-across-supply-chains/>) (product): Aggregates supplier PFAS data for TSCA alignment, but it relies on supplier responsiveness and does not remove the cost of retrospective, trace-level data gathering, especially for small businesses.
- [Gradient PFAS Reporting services](<https://gradientcorp.com/services/pfas-reporting/>) (product): Consulting-style end-to-end support that shifts the labor rather than eliminating it, and it is likely too costly for small manufacturers and importers.

To verify (named by the model, not found on a page): Sphera Product Stewardship, 3E (Verisk 3E), UL Solutions WERCS, iPoint Systems, Enhesa

Independent sources (5), one excerpt each:

- "The rule exemplifies regulatory overreach by imposing a nearly billion-dollar compliance burden on industry without establishing any clear framework for utilizing the collected data or demonstrating how it advances environmental protection goals." ([epa.gov](<https://www.epa.gov/newsreleases/epa-proposes-changes-make-pfas-reporting-requirements-more-practical-and-0>), government_report, 2025-11-10)
- "ILMA argued that the removal of the de minimis exemption departs from established TSCA practice and imposes disproportionate costs on small businesses by requiring nearly impossible, trace-level retrospective data gathering on PFAS dating back to 2011." ([ilma.org](<https://ilma.org/ilma-seeks-burden-reduction-for-tsca-pfas-reporting/>), trade_association, 2026-04-15)
- "Total estimated cost: $281 million (per year) and $266.7 million (per year) using a 3 percent and 7 percent discount rate, respectively, which includes $0 annualized capital or operation & maintenance costs." ([federalregister.gov](<https://www.federalregister.gov/documents/2026/11/13/2026-23125/agency-information-collection-activities-submission-to-the-office-of-management-and-budget-for>), government_report, 2026-11-13, 1 more page)
- "The final rule estimated that it will actually cost the industry 11.6 million hours, or approximately $800 million, to gather the information needed for compliance." ([manufacturingdive.com](<https://www.manufacturingdive.com/news/how-epas-tsca-pfas-forever-chemicals-record-keeping-reporting-rule-impacts-manufacturers/702314/>), industry_press, 2023-12-15)
- "The U.S. Environmental Protection Agency (EPA) has released a pre-publication edition of its much-anticipated proposal to amend the Toxic Substances Control Act (TSCA) reporting and recordkeeping regulation for per- and polyfluoroalkyl substances (PFAS). The term PFAS, as defined in the current rule, could include potentially thousands of individual chemical substances." ([legal500.com](<https://www.legal500.com/intelligence/united-states/environment/epa-proposes-significant-amendments-to-pfas-reporting-rule>), industry_press, 2025-11-17)

### 14. WM Florida MRF struggles with 40% inbound contamination and soaked material (`cl0171`)

WM's Fort Lauderdale-Miami MRF faced very high inbound contamination of up to 40 percent and wet material for half the year, which complicated sorting and processing.

- Actor: WM (southern tier recycling operations, Florida)
- Process: Inbound material processing at a new MRF in a wet, high-contamination market
- Cost: Operational difficulty from high contamination and soaked material
- Value-chain stage: collection and sorting
- Affected actors: Reclaimers receiving MRF bales, Cities and towns charged rejected-load fees, Households and haulers facing contamination penalties
- Why now: Industry press in November 2026 reports that waste haulers are increasingly adding contamination penalties that can exceed $100 per ton when entire loads are redirected to landfill. This raises the cost of contaminated inbound material.

Score 0.85: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 0.50 (gap)`

Cost signal (quantified): inbound contamination up to 40 percent; material soaking wet half the year

> "“It rains half the year, so material’s soaking wet half the year,” said Jim Marcinko, southern tier recycling director at WM. “The other part is high contamination rates. Some of the inbound contamination is 40 percent. And it’s a very transient population.”" (recyclingtoday.com)

Existing solutions (gap: partial):

- [AMP ONE with AMP AI neural network sensors](<https://ampsortation.com/technologies>) (product): The claim that it sorts through high contamination comes only from vendor marketing, and the notes say nothing about wet, soaked material.
- [Tagging contaminated curbside bins with education](<https://cechouston.org/2026/06/30/the-city-of-houston-is-working-on-its-recycling-problems-but-individual-houstonians-need-to-do-their-part-by-recycling-right/>) (research): It was tested only briefly in a limited area, cut contamination only from 42% to 36%, and does not address wet material.

To verify (named by the model, not found on a page): Bulk Handling Systems Max-AI, Machinex SamurAI, TOMRA AUTOSORT, Greyparrot, ZenRobotics, Recycleye

Independent sources (5), one excerpt each:

- "“It rains half the year, so material’s soaking wet half the year,” said Jim Marcinko, southern tier recycling director at WM. “The other part is high contamination rates. Some of the inbound contamination is 40 percent. And it’s a very transient population.”" ([recyclingtoday.com](<https://www.recyclingtoday.com/news/2026-mrf-operations-forum-transforming-facilities/>), industry_press, 2026-11-10)
- "MRFs and reclaimers have reported that films are difficult to sort and are generally dirty, with high contamination rates. Film sorting challenges can occur due to technology limitations at MRFs, coupled with an insufficient supply of films." ([par.nsf.gov](<https://par.nsf.gov/servlets/purl/10337691>), academic_paper, no date)
- "RIRRC’s Materials Recycling Facility (MRF) doesn’t have a dryer, like some other facilities, to wick the moisture out of a wet load to prevent the materials from clogging the machines. So even if it is otherwise clear, wet loads could be rejected." ([ecori.org](<https://ecori.org/mother-nature-has-say-in-whether-some-recycling-makes-it-to-central-landfill/>), industry_press, 2025-11-13)
- "The contamination rate of Houston’s recyclables is also an unacceptably high 42%. The costs of this contamination are huge and resulted in the recent appearance of the operations manager and the VP of engineering and post collection from FCC Environmental Services" ([cechouston.org](<https://cechouston.org/2026/06/30/the-city-of-houston-is-working-on-its-recycling-problems-but-individual-houstonians-need-to-do-their-part-by-recycling-right/>), ngo_report, 2026-06-30)
- "Waste haulers are increasingly tacking on contamination penalties that can exceed $100 per ton when entire loads have to be redirected to landfills." ([fox29.com](<https://www.fox29.com/news/why-your-recycling-is-likely-ending-up-landfill-costing-local-communities-thousands-fines>), industry_press, 2026-11-11)

### 15. Packaging converters lack recycled polymer feedstock to meet PPWR recycled-content targets (`cl0029`)

Plastic packaging manufacturers and converters face insufficient supply of recycled polymer feedstock to meet PPWR minimum recycled-content targets for 2030 and 2040, because EU recycling input capacity must roughly triple by 2030 and they need consistent, quality-assured feedstock with reliable recycled-content evidence.

- Actor: Packaging manufacturers and converters subject to PPWR recycled content mandates
- Process: Sourcing post-consumer recycled content for plastic packaging
- Cost: Difficulty meeting 2030 recycled content targets of 10-35%; risk of failing recycled-content requirements
- Value-chain stage: conversion (molding, extrusion, film)
- Affected actors: Mechanical recyclers, Advanced (pyrolysis) recyclers
- Why now: The PPWR sets minimum recycled-content targets of 10-35% for plastic packaging by 2030, with further targets for 2040. CEFLEX estimates that EU recycling input capacity must triple to meet 2030 demand.

Score 0.84: `0.40 * 0.60 (sources) + 0.30 * 1.00 (cost) + 0.30 * 1.00 (gap)`

Cost signal (quantified): EU recycling input capacity must triple to meet 2030 demand

> "Supply is the worry, according to Colotta. A Circular Economy for Flexible Packaging (CEFLEX), a sister association, estimates that EU recycling input capacity must triple to meet 2030 demand." (packworld.com)

Existing solutions (gap: open):

- [Chemical recycling of multilayer packaging via depolymerization and delamination (Particula/PLM project)](<https://www.mdpi.com/2071-1050/17/2/556>) (research): This is a research project, not a commercial supply. Its delamination route has low TRL, high cost variation and output that performs worse than or comparable to virgin. It does not close the EU-wide shortfall in quality-assured recycled feedstock.

To verify (named by the model, not found on a page): Borealis Borcycle, SABIC TRUCIRCLE, Plastic Energy, Mura Technology, Carbios, Eastman Renew, TOMRA sorting systems, ISCC PLUS certification, RecyClass certification, Veolia recycled polymers

Independent sources (3), one excerpt each:

- "Supply is the worry, according to Colotta. A Circular Economy for Flexible Packaging (CEFLEX), a sister association, estimates that EU recycling input capacity must triple to meet 2030 demand." ([packworld.com](<https://www.packworld.com/sustainable-packaging/article/22978523/ppwr-is-here-what-europes-new-packaging-regulation-means-for-flexible-packaging>), industry_press, 2026-11-17)
- "These requirements could place greater pressure on recycled-polymer supply. The challenge will not simply be producing more recycled plastic. Manufacturers will need consistent feedstock, suitable quality, and reliable evidence of recycled content." ([plasticsengineering.org](<https://www.plasticsengineering.org/2026/10/what-the-eu-ppwr-means-for-packaging-manufacturers-012499/>), industry_press, 2026-10-26)
- "Interestingly, the study found that to create quality outputs that are suitable for direct integration into the plastics production value chain (i.e. steam crackers), pyrolysis operators require well sorted, clean, and largely homogenous feedstocks." ([eeas.europa.eu](<https://www.eeas.europa.eu/sites/default/files/documents/2023/EU%20Project%20in%20Canada%20-%20Technologies%20for%20Flexible%20Plastic%20Packaging%20in%20Europe%20January%202023_0.pdf>), government_report, no date)

## Not addressable by a venture (195)

These clusters were labeled as problems that no product, service or technology of a company can solve, so they got no solutions check and are not cards.

- `cl0001`: European plastics recyclers face plant closures and lost capacity because high energy and operating costs, combined with cheaper virgin plastic and low-priced imports, make their recycling operations commercially unviable. Reason: The causes named are energy prices, operating costs compared with cheaper virgin plastic and low-priced imports, which are market and trade conditions that no product or service changes; no technical step is named.
- `cl0003`: Plastic recyclers face processing costs that are high relative to low virgin plastic prices, which squeezes their margins and makes recycled material less financially attractive to produce and sell. Reason: The statement only compares recycler processing costs with low virgin plastic prices and thin margins, a market price condition, and names no technical step that makes the cost high.
- `cl0005`: Recyclers of plastic waste cannot sell recycled resin at a viable price against cheaper virgin resin, which squeezes their margins, limits demand for their output and constrains investment and capacity. Reason: The cause is price competition from cheaper virgin resin, a market price condition, with no named technical step that an offer could act on.
- `cl0006`: European plastic recyclers struggle to sell their recyclate in the EU market because low-priced imports of recycled and virgin polymers, often with unverifiable recycled-content claims and no effective enforcement or traceability, undercut them and reduce their sales. Reason: The core cause is price undercutting by low-priced imports and weak enforcement, which are market and trade conditions, though unverifiable recycled-content claims hint at a traceability tool; a company still cannot clearly name a product that removes the cause of undercutting, since enforcement is a regulatory matter.
- `cl0008`: UK plastics companies face raw material shortages and steep cost increases for virgin polymers, additives, masterbatch and components during sourcing and operations, threatening many firms' viability. Reason: The cause is supply shortages and raw material price increases, which are market conditions no offer changes, and no technical step is named.
- `cl0009`: UK plastics businesses lose or delay customer orders during order fulfilment because the Iran war (US-Iran conflict) disrupts their supply and raises costs. Reason: The cause named is a geopolitical conflict disrupting supply and raising costs, which is a supply disruption and price condition that no product or service changes; no offer can be named from the statement.
- `cl0011`: Producers of food-contact packaging cannot use recycled plastic widely because food-contact safety rules and approval barriers, including slow approval of novel recycling technologies, restrict recycled content and limit supply of feedstock that meets safety and performance specifications. Reason: The cause named is the content and slow timing of food-contact safety rules and approvals, which no offer changes, though the limited supply of compliant feedstock is mentioned only as a result of those rules.
- `cl0012`: Producers of bio-based and biodegradable plastics, notably in Thailand, face production costs at least 1.5 to 3 times higher than fossil-based counterparts during resin manufacturing, leaving them uncompetitive against virgin fossil plastics and blocking investment and adoption. Reason: The statement only compares production costs with fossil plastic prices and names no technical step or cause that makes resin manufacturing costly, so there is nothing a company could sell against it; it is a price-competition condition.
- `cl0014`: Plastics manufacturers and injection molding employers struggle to recruit skilled technical staff, such as moulders and tool setters, because few candidates apply and the technical education pipeline is weak. Reason: The cause is a weak labour supply and education pipeline, a general labour-market condition; the pain point names no technical step or process that a product, tool or service from a new company would act on, so I cannot name what would be sold.
- `cl0017`: UK plastics companies face disrupted operations because they struggle to source additives, masterbatch, components and machinery, and their feedstock and polymer supply depends heavily on imports, including Middle East sources exposed to conflict-driven supply shocks. Reason: The cause is supply shortages and import dependence on conflict-exposed regions, which are trade and supply conditions that no product or service changes; no technical step is named that an offer could act on.
- `cl0018`: Recycled resin producers struggle to secure enough post-consumer feedstock and to sell their output, because competition for limited feedstock keeps recycled resin priced above virgin resin while buyers continue to favor cheaper virgin plastic. Reason: The causes named are feedstock scarcity, competition for feedstock, and price premium versus virgin resin, which are market and supply conditions that no product or service changes; no technical step is named.
- `cl0019`: European plastics recyclers are losing recycling capacity, amounting to almost one million tonnes, and market share in recycled plastics supply because of a deep competitiveness crisis, with Chinese suppliers, whose capacity has nearly doubled in two years, now the largest suppliers by volume. Reason: The cause named is a competitiveness crisis driven by Chinese suppliers' expanding capacity, which is market competition and trade conditions that no product or service changes, and no technical step is named.
- `cl0020`: European plastic recyclers and EU plastics producers lose sales to cheap imported and virgin plastic that undercuts recycled and compliant material, because enforcement of recycling and import standards is weak, leaving them with low demand and lost competitiveness. Reason: The cause named is price competition from cheap imports and virgin plastic combined with weak enforcement of standards, which are market and regulatory conditions that no product or service changes; no technical step is named.
- `cl0022`: US PET recyclers and reclaimers lose plants and capacity because weak domestic demand and cheaper imported recycled PET resin undercut their sales of recycled resin. Reason: The cause is weak demand and cheaper imported recycled PET resin, which are market prices, trade flows and demand conditions that no product or service changes, so it falls under the first false ground.
- `cl0023`: Material recovery facilities lose sorting capacity and margin when export markets for mixed recyclables close, forcing them to slow sorting lines and spend heavily on separation upgrades while clean-material volumes shrink. Reason: The cause named is export market closure, a trade condition no offer changes, though the mention of separation upgrades hints at sorting technology, the pain point does not name a technical difficulty in sorting itself that a product would act on.
- `cl0024`: Plastics recyclers of HDPE, PP and PET struggle to sell recycled polymer because weak demand and low-cost virgin resin and imports make recyclates competitive only when cheaper, stalling capacity and depressing bale prices. Reason: The cause named is weak demand and cheap virgin resin and imports, which are market price and demand conditions that no product or service changes; no technical step is named.
- `cl0025`: PET bottle recyclers cannot make rPET granules economically because collected PET feedstock costs more within the EU than outside it and rPET prices do not cover that gap, while weaker bargaining power and lowest-cost procurement leave recycled PET as a backup to virgin PET. Reason: The causes named are feedstock price differences between the EU and outside it, rPET prices, bargaining power and lowest-cost procurement, which are market price and trade conditions that no product or service changes, and no technical step is named.
- `cl0026`: Mechanical recyclers of postconsumer polyolefins cannot make recycled PE and PP economically attractive because virgin resin is very cheap, so the price gap is too small to pay for the compatibilizer additives needed to restore mechanical properties. Reason: The cause named is the low virgin resin price leaving a small price gap, which is a market price condition; although compatibilizers are mentioned, the difficulty is the budget limit, not a technical step an offer could act on, though a cheaper effective compatibilizer could arguably help.
- `cl0027`: U.S. manufacturers struggle to hire and retain technically skilled workers, as automation and digital production investment raises demand for such staff faster than the labor pool grows. Reason: The actor is U.S. manufacturers in general, and the labor shortage is a general problem for all manufacturers or employers with nothing specific to the polymers and plastics sector, so it fails the second ground.
- `cl0028`: Employers in France and the EU struggle to recruit staff with the right skills, and the resulting skills shortages slow productivity, competitiveness and the adoption of new processes. Reason: The actors are all French and EU employers with a general recruitment and skills shortage; nothing is specific to the polymers and plastics sector, so it falls under the second ground (general problem of all employers).

The first 20 are listed. Every label and its reason is in the candidates file of the run.

## Too broad for a card (172)

These clusters were labeled as a list of several difficulties or as a broad theme, so they got no solutions check and are not cards.

- `cl0001`: European plastics recyclers face plant closures and lost capacity because high energy and operating costs, combined with cheaper virgin plastic and low-priced imports, make their recycling operations commercially unviable. Reason: It is a broad sector outcome (closures and lost capacity) driven by several market conditions, with no single step of the work or difficulty named.
- `cl0003`: Plastic recyclers face processing costs that are high relative to low virgin plastic prices, which squeezes their margins and makes recycled material less financially attractive to produce and sell. Reason: It is a broad economic outcome (high costs versus prices) that does not name a specific step or cause of the difficulty.
- `cl0004`: Mechanical recyclers cannot produce high-quality recyclate from mixed, contaminated or multi-polymer plastic waste, because contamination, polymer incompatibility and degradation over repeated reprocessing cycles make the material brittle, degraded and limited to low-value uses. Reason: The statement lists several different causes (contamination, polymer incompatibility, degradation over repeated cycles) that would each need a different solution, and the outcome is the broad theme of low recyclate quality.
- `cl0005`: Recyclers of plastic waste cannot sell recycled resin at a viable price against cheaper virgin resin, which squeezes their margins, limits demand for their output and constrains investment and capacity. Reason: It is one difficulty (recycled resin price versus virgin), though it names only a market outcome and no step of the work that a single offer could work on.
- `cl0006`: European plastic recyclers struggle to sell their recyclate in the EU market because low-priced imports of recycled and virgin polymers, often with unverifiable recycled-content claims and no effective enforcement or traceability, undercut them and reduce their sales. Reason: It mixes several causes (cheap imports, virgin polymer price competition, unverifiable claims, lack of enforcement), so it is a broad market-level theme rather than one difficulty in one step.
- `cl0008`: UK plastics companies face raw material shortages and steep cost increases for virgin polymers, additives, masterbatch and components during sourcing and operations, threatening many firms' viability. Reason: It lumps shortages and cost increases across several material types and operations without naming one difficulty or step, so it is a broad sector theme.
- `cl0009`: UK plastics businesses lose or delay customer orders during order fulfilment because the Iran war (US-Iran conflict) disrupts their supply and raises costs. Reason: It names one cause (conflict-driven supply disruption) but gives no specific step-level difficulty; it is a broad outcome statistic of order delays and losses.
- `cl0010`: Commercial pyrolysis plant operators processing mixed plastic waste face a shared set of economic and feedstock problems: contaminated or inconsistent feedstock, high capital and operating costs including energy and catalysts, which lead to suspended operations, shutdowns and threatened plant viability. Reason: It bundles several different difficulties (feedstock contamination and inconsistency, high capital cost, energy and catalyst operating costs), each needing its own solution, so it is not one specific problem.
- `cl0011`: Producers of food-contact packaging cannot use recycled plastic widely because food-contact safety rules and approval barriers, including slow approval of novel recycling technologies, restrict recycled content and limit supply of feedstock that meets safety and performance specifications. Reason: It mixes regulatory approval barriers with feedstock supply and performance specs, so no single step or difficulty is named beyond a broad theme of limited recycled content use.
- `cl0012`: Producers of bio-based and biodegradable plastics, notably in Thailand, face production costs at least 1.5 to 3 times higher than fossil-based counterparts during resin manufacturing, leaving them uncompetitive against virgin fossil plastics and blocking investment and adoption. Reason: It is a broad cost-gap statistic across several resins (PLA, PBS, TPS) and does not name the step or cause behind the high cost.
- `cl0013`: Plastic waste collectors and recyclers in Europe lose most collected post-consumer plastic from the recycling stream, because insufficient recycling capacity, poor waste quality and contaminants during collection and sorting mean the majority is incinerated or landfilled. Reason: It bundles several different causes (insufficient capacity, poor waste quality, contamination in collection and sorting) behind a sector-wide recycling-rate statistic, so no single step or difficulty is isolated.
- `cl0014`: Plastics manufacturers and injection molding employers struggle to recruit skilled technical staff, such as moulders and tool setters, because few candidates apply and the technical education pipeline is weak. Reason: It is a broad workforce-shortage theme (few applicants, weak education pipeline) that does not name one difficulty in one step of the work.
- `cl0015`: Flexible plastic film packaging is collected and recycled at very low rates because collected multi-material films have poor recycling quality and little recovery value, so most collected tonnage is never recycled. Reason: The pain point is a sector-wide recycling-rate statistic; it points to multi-material film quality but names no specific step, so several different solutions (sorting, delamination, design, markets) would be needed.
- `cl0016`: Bioplastic and biopolymer producers, including PHBV and biopolymer packaging makers, face higher production costs than conventional plastics because specialized feedstocks, microbial production and processing methods are expensive, and the premium is often passed on to customers, limiting adoption. Reason: It bundles several different cost drivers (feedstock, microbial production, processing) and the price premium, so it is a broad high-cost theme rather than one difficulty in one step.
- `cl0017`: UK plastics companies face disrupted operations because they struggle to source additives, masterbatch, components and machinery, and their feedstock and polymer supply depends heavily on imports, including Middle East sources exposed to conflict-driven supply shocks. Reason: It lumps together sourcing of additives, masterbatch, components, machinery, feedstock and polymers, with no single step or cause beyond general supply disruption, so it is a broad theme.
- `cl0018`: Recycled resin producers struggle to secure enough post-consumer feedstock and to sell their output, because competition for limited feedstock keeps recycled resin priced above virgin resin while buyers continue to favor cheaper virgin plastic. Reason: It joins two different difficulties, securing feedstock and selling output against cheaper virgin resin, across sourcing and sales, so it would need separate solutions.
- `cl0019`: European plastics recyclers are losing recycling capacity, amounting to almost one million tonnes, and market share in recycled plastics supply because of a deep competitiveness crisis, with Chinese suppliers, whose capacity has nearly doubled in two years, now the largest suppliers by volume. Reason: It is a sector-level statistic about lost capacity and market share and does not name a specific difficulty or step of the work behind it.
- `cl0020`: European plastic recyclers and EU plastics producers lose sales to cheap imported and virgin plastic that undercuts recycled and compliant material, because enforcement of recycling and import standards is weak, leaving them with low demand and lost competitiveness. Reason: It is a broad market outcome (low demand, lost sales, turnover decline) driven by price competition and enforcement, not one difficulty in a specific step of the work.
- `cl0023`: Material recovery facilities lose sorting capacity and margin when export markets for mixed recyclables close, forcing them to slow sorting lines and spend heavily on separation upgrades while clean-material volumes shrink. Reason: It mixes several effects (slowed lines, doubled operating costs, upgrade spending, shrinking clean volumes) driven by a market shock without naming one specific difficulty or step to work on.
- `cl0024`: Plastics recyclers of HDPE, PP and PET struggle to sell recycled polymer because weak demand and low-cost virgin resin and imports make recyclates competitive only when cheaper, stalling capacity and depressing bale prices. Reason: It is a broad market outcome (low prices and stalled capacity) across several polymers, with no single named difficulty in one step of the work.

The first 20 are listed. Every label and its reason is in the candidates file of the run.

## Single-source leads (20 of 743)

These are not cards and are not ranked. Each has a cost and one independent source, so it did not pass the source gate.

- `cl0118` (quantified): Molders lose time at startup because technicians wait for quality to approve first-part samples, with production and quality not connected. Source: https://www.ptonline.com/articles/california-molding-how-to-make-it-work
- `cl0126` (quantified): Food-grade packaging converters PPC Flexible and Packaging Products face RCRA enforcement, a civil penalty and costly upgrades because they generate hazardous ink and solvent waste without the required permits, determinations and notifications. Source: https://www.epa.gov/newsreleases/epa-penalizes-kansas-packaging-companies-alleged-hazardous-waste-violations
- `cl0127` (quantified): Bostik Inc., an adhesive and sealing products manufacturer in Middleton, Massachusetts, faces RCRA enforcement and a fine because of VOC emissions from an open-ended line and a slow repair of a VOC leak from a hazardous waste tank. Source: https://www.epa.gov/newsreleases/epa-enforces-hazardous-waste-air-emission-requirements-middleton-facility
- `cl0191` (quantified): Textile waste collected as a mixed fraction without proper sorting is mostly incinerated or landfilled, so only 1.5% of it is sent for recycling. Source: https://joint-research-centre.ec.europa.eu/jrc-news-and-updates/can-plastics-sector-become-more-sustainable-2025-08-11_en
- `cl0193` (quantified): Automotive polymer compounders face a trade-off where flame retardants such as ammonium polyphosphate reduce tensile strength and elongation of polymers like PP, requiring careful formulation to balance fire safety and durability. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC12431493/
- `cl0194` (quantified): Plastics processors using PVC face a trade-off because plasticizer concentration above the optimum accelerates material degradation and migration, and bio-based plasticizers cost 20-35% more than conventional phthalates. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC12431493/
- `cl0195` (quantified): Makers of UHMWPE fibers using conventional antioxidant addition lose a large share of tensile strength during long-term high-temperature aging. Source: https://www.nature.com/articles/s41467-026-75329-6
- `cl0196` (quantified): LCA practitioners lack the additive datasets they need, because the major LCI databases cover only 1,209 of the 13,587 additives identified in the UN Chemicals in Plastics Report. Source: https://link.springer.com/article/10.1111/jiec.13534
- `cl0197` (quantified): Processors combining non-PFAS processing aids with other polymer additives face chemical antagonism that delays melt fracture clearing, such as calcium stearate delaying an NF-PPA by nearly 50 minutes. Source: https://www.ptonline.com/articles/pfas-free-ppas-are-advancing-but-processing-adjustments-still-critical
- `cl0198` (quantified): Molders relying on melt flow rate to screen replacement resins miss large differences in shear-dependent viscosity, so two resins with the same MFR can need very different clamp tonnage. Source: https://www.ptonline.com/articles/drop-in-materials-a-strategic-approach-part-3-processing-considerations
- `cl0199` (quantified): Processors extruding polylactic acid on conventional single-screw extruders lose molecular weight from thermal and hydrolytic degradation during melt processing. Source: https://www.ptonline.com/articles/screw-mixes-at-molecular-level-to-boost-properties
- `cl0201` (quantified): Researchers prototyping and validating new polymer systems for multi-layer films lose large amounts of material, because processing trials need tens of kilograms of polymer and much of it is discarded as waste during process optimization. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC12886869/
- `cl0202` (quantified): Film converters lose material to production defects because plastic can account for up to 70-90% of production costs, so reducing waste is essential for cost-effective output. Source: https://doi.org/10.3390/polym17243314
- `cl0204` (quantified): Unilever's paper-based flexible packaging switch faces machine slowdowns: paper and paper-plastic laminates run slower on packaging lines, a large efficiency loss at corporate scale. Source: https://www.ellenmacarthurfoundation.org/podcasts/ep-218-can-paper-fix-the-flexibles-problem
- `cl0206` (quantified): Automated vacuum waste collection systems suffer pipe wear from glass and sharp items, which raises operating costs and requires pre-sorting of waste. Source: https://pubs.rsc.org/ra/article/15/48/40541/908544/Advanced-technologies-for-plastic-waste-recycling
- `cl0208` (quantified): Lightweight plastic packaging recyclers face singulation performance that drops once the singulation system's capacity is exceeded and varies with the heterogeneous feed of the waste stream. Source: https://link.springer.com/article/10.1007/s42824-026-00266-0
- `cl0210` (quantified): Enzymatic nylon recycling processes are limited because nylon depolymerases rarely convert more than about 1 wt% of solid polymer to products, mainly because substrate crystallinity and hydrogen bonding limit enzyme access to the polymer. Source: https://www.nature.com/articles/s41589-026-02210-4
- `cl0211` (quantified): Recycling facilities (MRFs) face a manual audit method that sorts a 50- to 100-pound sample by hand and captures roughly 0.01% of a day's material, so they lack full visibility for EPR reporting. Source: https://resource-recycling.com/policy-now/2026/10/06/epr-demands-push-ai-vision-systems-toward-mrfs/
- `cl0228` (quantified): Brands face a compliance gap because their packaging data for the 2023 baseline is scattered across supplier portals, spreadsheets and co-manufacturer records, which risks penalties under SB 54 in preparing their ISR Plans. Source: https://www.plasticstoday.com/legislation-regulations/california-s-plastic-packaging-law-forces-brands-to-rethink-compliance
- `cl0232` (quantified): Raw material requisitions in the injection area suffer an average delay of one hour, because the warehouse must transfer the material in the system and then separate the requested quantities before delivery. Source: https://repositorio.uniajc.edu.co/handle/uniajc/2881
