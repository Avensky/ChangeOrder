# Productization options (task B13)

A one-page note for Con and the team, Dec 1, 2026. A proposal to discuss, not a decision.

## What we can offer today

- A field worker reports a change, the estimator prices it, and the general contractor (GC) approves or declines it from an emailed link.
- The AI flags whether the work looks like it is already in the original proposal and gives a reason. **Its prices are not reliable yet**, so it should be presented as a scope check, with the estimator setting the price.
- Not ready for a partner to use on their own: it is not hosted, and private photo storage and the safer GC link are still being built.

## Why the emailed link matters

At our partner, approvals are mostly informal. As of Nov 19, of nine change orders with approval information, **three were approved in writing by email**. The rest had no written approval, or none had been found yet, and work was sometimes requested before a change order was sent. Phone calls, texts and GC portals leave the subcontractor with little to show if a charge is disputed.

The emailed link gives a dated record of what the GC was shown and what they decided, and the GC needs no account. That is useful even without the AI.

## Options

| | A. Hosted product (SaaS) | B. Inside a company's own system | C. Add-on to tools they already use |
| --- | --- | --- | --- |
| What it is | We run one app; each company signs in to its own data | The company runs it in its own accounts and cloud | A smaller service that adds the approval link and scope check to their current software |
| Who it suits | Small and mid-size subcontractors with no IT staff | A larger company with IT staff and strict data rules | A company that will not switch tools |
| Who holds the data | Us | The company | Mostly their existing software |
| Effort for us | Hosting, onboarding, billing, support | Setup and updates for each company | An integration for each tool; some tools may not allow it |
| Main advantage | One version to improve; fastest to try | Data stays under their control | Least change to how they work |
| Main risk | We are responsible for security and uptime | Hard to maintain as the number of companies grows | Depends on other vendors; we have not checked which tools allow it |

The data model already keeps each company's records separate, which A needs. Nothing for B or C has been built.

## Running costs we know

| Item | Cost | How sure |
| --- | --- | --- |
| API hosting | about $7 a month | Price from the hosting decision, not yet confirmed with the provider |
| AI per change order | about $0.003 | Measured with Amazon Nova Pro on six cases, without a knowledge base |
| Database | free today; paid plans start around $25 a month | The free plan pauses when idle, so real use needs a paid plan |

Not counted: photo storage growth, email sending, support and our time.

## Recommendation

**Start with a pilot at one company on a version we host** (option A with a single customer). It is the least work from where we are, it tests the part with the clearest value, the written approval record, and it does not commit us to selling it as SaaS later.

Before a pilot: host it, finish private photos and the GC link work, agree who is responsible for the data, and measure the AI again on more past change orders.

## Questions for Con

1. Is the goal after this semester a product others buy, or a tool for one company?
2. Who pays running costs during a pilot?
3. Who would own the accounts and support it when the team changes next semester?
4. What has to be agreed in writing before a company's real data goes into a hosted version?
