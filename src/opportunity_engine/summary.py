"""The readable summary of a run: the ranked cards and the single-source leads, as Markdown."""

from collections import Counter
from collections.abc import Sequence

from opportunity_engine.models import (
    Candidate,
    EvidenceItem,
    Gate,
    OpportunityCard,
    RunMetadata,
)


def _inline(text: str) -> str:
    """Return a text on one line, with whitespace collapsed and table pipes escaped."""
    return " ".join(text.split()).replace("|", "\\|")


def _link(url: str) -> str:
    """Return a URL as a Markdown link target, in angle brackets so that parentheses in
    the URL do not end the link."""
    return f"<{url}>"


def _header(
    cards: Sequence[OpportunityCard],
    candidates: Sequence[Candidate],
    total_leads: int,
    run: RunMetadata,
    sector_name: str,
) -> list[str]:
    """Return the title, the run line, the counts and the rejections per gate."""
    passed = sum(1 for candidate in candidates if candidate.passed)
    lines = [
        f"# Opportunity Cards: {_inline(sector_name)}",
        "",
        f"Run `{run.run_id}` at {run.timestamp.isoformat(timespec='seconds')}, "
        f"config `{run.config_hash}`.",
        "",
        f"- Clusters: {len(candidates)}",
        f"- Passed the card gates: {passed}",
        f"- Cards listed: {len(cards)}",
        f"- Single-source leads: {total_leads}",
    ]
    counts = Counter(gate for candidate in candidates for gate in candidate.rejected_by)
    if counts:
        lines += [
            "",
            "Rejections per gate (a cluster can fail several gates):",
            "",
            "| Gate | Clusters |",
            "| --- | --- |",
        ]
        lines += [f"| {gate.value} | {counts[gate]} |" for gate in Gate if counts[gate]]
    return lines


def _ranking_table(cards: Sequence[OpportunityCard]) -> list[str]:
    """Return the ranking table, one row per card. The sources column holds the counted
    sources."""
    lines = [
        "## Ranking",
        "",
        "| # | Id | Title | Score | Sources | Cost | Gap |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, card in enumerate(cards, start=1):
        lines.append(
            f"| {rank} | `{card.id}` | {_inline(card.title)} | {card.score.total:.2f} | "
            f"{card.counted_sources} | {card.cost_signal.level.value} | "
            f"{card.solution_gap.value} |"
        )
    return lines


def _source_line(item: EvidenceItem, pages: int) -> str:
    """Return one source of a card: its first excerpt, the page and the source details."""
    published = item.published_date.isoformat() if item.published_date else "no date"
    extra = pages - 1
    more = f", {extra} more page{'s' if extra > 1 else ''}" if extra else ""
    return (
        f'- "{_inline(item.quote)}" ([{item.domain}]({_link(item.url)}), '
        f"{item.source_type.value}, {published}{more})"
    )


def _card_section(rank: int, card: OpportunityCard) -> list[str]:
    """Return the section of one card."""
    score = card.score
    lines = [f"### {rank}. {_inline(card.title)} (`{card.id}`)", ""]
    if card.mixed:
        lines += [
            "Mixed cluster: the statements behind this card may describe more than one "
            "problem. Review before use.",
            "",
        ]
    lines += [
        _inline(card.statement),
        "",
        f"- Actor: {_inline(card.actor)}",
        f"- Process: {_inline(card.process)}",
        f"- Cost: {_inline(card.cost)}",
        f"- Value-chain stage: {_inline(card.value_chain_stage)}",
    ]
    if card.affected_actors:
        actors = ", ".join(_inline(actor) for actor in card.affected_actors)
        lines.append(f"- Affected actors: {actors}")
    if card.why_now:
        lines.append(f"- Why now: {_inline(card.why_now)}")
    lines += [
        "",
        f"Score {score.total:.2f}: `{score.w_sources:.2f} * {score.sources:.2f} (sources) + "
        f"{score.w_cost:.2f} * {score.cost:.2f} (cost) + "
        f"{score.w_gap:.2f} * {score.gap:.2f} (gap)`",
        "",
    ]

    by_id = {item.id: item for item in card.evidence}
    signal = card.cost_signal
    lines.append(f"Cost signal ({signal.level.value}): {_inline(signal.text or 'none')}")
    cited = by_id.get(signal.evidence_id) if signal.evidence_id else None
    if cited is not None:
        lines += ["", f'> "{_inline(cited.quote)}" ({cited.domain})']

    lines += ["", f"Existing solutions (gap: {card.solution_gap.value}):", ""]
    if card.existing_solutions:
        lines += [
            f"- [{_inline(solution.name)}]({_link(solution.url)}) ({solution.type.value}): "
            f"{_inline(solution.gap)}"
            for solution in card.existing_solutions
        ]
    else:
        lines.append("- None found in the searched pages.")
    if card.unverified_solutions:
        names = ", ".join(_inline(name) for name in card.unverified_solutions)
        lines += ["", f"To verify (named by the model, not found on a page): {names}"]

    if card.related_clusters:
        merged = ", ".join(f"`{cluster_id}`" for cluster_id in card.related_clusters)
        lines += ["", f"Clusters with the same problem, merged into this card: {merged}"]

    if card.counted_sources < card.independent_sources:
        counted = f", {card.counted_sources} counted (the limit on academic papers applies)"
    else:
        counted = ""
    lines += [
        "",
        f"Independent sources ({card.independent_sources}{counted}), one excerpt each:",
        "",
    ]
    for group in card.source_groups:
        urls = set(group)
        first = next((item for item in card.evidence if item.url in urls), None)
        if first is not None:
            lines.append(_source_line(first, len(group)))
    return lines


def _leads_section(leads: Sequence[Candidate], total_leads: int) -> list[str]:
    """Return the section of the single-source leads."""
    lines = [
        f"## Single-source leads ({len(leads)} of {total_leads})",
        "",
        "These are not cards and are not ranked. Each has a cost and one independent "
        "source, so it did not pass the source gate.",
        "",
    ]
    for lead in leads:
        source = f" Source: {lead.source_groups[0][0]}" if lead.source_groups else ""
        lines.append(
            f"- `{lead.cluster_id}` ({lead.cost_level.value}): {_inline(lead.statement)}{source}"
        )
    return lines


def _not_addressable_section(candidates: Sequence[Candidate]) -> list[str]:
    """Return the section of the clusters labeled as not addressable, or no line when
    there is none."""
    rejected = [c for c in candidates if Gate.NOT_ADDRESSABLE in c.rejected_by]
    if not rejected:
        return []
    lines = [
        f"## Not addressable by a venture ({len(rejected)})",
        "",
        "These clusters were labeled as problems that no product, service or technology "
        "of a company can solve, so they got no solutions check and are not cards.",
        "",
    ]
    for candidate in rejected:
        reason = _inline(candidate.addressable_reason or "no reason given")
        lines.append(f"- `{candidate.cluster_id}`: {_inline(candidate.statement)} Reason: {reason}")
    return lines


def render_summary(
    cards: Sequence[OpportunityCard],
    candidates: Sequence[Candidate],
    leads: Sequence[Candidate],
    total_leads: int,
    run: RunMetadata,
    sector_name: str,
) -> str:
    """Return the content of `summary.md`.

    `cards` are the ranked cards, `candidates` every candidate of the run, `leads` the
    single-source leads to list and `total_leads` how many qualified. The summary holds
    the counts with the rejections per gate, the ranking table, one section per card
    (problem, score breakdown, cost signal with its excerpt, existing solutions, the
    solutions to verify, the clusters merged into the card, and the first excerpt of
    each independent source), the
    clusters labeled as not addressable with the reason, and the leads. The sections
    without content (ranking and cards with no card, not addressable with no such
    cluster, leads with no lead) are left out. The full evidence of a card is in `cards.json`.
    """
    lines = _header(cards, candidates, total_leads, run, sector_name)
    if cards:
        lines += ["", *_ranking_table(cards), "", "## Cards"]
        for rank, card in enumerate(cards, start=1):
            lines += ["", *_card_section(rank, card)]
    else:
        lines += ["", "No cluster passed the card gates."]
    rejected = _not_addressable_section(candidates)
    if rejected:
        lines += ["", *rejected]
    if leads:
        lines += ["", *_leads_section(leads, total_leads)]
    return "\n".join(lines) + "\n"
