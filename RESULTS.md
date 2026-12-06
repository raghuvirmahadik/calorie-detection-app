# Evaluation results

- Date: 2026-12-06
- Provider / model: gemini / gemini-flash-latest
- Photos scored: 3 (skipped: pizza.jpg (Rate limit reached (status 429). Wait a minute and try again.), desserts.jpg (Rate limit reached (status 429). Wait a minute and try again.))
- Food-level precision: 100%
- Food-level recall: 100%
- Photos with an exact match: 3/3
- Database coverage of expected foods: 10/10 (100%)

| Photo | Expected | Detected | Result |
|---|---|---|---|
| veg_bowls.jpg | peas, broccoli, carrot, cucumber, beetroot | peas, carrot, broccoli, cucumber, beetroot | exact |
| dosa_sambar.jpg | plain dosa, sambar, chutney, filter coffee | plain dosa, sambar, chutney, filter coffee | exact |
| pancakes.jpg | pancake | pancake | exact |

## Limits

- Very small test set, so treat the percentages as rough.
- Measures food recognition only, not portion size or calorie accuracy.
- Labels were written by one person using the rules in photos/LABELING_RULES.txt.
