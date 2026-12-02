# Codex feasibility assessment

## Does the theory hold up?

Yes. Virtual fencing has commercial and research precedent, and a collar that makes fence decisions locally is a sound architecture for a cheaper, repairable system. A one-collar demo is very feasible. A pilot for internal paddock moves is plausible. A reliable collar for both sheep and cattle at the ~$100 target is still an open question. The biggest uncertainty is whether the collar can reliably distinguish an animal moving out from GPS drift near a boundary while staying within a practical power budget. [System spec](../../../SPEC.md) · [Welfare research](../../../hardware/docs/welfare-and-stimulus.md) · [Cost target](../../decisions.md#L68-L71)

## Is the server simulator worth doing?

Yes. Running the same firmware core that will go on the collar is the strongest part of the plan. Use the VPS for two jobs.

- **Accelerated runs.** Replay recorded GPS traces and faults across reproducible seeds. Check the expected behavior on stale fixes, reboots, and ambiguous movement.
- **Real-time soak.** Verify that the base and backend recover from disconnects, retain alerts, and show which collars actually activated a new fence.

Start with one simulated collar and traces from a few walks along a real pasture boundary, then scale to 100 collars. A week-long run helps establish software reliability under modeled conditions. Actual containment depends on field measurements of GPS and animal behavior. [Simulator plan](../../../sim/docs/simulator.md)

## Is the proposed stimulus board a good choice?

The proposed SCR capacitor-discharge topology is a reasonable candidate for an instrumented bench prototype. Independent hardware limits are a sensible design choice. The handoff already flags a timing dependency between the discharge interlock and the function that drains stored energy when the board disarms. That makes reset behavior, brownouts, and component variation important to the design decision. Independent bench measurements of output and fault behavior should inform whether to proceed. [Prototype handoff](../../../HANDOFF.md)

## What I’d fund first

One host-built collar and repeatable boundary tests using recorded GPS traces, followed by one instrumented bench prototype. Those milestones address the assumptions most likely to change the design before spending on a full backend or a batch of collars.
