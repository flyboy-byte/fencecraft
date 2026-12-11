# Where Fencecraft stands: is it useful yet? (2026-12-01)

Status: **assessment** (Claude, 2026-12-01), on the owner's "see where TF this is all at in regards to this actually
being useful". Blunt on purpose. Evidence is the repo, the live box and today's audits.

## The short answer
**As a product a rancher can use: not yet. Nothing goes on a cow.** No collar has been built, the pulse board doesn't
exist, and no rancher has seen the demo (0 interviews, link never sent).
**As the software half of a product: yes, and it's further along than the open competitor's.** The app, engine, base
agent and collar firmware run end to end against a simulated ranch, live, for anyone to try.

## Scorecard
| Piece | Real? | Useful today for |
|---|---|---|
| Ranch app (map, paddocks, rotations, moves, alerts, history, reports) | Built, live, phone-ready; Monil-user audit: present or better on most daily needs ([audit](monil-rancher-audit-2026-12-01.md)) | Showing a rancher; it would run real collars unchanged |
| Engine + base agent | Built, live, 204 Python tests | Same |
| Collar firmware core (fence, cues, caps, escape, protocol) | Built, 40 C++ tests, runs on every simulated cow | Porting to the Wio L1 (#101): the logic is done, the board layer isn't |
| Simulator | Deep (fitted cows, radio, power, faults), public, but **two sims stitched together** ([ranch-engine](../../sim/docs/ranch-engine.md)) | Demo, testing moves and app features, and later the collar on the bench |
| Collar hardware | **Board chosen today (#101); none bought** | — |
| Pulse board | **Designed on paper only**; the project's go/no-go (#50) | — |
| Base hardware | Pi 4 on hand; base radio board not built | — |
| Customers | **0 interviews, 0 pilots, 0 feedback entries** | — |
| Business | Model chosen (#8), now a [plan](../business/business-plan.md); no price set | — |

## Against the market
- **Commercial (Nofence, Halter, Monil, Vence, eShepherd):** they sell working, certified collars with years of
  field data. We match or beat their *apps* in places (paddock rotation, playback, try-before-you-buy) and have none of
  their hardware, data or support.
- **openpasture (the open competitor):** a physical prototype collar with a GPS fix, no stimulus yet, $50 reservations,
  batch planned Q1 2027. Their simulator is a test harness; ours is a ranch world with the real firmware in it
  ([comparison](../research/competitor-openpasture-2026-12-01.md)). They are ahead on hardware and on asking for money;
  we are ahead on sim depth, app depth and the pulse logic.

## What would make it useful, fastest
1. **Ask ranchers** (send the demo, 4 questions). Free, a week, and it tells us whether the rest is worth doing.
2. **Put the firmware on a real board** (2-3 Wio L1, ~$60-150) and test it on the bench while the sim drives it. That is
   the first time any of this touches hardware.
3. **Build and measure the pulse board** (#50). Until then the business case is unproven: an audio-only collar is a
   different, weaker product.
4. Merge the two sims into one ranch engine (E1) so the bench board can plug in (E5).

## What is not worth more time right now
More app features ahead of rancher feedback, and more cow-model tuning (72/81 is good enough to demo) ahead of any
hardware. Both are where the last week went; both are now past the point where they change the answer.
