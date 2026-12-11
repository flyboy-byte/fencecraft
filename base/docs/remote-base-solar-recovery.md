# Power and recovery for a remote ranch base

PROPOSED (Codex), 2026-12-11, main `4dd7e19`. Uses NASA POWER daily irradiance for 2016–2025 near three candidate-market towns. No measured Fencecraft base load, panel installation or ranch energy history.

A small change in continuous load can change the order of the mast's power system. Choose the radio, host and modem at a powered site, then measure the complete box before quoting a solar installation. A remote base also needs to restart cleanly after the battery reaches its disconnect threshold.

## Regional power sensitivity

Each 1 W continuous is 24 Wh per day. The daily energy model uses NASA POWER `ALLSKY_SFC_SW_DWN`, a horizontal irradiance estimate in kWh/m²/day. It multiplies numeric peak-sun-hour equivalents by panel watts and an illustrative 65% net conversion factor. Usable battery is 80% of nominal Wh and starts full on the first day. The equation is `today remaining = clamp(yesterday remaining + modeled solar - 24 × load, 0, usable capacity)`.

| Continuous load | Panel | Nominal battery | Modeled days with unmet daily energy, Amarillo / Clovis / Midland | Lowest modeled usable balance, same order |
|---:|---:|---:|---:|---:|
| 5 W | 100 W | 450 Wh | 0 / 0 / 0 | 143 / 154 / 208 Wh |
| 5 W | 100 W | 300 Wh | 0 / 0 / 0 | 23 / 34 / 88 Wh |
| 8 W | 100 W | 720 Wh | 35 / 3 / 0 | 0 / 0 / 31 Wh |
| 8 W | 150 W | 720 Wh | 0 / 0 / 0 | 214 / 231 / 312 Wh |
| 8 W | 150 W | 450 Wh | 1 / 0 / 0 | 0 / 15 / 96 Wh |

There are 3,653 days per site. December–February mean horizontal peak-sun-hour equivalents were 3.30 / 3.53 / 3.69. The dimmest overlapping three-day period for all three points started 2017-01-13, with totals equivalent to 2.20 / 2.37 / 3.20 sun-hours across all three days. Repeating the 8 W / 150 W / 720 Wh configuration with a 50% net factor produces 1 / 0 / 0 deficit days. These are energy-deficit days from the simplified model, not measured outages. The daily step can hide overnight failures. Module tilt, local shading, snow or dirt, battery temperature and ageing are unmodeled. The locations are regional examples and do not capture a specific mast. [NASA POWER daily API](https://power.larc.nasa.gov/docs/services/api/temporal/daily/)

**Recovery matters as much as autonomy.** With the separate illustrative design case of 2.5 peak sun-hours/day and 65% net, a 100 W panel delivers 162.5 Wh/day. A 5 W load uses 120 Wh/day and leaves 42.5 Wh/day for recovery. Replacing a 360 Wh deficit while still running then takes roughly 8.5 such days. At 8 W the same panel supplies less than the ongoing 192 Wh/day. A larger battery can delay loss of service and still leave the system unable to recover under that weather and load. Choose a recovery requirement as well as a nominal reserve.

## Two different measurements at commissioning

- **Energy.** Meter at the battery or equivalent DC input upstream of conversion. Use normal connected operation, a WAN outage, modem reconnect, backlog transfer, and a restart. Integrate the complete box over a representative day. Measure the proposed install's solar harvest and available battery energy after temperature derating. Set an explicit recharge target after a bad-weather interval.
- **Power delivery.** Capture cold-start and modem attach demand with the actual regulator, long leads and attached storage. A 5 W average gives no guarantee of successful peaks near battery cutoff. Check the particular host's supply and USB current limits. Raspberry Pi documents 1.2 A total for Pi 4 USB peripherals and a 600 mA limit for a Pi 5 on a 3 A supply, versus 1.6 A on a qualifying 5 A supply. A Pi 5 substituted into the same power setup can give peripherals less current. Specify the supply and peripheral topology as part of the site BOM. [Raspberry Pi supply documentation](https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc)

**Remote restart test.** With a controlled low-voltage source and the field box disconnected from livestock operation, reproduce supply cutoff, slow recovery toward the restart threshold, and several interrupted restarts. Record whether the modem, radio and storage all come back and whether total load collapses the recovered supply. Repeat with weak WAN conditions, then verify someone can restore service at the box using the intended power and connector layout. Have the installer confirm the selected battery, charge protection and restart characteristics for actual site conditions. This complements the data-path outage trials in the shared backhaul review.

## Reproduce the weather comparison

Python 3, from any scratch directory. The script reads public data without a key. POWER can revise data and missing values are rejected.

```python
from statistics import mean
import json
from urllib.parse import urlencode
from urllib.request import urlopen

sites = {"Amarillo": (35.22, -101.83), "Clovis": (34.4, -103.2), "Midland": (32, -102.08)}
for site, (lat, lon) in sites.items():
    parameter = "ALLSKY_SFC_SW_DWN"
    query = urlencode(dict(parameters=parameter, community="RE", latitude=lat,
                           longitude=lon, start=20160101, end=20251231, format="JSON"))
    endpoint = "https://power.larc.nasa.gov/api/temporal/daily/point"
    with urlopen(f"{endpoint}?{query}", timeout=30) as response:
        days = sorted(json.load(response)["properties"]["parameter"][parameter].items())
    assert len(days) == 3653 and all(value >= 0 for _, value in days)
    print(site, mean(v for d, v in days if d[4:6] in {"12", "01", "02"}))
    print("Lowest three-day sun:", min((sum(v for _, v in days[i:i+3]), days[i][0])
                                    for i in range(len(days) - 2)))
    cases = [(5, 100, 450, .65), (5, 100, 300, .65), (8, 100, 720, .65),
             (8, 150, 720, .65), (8, 150, 450, .65), (8, 150, 720, .50)]
    for watts, panel, nominal_wh, net in cases:
        capacity = storage = lowest = .8 * nominal_wh
        deficit_days = 0
        for _, irradiance in days:
            remaining = storage + panel * irradiance * net - watts * 24
            deficit_days += remaining < 0
            storage = max(0, min(capacity, remaining))
            lowest = min(lowest, storage)
        print(watts, panel, nominal_wh, net, deficit_days, round(lowest))
```
