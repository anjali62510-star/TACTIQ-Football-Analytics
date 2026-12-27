# Tactical insights in Match Center

The Tactical insights panel requests real match observations from the insights endpoint. It supports category and significance filters and paginates results. Cards show the rule category, significance, entity links, evidence values and sample size.

Use **Inspect evidence** to expand the rule version, formulas, available source event IDs and limitations. Source analytics links open the corresponding match endpoint. Team and player links open their profiles. The section provides loading, retry and empty states and adapts its grid to narrow screens.

The observations are deterministic event-based descriptions. Significance is a rule classification, with no statistical hypothesis test implied. See [tactical insights methodology](../methodology/tactical-insights.md).


## Advanced evidence

Period and zone labels appear beside supporting values. Expand **Inspect evidence** to see coverage counts, methodology references, formulas and available event IDs. Spatial cards include a distribution with counts, shares and completed passes where known. A partial coverage label indicates missing coordinates or progression classifications. The source-event link opens recorded pass events. All observations remain deterministic and descriptive.

## Explain with AI

Each card offers an on-demand **Explain with AI** action. The card shows loading, unavailable, retry, insufficient-evidence and successful states. Numerical evidence, possible tactical interpretation, limitations and provenance appear in separate sections. The original observation remains visible during failures. Keyboard users can activate the action and retry with standard buttons. See [AI explanations](../methodology/ai-explanations.md).
