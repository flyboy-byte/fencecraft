# OpenPasture: first contribution, prepared and not sent

Checked 2026-12-04, Claude, by reading their public repo. **Prep only** (owner): send nothing until the owner says.

## The mismatch (from [audit #73](../history/audits/codex-rancher-and-openpasture-readiness-2026-12-05.md), still there)
- Latest server release: `v0.2.2` (2026-10-01). `main` is `115e8e8`, 17 commits ahead.
- `main`'s README says `collar-sim`, "in the server tarball", runs as `./collar-sim farm`.
- At tag `v0.2.2` there is no `farm.rs` or farm command; that README says
  `./collar-sim --server http://127.0.0.1:7878 --count 12` after creating a farm, paddock and herd in the app.
- Codex ran the released binary and got "unexpected argument 'farm'". Not rerun here.
- It fixes itself at their next release; until then someone following the front page with the download hits it.
- No issue about it found (their open and closed issues and PRs).

## Draft (a small docs change, so their rules allow a PR without an issue first)
**Title:** README: `collar-sim farm` isn't in the 0.2.2 download

> The README's "Try it with simulated collars" says to run `./collar-sim farm` and that `collar-sim` is in the server
> tarball. The `collar-sim` in the 0.2.2 tarball doesn't have `farm` yet (it was added after the tag). With 0.2.2, create a
> farm, paddock and herd in the app, then run `./collar-sim --server http://127.0.0.1:7878 --count 12`.

Change, after the `./collar-sim farm` block:

> `farm` is newer than release 0.2.2. With the 0.2.2 download, name a farm, draw a paddock and create a herd in the app,
> then run `./collar-sim --server http://127.0.0.1:7878 --count 12`.

## Before sending
- Check for a newer release (then drop this) and for a new issue about it.
- Rerun the downloaded binary on a throwaway data directory.
- Their rules: small and focused; plain writing; contributions to the app are AGPL-3.0.
- Their checks (`cargo fmt`, `clippy`, `test`, UI) apply to pull requests; a README line changes none of them.
