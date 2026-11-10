"""Simple evidence-labelled Markdown output; no causal claims."""
from .time_delta import SegmentComparison


def comparison_report_markdown(
    result: SegmentComparison,
    *,
    title: str,
    provenance: str,
    alignment: str,
    limitations: str,
) -> str:
    """Format a descriptive comparison, requiring provenance and limitations."""
    if any(not isinstance(v, str) or not v.strip() for v in (
        title, provenance, alignment, limitations
    )):
        raise ValueError("All report metadata fields are required")
    return (
        f"# {title}\n\n"
        "**Status:** Descriptive comparison, not causal evidence.\n\n"
        f"**Provenance:** {provenance}\n\n"
        f"**Alignment:** {alignment}\n\n"
        "| Segment | Range (m) | A minus B (s) |\n"
        "| --- | --- | ---: |\n"
        f"| Corner | {result.entry_m:.2f}–{result.exit_m:.2f} | {result.corner_delta_s:+.6f} |\n"
        f"| Downstream | {result.exit_m:.2f}–{result.end_m:.2f} | {result.downstream_delta_s:+.6f} |\n"
        f"| Total | {result.entry_m:.2f}–{result.end_m:.2f} | {result.total_delta_s:+.6f} |\n\n"
        "**Sign convention:** Positive A minus B means A is slower.\n\n"
        f"**Limitations:** {limitations}\n"
    )
