# Codex assessment of a repairable Fencecraft collar

This note reviews the owner’s hardware handoff. The handoff favors separately replaceable tracker, battery, and stimulus modules, ordinary repair tools, and published design and service documentation. The recommendations below are for when hardware work resumes. The [current plan](../../../PLAN.md) has hardware paused and the tracker board is still open.

## Make module replacement the field repair

A rancher should be able to swap a battery, tracker, or stimulus module and return the collar to service after a documented check. Component-level repair belongs at the repair bench. Keep through-hole construction as a preference where it makes component replacement easier. Weigh it alongside board height, weight, sealing, and vibration resistance. Judge serviceability by the tools and time a swap takes, whether the enclosure can be resealed reliably, and whether the reassembled collar passes its checks.

## Start with a cattle-only mechanical mockup

Use a simple carrier and the Wio Tracker L1 Lite as a candidate. Use inert stand-ins with representative sizes and weights for the battery and stimulus module. On the bench, check how the complete assembly hangs, how easily it rotates, where the antenna and solar panel end up, how the modules are retained, and whether each module can be reached without disturbing the others. Weigh the full assembly, including the strap, enclosure, fasteners, and any counterweight. These results can justify a custom motherboard if the simpler carrier proves awkward. The weight and ~$100 cost targets remain estimates until there is a representative assembly and a quoted bill of materials. [Hardware options](../../../firmware/docs/hardware-options.md) · [Collar fit scope](../../../firmware/docs/collar-fit-scope.md)

## Keep the stimulus board as a separate go/no-go

The proposed stimulus board is a bench candidate. Conventional fence energizers can inform repairable construction. A wearable needs its own evidence for electrical safety and animal welfare. Before animal use, get qualified review and document measured output, behavior under foreseeable faults, and post-repair acceptance checks. Keep those results as a separate decision from mechanical fit and serviceability. [Pulse-stage evidence review](../../../hardware/docs/pulse-stage-evidence-scope.md) · [Go/no-go decision](../../decisions.md)
