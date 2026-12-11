# Showing Fencecraft to a rancher: a 15-minute kit

For the owner, 2026-12-05. Built from Codex's three-task session ([audit #73](../history/audits/codex-rancher-and-openpasture-readiness-2026-12-05.md)),
the interview questions ([validation.md](validation.md), PLAN §5) and the Gallagher user's notes
([interview](../interviews/2026-12-04-gallagher-user.md)). Nothing here has been tried with a rancher yet.

## Before
- Deploy at least 15 minutes before sharing the link (a deploy restarts collars and private ranches).
- Open https://ranch.flyboybyte.com on your own phone: base online, collars reporting, no red alerts you can't explain.
- Say up front: **the cattle, collars and land are simulated.** No collar exists yet.

## Three tasks (about 5 minutes each; don't help unless they're stuck)
1. **Find the cow to check.** On the live ranch: "Which cow would you go look at first, and why?" Watch whether they
   find her last position, when her collar last reported, and which fence it confirmed.
2. **Move the herd.** At `/mine` (their own private ranch): "Move the herd to the next paddock." Then: "One collar
   is late. What would you do?" Watch whether they can tell sent, crossed and confirmed apart.
3. **A collar dies.** Before they start, on one cow's page: Try a collar drill → Collar dies. Let a few reports go
   by. "One of your cows has gone quiet. Find her and fix it; you have a spare in the truck." (Her page → Try a collar
   drill → Fit a spare collar plays the hands; then Put a spare collar on her and pick it.) Time it from the alert to
   her spare showing the fence confirmed.

Write down without prompting: did they finish, what they misread, how long recovery took, and one thing they'd do
next on their own place.

## Then ask (pick what fits; theirs in their words)
1. What do you run, how many head, what country? Base station or cellular collars?
2. When a collar failed, how long were you without it? Who swapped it?
3. Is the monthly fee per collar or per ranch, and all year?
4. Where does your system let you down? Escapes, battery in winter, signal, alerts at night?
5. What would make you switch, or add something beside it?
6. What would you pay per head, once, with no subscription?
7. What GPS accuracy do you actually see near the line? (Gallagher says ±1 m near the fence; a university paper says
   their ES-1 neckband was "preliminarily tested" at 2.5 m half the time, 5.3 m at 95 %, method not given.)

## After
One file per person in `docs/interviews/` (no names unless they agree), one line in PLAN §5, and anything you
want acted on in the open-items owner's list.
