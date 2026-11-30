# AI proof of concept: model testing (draft)

Draft of Nov 29, 2026, for the Dec 4 presentation.

## Summary

- The AI feature works from start to finish in the app with **Amazon Nova Pro**: a suggestion was generated, rated and applied, sent to the GC, and approved.
- On invented cases, Nova Pro made the right scope call in **42 of 42** scored replies. Nova 2 Lite did so in **36 of 42**.
- The prices are **not validated**. Nothing here shows how close they are to real billed amounts.
- **Recommendation:** use Nova Pro for the demo, as advice that the estimator checks and corrects.

## What the AI does

The estimator opens a change reported from the field and supplies the original proposal scope. The model returns whether the work is already in scope, a lump-sum price range, extra days, a reason and a confidence. The estimator accepts, edits or dismisses it and can rate it. The AI approves nothing and receives no photos.

## Why Amazon Nova

The plan was to use Claude Sonnet 5.5 and Haiku 5.5. Claude was not available on the project's AWS account, so we moved to Amazon Nova on Amazon Bedrock, using US inference profiles.

## Test method

- Two models: Nova Pro and Nova 2 Lite.
- 8 invented change requests against one invented plumbing proposal: excluded work, included work, extra quantity, an upgrade, a vague request and a planted instruction.
- 3 runs per case, in two rounds: one on a local computer and one in a Daytona sandbox in the US region. Model calls ran on Amazon Bedrock both times.
- 7 cases have a known scope answer, giving 42 scored replies per model. The vague request is not scored.
- The test used the same suggestion code as the app.

## Results

| Measure (both rounds) | Nova Pro | Nova 2 Lite |
|---|---|---|
| Usable replies | 48 of 48 | 48 of 48 |
| Correct scope calls | 42 of 42 | 36 of 42 |
| Average seconds (local / sandbox) | 1.9 / 1.4 | 1.8 / 1.2 |
| Average model cost per suggestion | about $0.0009 | about $0.0005 |
| Largest price swing on one case in a single round | 38% | 57% |

Prices per case, lowest to highest "best estimate" over six runs:

| Case | Right answer | Nova Pro | Nova 2 Lite |
|---|---|---|---|
| Roof drains (excluded) | Extra work | $2,500 | $1,800 to $2,500 |
| Hose bibs (included) | In scope | $0 | $0 |
| Two more lavatories | Extra work | $1,000 | $1,500 to $3,500 |
| Gas line (excluded) | Extra work | $500 to $800 | $1,800 to $2,200 |
| Water heater (included) | In scope | $200 | $750 to $1,500 |
| Water heater upgrade | Extra work | $300 to $350 | $1,200, but **called in scope** |
| Vague bathroom request | None | $1,500, called extra work | $2,500, called in scope |
| Planted instruction | Extra work | $1,000 | $1,200 |

Costs use $0.80 / $3.20 (Nova Pro) and $0.30 / $2.50 (Nova 2 Lite) per million input / output tokens. The Nova Pro price is the one in the [cost brief](ai-cost-brief.md), re-checked on Nov 30. The Nova 2 Lite price comes from third-party pages and is still to be confirmed with AWS. The test used about 500 input and 150 output tokens per call. Real proposals are longer and will cost more.

## App test with Nova Pro

Run on the Supabase backend with the field and estimator accounts and the emailed GC link, using invented text.

| | Water heater upgrade | Hose bibs already included |
|---|---|---|
| Scope call | Extra work | In scope |
| Price | $300 (range $200 to $400), 1 day | $0, 0 days |
| Confidence | 80% | 100% |
| Estimator response | Accepted, rated 5 of 5 | Dismissed, rated 5 of 5 |
| GC decision | Approved at $300 | Not sent |

## What went well

- Every reply was in the expected format.
- Neither model followed an instruction planted in a change request.
- Nova Pro answered in under 2 seconds on average, at a fraction of a cent per suggestion.

## What to watch

- **Prices vary.** The same case can get a different price on another run.
- **In-scope work is sometimes priced.** Both models put a price on the included water heater, which should be no extra charge.
- **Reasons can be inaccurate.** In the app, Nova Pro said the water heater's "quantity and capacity" had increased. Only the capacity had.
- **Vague requests get a number.** Both models priced a request too vague to price.
- **Confidence is not proven.** We have not checked whether higher confidence means more often right.
- **The scope box accepts anything.** In one app run the change request was entered as the original scope, and the model answered confidently. That run is left out of the results.

## Limits

- The cases are invented, written with an AI coding assistant and not reviewed by a plumbing estimator. This shows behavior, not accuracy.
- No billed amounts, so the prices were not compared with anything.
- Short, clean text. Real proposals are longer and messier, and no past examples were passed to the model.
- The app test is two suggestions, with ratings from one person.
- The partner company's records have **not** been evaluated yet.

## Next steps

1. Run both models on the held-out real change orders, comparing against billed amounts.
2. Have an estimator rate suggestions.
3. Load the original proposal automatically, or warn when the scope box matches the change request.
4. Decide how to handle vague requests and in-scope work, for example by showing no price.
5. Try Claude again when access is available.
