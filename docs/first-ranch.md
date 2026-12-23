# Your first ranch: from boxes to a fenced herd

One path, in order. Written 2026-12-23. **What has been tried:** part 1 runs from a clean copy with a simulated herd (`tools/install_check.sh`, also run on GitHub for every change).
**Parts 2 and 3 have never been done with real boards.** Expect small faults there, and note each one here as you find it.

> [!WARNING]
> No collar has been on an animal. Part 5 is for later: read `SPEC.md` §7 first, and keep the herd inside a physical fence.

You need: a computer or small server with Docker, a Raspberry Pi 4 (or any Linux box) at the ranch, one board for the base radio (Wio Tracker L1 or Heltec
T096) and a Wio Tracker L1 for each collar.

## 1. The server (about 30 minutes)
```sh
git clone https://github.com/flyboy-byte/fencecraft && cd fencecraft/deploy
./make-env.sh                        # makes the passwords, in deploy/.env
docker compose up -d --build         # database and engine
curl http://127.0.0.1:8790/healthz   # {"ok":true}
```
- **Give it an https address.** Phones need https for alerts and for "my location". With a domain name pointed at the machine: set `OP_DOMAIN` in `.env` and
  add `--profile caddy` (not tried yet), or use the nginx example in [deploy/README.md](../deploy/README.md).
- **Log in** with the `OP_PASSWORD` line of `.env`. The map card says **Set up your ranch** and lists what is left. You can draw the pasture and mark the water
  now, before any hardware works.
- **Practise first, if you like:** `docker compose --profile sim up -d --build` adds a simulated herd. Do it on a separate copy: its cows and fences stay in
  the database.

## 2. The radios (about 10 minutes each, once)
Build, flash and pair on a desk: [tools/bench-pair.md](../tools/bench-pair.md). In short:
1. Make one ranch key and keep it in a password manager: `python3 -c "import secrets; print(secrets.token_hex(16))"`. Every radio on the ranch uses it.
2. Base radio: `tools/build_collar.sh base` for a Wio, or with `FC_BOARD=heltec_mesh_node_t096` in front for a T096. Copy the file on, then
   `python tools/bench_pair.py /dev/ttyACM0 --role base --record runs/bench/base1.jsonl`
3. Each collar: `tools/build_collar.sh`, then `--role collar --collar 1001`, the next `1002`, and so on. Write the number on the collar.

## 3. The base at the ranch (about 20 minutes)
On the Pi, with Docker installed and the base radio plugged in:
```sh
git clone https://github.com/flyboy-byte/fencecraft && cd fencecraft/deploy
ls -l /dev/serial/by-id/             # the radio's lasting name
cat > .env <<ENV
OP_ENGINE_URL=https://ranch.example.com
OP_AGENT_TOKEN=the OP_AGENT_TOKEN line from the server's .env
OP_RADIO_DEVICE=/dev/serial/by-id/the-name-you-saw
ENV
docker compose -f compose.pi.yml run --rm --build agent op-base-agent --check   # says what to fix
docker compose -f compose.pi.yml up -d                                          # when it says Ready
```
The base only connects outward, so Starlink and LTE work with no router changes. The app's pill turns to **Base online**.

## 4. The first collar
1. Switch it on outdoors, near the base. It joins the herd list by itself the first time the base hears it: allow 10 minutes.
2. **Herd → Check collars** confirms each number you type has reported since you started.
3. Walk away with it and watch its signal on its page. That is your real range.
4. Turn on **alerts for this phone** (More) and send the test.
5. With the collar on a post or in your hand, never on an animal: draw a small paddock round you, **Put the herd here now**, and wait for "running". Walk to
   the line and listen for the rising tone. Turn back; it should stop.

## 5. Before any animal
Not yet possible: the pulse board, the output transformer and the collar case are not proven. When they are: fit checks, water inside every paddock, a physical
fence round the herd, then the **training week** (Herd tab), sound only at first.

## When something is wrong
| You see | Do |
|---|---|
| "Base offline" | On the Pi: `docker compose -f compose.pi.yml stop`, then the `--check` line above. It names the fault |
| Base online, no collars | Same ranch key and network number on both? Collar outdoors? Is it within a few hundred metres for the first try? |
| A collar with no position | Give it open sky for 5 minutes. Its page says "Waiting for GPS" |
| "Fence not on every collar" | Normal for 1-2 report intervals (10-20 min). After that, look for the collar's last contact |
| Lost the app password | It is in `deploy/.env` on the server |

**Backups:** `deploy/backup.sh /some/folder` every night, and copy them off the machine. **Updates:** `git pull`, then the same `up -d --build`.
