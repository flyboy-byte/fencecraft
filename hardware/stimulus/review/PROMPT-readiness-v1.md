# Paste-ready prompt: argue with v1's readiness table (2026-12-11)

You are an independent reviewer of a pulse board (~1 J at ~312 V) before the owner pays for it. Claude (an AI model)
designed it and wrote the table you are checking. The owner's fear, in his words: "I order it, you said it's ready, I get it
and it's not, and it was a simple fix: order another." Your job is to find the simple fix before the order.

Repo: https://github.com/flyboy-byte/fencecraft (public). Work in `hardware/stimulus/`.

1. Read `docs/readiness-v1.md`. It has three parts: order-killers marked **Verified** (rows 1-7), unknowns that only a
   board can show, each with a fix by soldering iron (rows 8-14), and **Not checked**.
2. For each Verified row, redo the check yourself from the uploaded files in `fab/B/` and the board file, not from the
   docs. Say per row: confirmed / wrong / not reproducible, with the command or page you used. Commands are in
   `audit/FINDINGS-B-codex-order-readiness-2026-12-11.md` "Repeat the file checks"; the pad-net check is a short pcbnew script
   (each pad's net against `gen/out/netlist_XFMR.json`).
3. For rows 8-14: is the fix real (are the pads on the board, can a regular iron do it)? Is there an unknown missing that
   has **no** fix without a new board? That is the finding that matters most.
4. Check the test plan against the owner's gear (multimeter, soldering iron, no scope, no bench supply): `docs/bringup-v1.md`,
   `docs/handling-v1.md`, and the ESP32 sketch in `docs/bench-drive-a.md` (compile it if you can: `esp32:esp32:esp32`).
5. Start your file with "Would I order v1 as released? yes / no" and one sentence why. Write it as
   `audit/FINDINGS-B-readiness-<your name>-<date>.md` from `review/FINDINGS-TEMPLATE.md`. Don't edit design files.
   Codex: one pull request. ChatGPT or no push access: reply with the file's contents.
