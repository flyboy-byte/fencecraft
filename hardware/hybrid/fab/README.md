# Fab files — revision <letter>

Released <YYYY-MM-DD> at commit <sha>. Not ordered yet: re-releasing <letter> replaces this folder (`release.py`).
<When ordered, replace the line above with: Ordered <YYYY-MM-DD> from <fab>, order number <number>. These are the
exact uploaded files. From then on the letter is used for good.>

| File | What |
| --- | --- |
| `<name>-gerbers.zip` | Gerbers and drill |
| `<name>-bom.csv` | BOM as uploaded |
| `<name>-cpl.csv` | CPL as uploaded (Y negated, rotations from the measured table) |
| `not-fitted.md` | Unfitted parts and why |
| `drc.rpt` | DRC report on this exact board |

## Check table
| Check | Result |
| --- | --- |
| DRC | |
| Via-in-pad | |
| CPL rotation | |
| Pin-name | |
| Courtyard overlaps | |
| High-voltage clearances | |
| Copper-to-edge | |
| Diff against last audited files | |

Order remark used: "No substitutions: <parts>".
