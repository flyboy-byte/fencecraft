# Codex audit of fence confirmation and alert delivery

Reviewed main at `6a1079b`. The three reproductions used the normal ingest and app APIs at `ea4ad30` with the existing engine fixture and local PostgreSQL/PostGIS. The relevant delivery logic is unchanged at the reviewed revision. The phone test used a mock ntfy server. Actual radio delivery, handset receipt and field behaviour were outside the test.

The intended distinction between a fence being stored and actually running is sound. The delivery evidence can regress when observations arrive out of order, and a phone batch can silently lose the highest-priority message. The app should tell the rancher which fence was last confirmed, how fresh that evidence is, and which cows need attention.

## High · A late activation message rolls back the running fence

`FENCE_ACTIVE` updates `collar.fence_running` when the event timestamp is at least the time of the last STATUS. It doesn't advance a timestamp for activation evidence, so arrival order wins between two eligible activation events. The delivery rollup then reads the regressed version. [Activation ingest](../../server/engine/ingest.py#L96) · [Delivery rollup](../../server/engine/fences.py#L399)

**Reproduced.** A collar reports fence 1 and the engine has recorded stored acknowledgements for fences 1 and 2. Deliver a `FENCE_ACTIVE` event for fence 2 at T+900. The collar shows fence 2 running and the rollup counts one running. Deliver the earlier activation of fence 1 at T+500. The collar now shows fence 1 and the rollup lists fence 2 as stored, with zero running. Both events are newer than the last STATUS. The app is now behind the evidence it already received.

**Proposed acceptance check.** Send both events in either order and expect the same live version and the same count. Repeat with an intermediate STATUS and an older fix whose timestamp precedes the latest activation. Keep those observations in history, but order live fence evidence by its own timestamp. Define how to handle same-time conflicts, ambiguous low-byte matches, and device resets. Show confirmation age alongside the version.

## High · An outside STATUS can arrive without an actionable alert

The new boundary rule distinguishes a fix inside the fence from one outside when an ESCAPE event arrives. STATUS promotes an already-open “cues stopped at the line” alert. It doesn't open a boundary alert on its own. A delayed inside-line event can therefore leave the operator with a lower-priority notice even when the latest fix is already outside. Event classification also uses the fence running at arrival, which may differ from the fence associated with the event time. [Boundary rules](../../server/engine/alerts.py#L107) · [Existing ordered test](../../tests/test_engine.py#L214)

**Reproduced.** Two collars reported `ESCAPED` with valid fixes about 28 m outside the running fence at T+600. Neither produced an open boundary alert. A delayed ESCAPE event for the second collar at T+100 with its fix about 3 m inside opened only “cues stopped at the line.” The latest outside fix was already in the engine.

**Proposed acceptance check.** Replay STATUS first, EVENT first, missing EVENT, and late RETURN. Expect one current incident per cow and the same result for the same evidence. Base the current incident on the newest usable collar state and locate each fix against the fence version associated with that observation. Where the fence or position is unknown, say the collar reported cues stopped and the location is unconfirmed. Preserve historical events and prevent a stale observation from replacing a newer classification.

## High · Bundled phone delivery marks omitted alerts as sent

The sender takes up to 100 pending rows in insertion order. For more than five rows it uses the highest priority in the batch, includes only the first eight messages, then marks every row sent when ntfy accepts the request. The API also uses that same sent marker for alerts intentionally muted for the phone. [Phone sender](../../server/engine/alerts.py#L312) · [Alerts API](../../server/engine/api.py#L908)

**Reproduced.** Queue eight low-battery alerts followed by one escape. The mock ntfy endpoint received one priority-5 message titled “9 alerts” whose entire body listed eight low-battery alerts. The escape row was marked sent. The next sender pass sent nothing.

**Proposed acceptance check.** Put the highest-priority incident in the phone body. Test a mix of 6, 9 and more than 100 outstanding alerts, including a temporary publisher failure. Mark only the alerts represented in an accepted notification, including explicit summaries where their subject and action remain clear. Track muted, accepted by publisher, retrying and terminal failure distinctly. An HTTP response from ntfy establishes publisher acceptance. Verify that a real handset receives a test alert as a separate deployment check.

For the next rancher walkthrough, exercise the entire chain once from a fence change to confirmed running, then from an outside fix to the named cow on a phone. Repeat with the base disconnected and the phone temporarily offline.
