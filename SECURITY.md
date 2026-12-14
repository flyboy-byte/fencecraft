# Security

Fencecraft sends fences and settings to collars on live cattle, and a collar can pulse. A forged or altered fence, a
leaked ranch or collar key, or a way to change a collar's limits over the air could put animals through a fence, onto
a road, or under pulses they should not get. Report anything that could lead there privately, and give us time to
fix it before you publish.

## Report a vulnerability
Use GitHub's private reporting: the repository's **Security** tab, then **Report a vulnerability**
(https://github.com/flyboy-byte/fencecraft/security/advisories/new). Only the maintainer sees it. Don't open a public
issue, pull request or discussion for it.

Include the commit (`git rev-parse --short HEAD`), which part (collar firmware, base, engine, app), how to reproduce
it, and what an attacker gains. Test only against your own setup or the simulator (`tools/local-ranch.sh up`), never
against a ranch that isn't yours or the public demo.

This is a one-person project: a report is answered as soon as it can be, and problems that can reach an animal or a
collar's fence come first. You are credited in the advisory unless you ask not to be.

## What counts
- Anything that lets the radio command a pulse, or move a collar's limits outside what the firmware allows: the
  pulse is never commanded over the air (core design rule, [AGENTS.md](AGENTS.md)).
- Forged or replayed fences or settings, key handling on the collar, base or engine.
- Engine and app: authentication, one ranch reaching another's data, private ranches (`/mine`).

Nothing has shipped to a rancher yet: only the latest `main` is looked at.
