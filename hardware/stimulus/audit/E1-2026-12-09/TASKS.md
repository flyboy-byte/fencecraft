# E1 tasks: the whole circuit, a theory pass

| ID | Question (answer with numbers) | Effort |
| --- | --- | --- |
| TK1 | Block by block (B1-B11): does each do what its reason in `gen_sch.py` says? Derive it; flag any block whose reason is wrong or missing | L |
| TK2 | Node voltages and currents in normal running (`board-a-guide.md`, the schematic notes): right, with tolerance? Any part over its voltage, current, power or pulse rating (datasheets)? | M |
| TK3 | Energy: cell to store (efficiency, charge time, peak cell current), the store's worst-case energy (OV cut 317-337 V, capacitor tolerance), and where the energy goes on a pulse and on a dump. Does the hardware alone keep the stored energy under the 1 J cap? | M |
| TK4 | Single faults: for each part, open and short (and drift for references and dividers). Which leave the store charged with nothing to drain it, fire without a FIRE edge, let the charger run past the OV cut, or exceed the energy cap? A table, worst first | L |
| TK5 | The safe states the design claims (ARM idle = no charge; loss of ARM or battery = dump; OV cut; FIRE accepted only after ARM stops): does each hold from the circuit alone, without firmware? | M |
| TK6 | Hidden assumptions: what does the circuit assume about T2, the collar's MCU, the cell, temperature and moisture that no document states? | S |
| TK7 | Which of E2-E12 (`ENGINEERING-AUDIT.md`) matter most for this circuit, and what should each look at that the list misses? | S |

Effort: S under 15 min, M 15-45 min, L longer.
