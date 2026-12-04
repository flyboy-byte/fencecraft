# Weather traces (F27)

Frozen weather a run can replay: `opsim --weather trace:NAME` or, in a ranch file, `[weather] season = "trace:NAME"`.
Format and header: `sim/opsim/cattle/weather.py` `read_trace`. A run's checkpoint records the file's hash and says so
on restore if the file changed.

| Trace | What | Source |
|---|---|---|
| `hot-clear` | clear heat wave | synthetic |
| `overcast-3d` | three overcast days | synthetic |
| `cold-no-charge` | below 0 C all day: no charging | synthetic |
| `wet-windy` | showers and strong wind | synthetic |

All four are **made up** to exercise the model. Real recorded weather (for a place and dates, `start` in UTC) is not
added yet; never fetch "today's" weather for a simulated date.
