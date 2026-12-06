# Evaluation results

Pilot test on 5 personal meal photos, scored at food level (precision and recall).
Provider: Google Gemini (free tier), model alias gemini-flash-latest.

| Run | Date | Photos scored | Precision | Recall | Exact matches |
|---|---|---|---|---|---|
| 1 | 2026-12-05 | 4 of 5 (pizza hit a 503) | 87% | 93% | 2 of 4 |
| 2 | 2026-12-06 | 4 of 5 (desserts hit a 429) | 91% | 91% | 3 of 4 |
| 3 | 2026-12-06 | 3 of 5 (pizza and desserts hit a 429) | 100% | 100% | 3 of 3 |

## What this shows
- Recognition was good on the photos that were scored, but the set is tiny, so these numbers are rough.
- Results changed between runs. For example, the dosa plate was detected as "masala dosa" in run 1 and "plain dosa" in run 3. The model's answers are not fully repeatable.
- Free-tier rate limits (429) and temporary errors (503) left some photos unscored in some runs.

## Limits
- Measures food recognition only, not portion size or calorie accuracy.
- Labels were written by one person using photos/LABELING_RULES.txt.
- Test photos are personal and are not published.
