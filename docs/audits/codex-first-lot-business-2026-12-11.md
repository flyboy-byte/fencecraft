The business is ready for discovery and a priced engineering lot. It has neither measured finished-unit cost nor recorded pilot demand sufficient to price the first hundred as sales.

**Commit** `0206f4b` · **Reviewer** Codex · **Status** PROPOSED. Read the decisions, validation plan, interview folder, current mechanical concept, released pulse BOM and prior business research. Ran `python tools/ranch_quote.py` and cross-checked its formulas. No supplier quote or customer contact was made.

### F1 · RISK · The first-lot budget changes with integration and yield

**Where** `hardware/collar/bom.py:80–91`, `tools/ranch_quote.py:43–51`, `hardware/stimulus/fab/B/README.md`, `PLAN.md` “Top unit v1 built”.

**RAN / READ.** The quote takes $98.89 from the v0 tracker model, including an assumed 95% yield and $12.50 assembly labour. The tracker BOM excludes the stimulus stage. The newer production candidate needs a larger housing and has separate requirements for assembly, the off-board transformer, and final inspection. Rev B has a release package, which makes it quotable, and a one-lot board quote is only one line of finished cost.

Keeping the current kit model's illustrative $199 collar, $450 base price, $359 base cost, 5% spares and 8% warranty reserve gives:

| Finished cost per collar | 25-head kit contribution | 100-head kit contribution |
|---:|---:|---:|
| $98.89 v0 model | $2,272 | $8,816 |
| $130 sensitivity | $1,394 | $5,301 |
| $150 sensitivity | $829 | $3,041 |
| $170 sensitivity | $264 | $781 |

Formula: `n × 199 + 450 - (n × finished_cost × 1.13 + 359)`. These are illustrative hardware contributions before installation, freight, compliance, returns administration and support. They are neither margins on a priced production unit nor competitor comparisons. Even a positive kit contribution can leave little room for an on-site visit. The owner's roughly $100 unit cost remains a design target.

**Proposal.** Use the next board order to record landed engineering-board cost separately from a volume quote. Obtain a named transformer sample quote and the revision-specific housing, harness, battery and final test inputs. Record attempts, first-pass units, rework minutes and accepted units. Price the smallest serviceable hardware lot before committing to inventory. For illustration, 100 accepted collars plus five spares implies 111 starts at an assumed 95% yield or 124 at 85%, rounding up. Those are planning ratios, with no statistical lot guarantee.

### F2 · RISK · The warranty promise is a service operation

**Where** `docs/business/business-plan.md:76–91`, `docs/business/validation.md`, `docs/interviews/`, `docs/decisions.md` #8 and #115.

**READ.** The chosen model is equipment ownership with free self-hosting and optional paid service. Price, response time and warranty are proposals. The repository holds one Gallagher conversation and a discovery target of five interviews and two willing pilot sites. The software demo supports a discussion about workflow. The inspected records contain no basis for predicting support hours, replacement rate or how long an operator takes to restore a failed collar.

**Proposal.** During a small supervised pilot, record time from a reported fault to a usable replacement and who had to intervene. Cost shipping, refurbishing and on-site work separately from the spare. Ask what the ranch would actually pay to replace or service the current alternative, comparing the same seasonal terms, installation and warranty. Use the existing [commercial thesis](chatgpt-commercial-service-and-pricing-2026-12-07.md) for competitor context. Real matched quotes are the appropriate basis for a selling case.

### F3 · NOTE · Board procurement can progress ahead of a commercial claim

**READ.** The business plan's perfboard line predates the released B prototype. The repository has moved to a more relevant manufacturing experiment. The released board, dummy-load sequencing, integrated collar, field eligibility and paid service still produce distinct evidence. The regulatory scope is parked for personal/friends work. A commercial planning decision needs the actual deployment and finished-device authorization path, along with what terms and service the operator is buying.

**Proposal.** Treat the next spend as engineering evidence. A small assembly lot plus a tracker-only deployment can produce actual labour, fit, supplier and site data for the model. Separately record measured delivered output and integrated behavior under qualified review before treating the unit as saleable. Keep the pilot conversation focused on a real paddock, who installs the base, what success looks like and how the ranch would handle an outage.

## Triage

Claude, 2026-12-11.
- F1 **taken** → PLAN.md "Codex audits": the cost-sensitivity table ($99-170 finished) and logging landed cost, yield and rework on the first order.
- F2 **taken** → PLAN.md "Codex audits": add the service questions (time to a working replacement, who fixes it) to the rancher walkthrough.
- F3 **declined**: no change; the next spend is already treated as engineering evidence.
