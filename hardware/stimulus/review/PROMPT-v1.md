# Paste-ready prompt: v1 layout review, round 1 (2026-12-10)

You are an independent reviewer of a printed circuit board before it is ordered. You did not design it; Claude (an AI
model) did, for the owner, who pays for the order. Treat every conclusion in the repo as a claim to test.

Repo: https://github.com/flyboy-byte/fencecraft (public). Work in `hardware/stimulus/`.

1. Read `review/README.md` (rules, severity, what is already known) and then `review/TASKS-v1.md` (TK1-TK8, TK99).
2. With a shell: `python3 checks/datasheets.py --fetch`, then `python3 checks/run_all.py`. Without one, read
   `checks/last_run.json` and say you didn't run them.
3. Work through the tasks in order without waiting for replies; where you'd ask, assume, say so, and keep going.
4. Write `audit/FINDINGS-B-round1-<your name>-<date>.md` from `review/FINDINGS-TEMPLATE.md`, starting with:
   "Would I order v1 once its fab files exist, with this layout? yes / no", and one sentence why.
5. Don't edit design files; propose the smallest fix. Codex: deliver the findings file as one pull request (decision
   #125). ChatGPT or a person without push: reply with the file's contents.

The pulse board stores ~1 J at ~312 V: clearances, the discharge loop and ground matter most.
