# Your first ranch: from boxes to a fenced herd

One path, in order. Written 2026-12-23. **What has been tried:** part 1 runs from a clean copy with a simulated herd (`tools/install_check.sh`, also run on GitHub for every change).
**Parts 2 and 3 have never been done with real boards.** Expect small faults there, and note each one here as you find it.

> [!WARNING]
> No collar has been on an animal. Part 5 is for later: read `SPEC.md` §7 first, and keep the herd inside a physical fence.

For part 1 alone, use a computer with Git, Python 3, Docker with Compose v2 and curl. You can try the app without any boards.
For the later steps you also need a Raspberry Pi 4 (or any Linux box) at the ranch, one board for the base radio
(Wio Tracker L1 or Heltec T096) and a Wio Tracker L1 for each collar.

## 1. The server (about 30 minutes)

On the server, run these commands in a terminal. Stay in `fencecraft/deploy` for the rest of part 1.

```sh
git clone https://github.com/flyboy-byte/fencecraft && cd fencecraft/deploy
./make-env.sh
```

If setup fails, stop here. Install any missing tools and retry `./make-env.sh`. If an older version left
a blank password on a brand-new install, move that unused `.env` aside first. Keep an existing ranch’s credentials.

Keep `.env` private. It holds the app password and the credentials the base and database use.

### Choose which ranch to start

**For your own ranch**, run this and skip to the health check.

```sh
docker compose up -d --build
```

**To practise first**, run this instead, before you have a working ranch on this server.

```sh
docker compose -p practice --profile sim up -d --build
```

Keep `-p practice` every time you manage the simulator. A second copy of the files alone still uses the same
database by default. Both ranches need port 8790, so run only one at a time.

### Check the server and log in

```sh
curl -fsS http://127.0.0.1:8790/healthz
```

Wait for `{"ok":true}`. If the connection fails just after startup, give it a few seconds and repeat the check.
If it keeps failing, run `docker compose ps` and `docker compose logs --tail=50 db engine`.
For practice, replace `docker compose` in both commands with `docker compose -p practice --profile sim`.

On the server itself, open **http://127.0.0.1:8790/** in a browser. The health check address only shows server status.
On a phone or another computer, use the HTTPS address below. For the owner, leave Username blank and enter the value after `OP_PASSWORD=` in `.env`.

- **Empty ranch.** Expect **Base offline** and **0 head**. **Set up your ranch** shows the next step. You can start
  mapping now. Under **Fence → + Draw a paddock**, name it, tap the corners on the map and choose **Save paddock**.
  Then choose **+ Water**, tap the water source, name it and choose **Save mark**.
- **Practice.** Watch **Herd** as collars check in. Positions can arrive later. Check the individual positions and
  **Fence → Which collars?** before relying on the map summary. When finished, close the practice app and run
  `docker compose -p practice --profile sim down`. This keeps the practice data separate. Start your own ranch
  with the first `up` command above, repeat the health check and reopen the app.

### Give someone their own login

On a private ranch, sign in as the owner. Open **More → Manage logins**. Give each person a unique
username and a separate password of at least 15 characters. Share it privately. No email is needed.

| Access | What they can do |
|---|---|
| Viewer | Read the ranch, including locations, animal notes and data exports. |
| Hand | Viewer access plus animal records, fit checks, paddock notes and grass readings, alert acknowledgments and moving the herd between adjoining saved paddocks. |
| Owner | Everything, including drawing lanes, changing collar settings or fence participation, phone subscriptions, training and logins. |

Choose **Remove** to end that login on every device at the next server request. To replace a password
or change access, remove and recreate the login. **Log out everywhere** ends existing sessions for
everyone. Data someone already viewed or downloaded cannot be recalled. Named logins do not save
the offline ranch snapshot. Keep backups private. When restoring an older backup, keep remote access
closed until you have logged out all devices and reviewed the restored logins for former staff.

### Connect a phone or another computer

By default the app is only reachable from the server itself. On your phone, `127.0.0.1` means the phone itself.
Use HTTPS for phone alerts and “my location”. For the Caddy option (untested), point a domain name at the server,
make ports 80 and 443 reachable, and set `OP_DOMAIN` in `.env` to the hostname, such as `ranch.example.com`.
For your own ranch run `docker compose --profile caddy up -d --build`, then open `https://ranch.example.com/`
using your hostname. Alternatively, see the nginx example in [deploy/README.md](../deploy/README.md).

When you finish part 1, run `cd ..` to return to the repository root for the radio commands.

## 2. The radios (about 10 minutes each, once)
Build, flash and pair on a desk: [tools/bench-pair.md](../tools/bench-pair.md). In short:
1. Make one ranch key and keep it in a password manager: `python3 -c "import secrets; print(secrets.token_hex(16))"`. Every radio on the ranch uses it.
2. Base radio: `tools/build_collar.sh base` for a Wio, or with `FC_BOARD=heltec_mesh_node_t096` in front for a T096. Copy the file on, then
   `python tools/bench_pair.py /dev/serial/by-id/the-name-you-saw --role base --record runs/bench/base1.jsonl`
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

## If the server dies
**Before:** run `deploy/backup.sh /some/folder` every night and copy the files off the machine. Copy `deploy/.env` once too, somewhere private: it holds the passwords.

**After,** on the new machine, from `fencecraft/deploy`:
1. Clone as in part 1 and put the old `.env` back. (No copy? Run `./make-env.sh`, then give the base the new `OP_AGENT_TOKEN`.)
2. `./restore.sh /some/folder/openpasture-....dump`
3. If the server's address changed, change `OP_ENGINE_URL` on the base.
4. Open the app. It asks **Where is the herd now?** Under Fence, send the herd the paddock it is in **today**, not the one in the backup.
5. Check groups and the collar settings: they are as they were at the backup.

Collars go on fencing the whole time. Until step 4 the engine sends them nothing and no move or rotation runs, because the backup's fence may be one the herd has left, and a cow outside her
fence gets no warning. Anything that happened between the backup and the crash is lost, except what the base hadn't sent yet. Tried with a simulated herd: `tools/restore_check.sh`.

**Updates:** Follow the [real ranch update steps](../deploy/README.md#looking-after-it).
