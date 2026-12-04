/*
 * A bank of OpenCollar collars for the Fencecraft world (F14, Codex #58 gates 1-3).
 *
 * Hosts OpenCollar's portable C application core, unchanged and built from the pinned checkout
 * (open-pasture/opencollar de11033, Apache-2.0; Monocypher CC0/BSD), one `struct app` per collar. Their host
 * store (tests/host/store_ram.c) keeps one global flash array, so each collar here owns a flash image that is
 * loaded before every call into its core and saved after: collars never share identities, boundaries or cue
 * budgets (Codex #58 F4). A power cut set on one collar cuts only that collar's next call.
 *
 * This file is Fencecraft's (GPL-3.0-or-later). It calls the core only through its public headers and
 * never reimplements its fence, cue or signature logic. `oc_sign` signs a test command with their canonical
 * form (wire_scan + wire_canonical) and Monocypher, so tests can make staged, wrong-identity and large-version
 * commands with the synthetic fixture key the upstream vectors publish.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "app.h"
#include "command.h"
#include "monocypher-ed25519.h"
#include "monocypher.h"
#include "store.h"
#include "store_ram.h"

/* OpenCollar's shipped settings (firmware/src/main.c at de11033) */
static const struct geofence_config defaults = {.warn_m = 5.0, .hysteresis_m = 1.0, .max_accuracy_m = 10.0};
static const struct cue_config cue_cfg = {
	.warn_freq_hz = 2730,
	.outside_freq_hz = 1000,
	.beep_ms = 300,
	.max_active_ms = 20000,
	.rest_ms = 30000,
	.outside_max_ms = 10000,
	.max_outside_cues = 3,
	.escape_cycle_limit = 3,
	.escape_cycle_window_ms = 24u * 60u * 60u * 1000u,
};

struct dev {
	struct app a;
	struct store_ram_image img;
	long cut_after; /* -1: none; else the next call cuts power after this many flash bytes */
	bool off;       /* power was cut: nothing runs until oc_reboot */
};

static struct dev *devs;
static int ndev;

/* The fields of one fix's result, as scalars: Python never sees the core's struct layout */
struct oc_fix_out {
	int32_t fenced, state, degraded, applied, cue_active, cue_kind, freq_hz, volume, duration_ms;
	int32_t mode, armed, enforcement_off, pulse_cutoff, escape_cycles, outside_cues, nearest_ring;
	uint32_t version, applied_version;
	double margin_m;
};

static bool in(int i)
{
	if (i < 0 || i >= ndev || devs[i].off) {
		return false;
	}
	store_ram_load(&devs[i].img);
	if (devs[i].cut_after >= 0) {
		store_ram_cut_after(devs[i].cut_after);
	}
	return true;
}

static void out(int i)
{
	devs[i].off = store_ram_is_cut();
	devs[i].cut_after = -1;
	store_ram_save(&devs[i].img);
}

int oc_bank_create(int n)
{
	free(devs);
	devs = calloc((size_t)n, sizeof(*devs));
	if (!devs) {
		ndev = 0;
		return -1;
	}
	ndev = n;
	for (int i = 0; i < n; i++) {
		store_ram_reset();
		store_ram_save(&devs[i].img);
		devs[i].cut_after = -1;
	}
	return 0;
}

void oc_bank_destroy(void)
{
	free(devs);
	devs = NULL;
	ndev = 0;
}

/* Power on (first boot or after a cut): the core mounts its own flash and enforces what it holds */
int oc_reboot(int i, int64_t now_ms)
{
	if (i < 0 || i >= ndev) {
		return -1;
	}
	devs[i].off = false;
	store_ram_load(&devs[i].img);
	store_ram_reboot(); /* drops an unfinished entry, as a mount would */
	app_init(&devs[i].a, &cue_cfg, &defaults);
	app_boot(&devs[i].a, now_ms);
	out(i);
	return 0;
}

/* One console line (provision, status, rearm, boundary, config); reply NUL-terminated. -1: collar off */
int oc_line(int i, const char *line, int64_t now_ms, char *reply, int cap)
{
	if (!in(i)) {
		return -1;
	}
	app_line(&devs[i].a, line, strlen(line), false, now_ms, reply, (size_t)cap);
	out(i);
	return 0;
}

/* A downloaded boundary command: its reject code (0 = none); the ack's status, version and code. -1: off */
int oc_boundary(int i, const char *wire, int64_t now_ms, int32_t *ack_status, uint32_t *ack_version,
		int32_t *ack_code)
{
	struct slot_ack ack;
	bool have = false;

	if (!in(i)) {
		return -1;
	}
	enum reject_code code = app_boundary(&devs[i].a, wire, strlen(wire), now_ms, &ack, &have);

	out(i);
	*ack_status = have ? ack.status : -1;
	*ack_version = have ? ack.version : 0;
	*ack_code = have ? ack.code : -1;
	return (int)code;
}

/* One GNSS fix: degrees, accuracy in metres, UTC seconds, uptime milliseconds. -1: off */
int oc_fix(int i, double lat, double lon, double accuracy_m, int valid, int has_time, int64_t utc, int64_t now_ms,
	   struct oc_fix_out *o)
{
	if (!in(i)) {
		return -1;
	}
	struct app_fix_in f = {.valid = valid != 0, .lat = lat, .lon = lon, .accuracy_m = accuracy_m,
			       .has_time = has_time != 0, .utc = utc};
	struct app_fix_out r = app_fix(&devs[i].a, &f, now_ms);
	const struct cue *c = &devs[i].a.cue;

	out(i);
	memset(o, 0, sizeof(*o));
	o->fenced = r.fenced;
	o->version = r.version;
	o->state = r.r.state;
	o->degraded = r.r.degraded;
	o->margin_m = r.r.margin_m;
	o->nearest_ring = r.r.nearest_ring;
	o->applied = r.applied;
	o->applied_version = r.applied ? r.ack.version : 0;
	o->cue_active = r.cmd.active;
	o->cue_kind = r.cmd.active ? (int32_t)r.cmd.kind : 0;
	o->freq_hz = r.cmd.freq_hz;
	o->volume = r.cmd.volume;
	o->duration_ms = r.cmd.duration_ms;
	o->mode = c->mode;
	o->armed = c->armed;
	o->enforcement_off = c->enforcement_off;
	o->pulse_cutoff = c->pulse_cutoff;
	o->escape_cycles = c->escape_cycles;
	o->outside_cues = c->outside_cues;
	return 0;
}

/* The next call on collar i cuts its power after n flash bytes */
void oc_cut_after(int i, long n)
{
	if (i >= 0 && i < ndev) {
		devs[i].cut_after = n;
	}
}

int oc_is_off(int i)
{
	return i >= 0 && i < ndev && devs[i].off;
}

/* The collar's whole flash image (what survives a power cut), for a checkpoint */
int oc_store_size(void)
{
	return (int)sizeof(struct store_ram_image);
}

int oc_store_export(int i, uint8_t *buf, int cap)
{
	if (i < 0 || i >= ndev || cap < (int)sizeof(struct store_ram_image)) {
		return -1;
	}
	memcpy(buf, &devs[i].img, sizeof(struct store_ram_image));
	return (int)sizeof(struct store_ram_image);
}

int oc_store_import(int i, const uint8_t *buf, int len)
{
	if (i < 0 || i >= ndev || len != (int)sizeof(struct store_ram_image)) {
		return -1;
	}
	memcpy(&devs[i].img, buf, sizeof(struct store_ram_image));
	return 0;
}

struct sha_ctx {
	uint8_t *buf;
	size_t n, cap;
	bool over;
};

static void collect(void *ctx, const uint8_t *p, size_t n)
{
	struct sha_ctx *c = ctx;

	if (c->n + n > c->cap) {
		c->over = true;
		return;
	}
	memcpy(c->buf + c->n, p, n);
	c->n += n;
}

/* Test signing: the Ed25519 signature (64 bytes) over the command's canonical form, by their own code. A wire
 * without `sig` is fine: the canonical form leaves it out anyway. 0, or a reject code / -1. */
int oc_sign(const uint8_t seed[32], const char *wire, uint8_t sig[64])
{
	static uint8_t canon[16384];
	struct wire_scan sc;
	struct sha_ctx c = {.buf = canon, .cap = sizeof(canon)};
	uint8_t secret[64], pub[32], s[32];

	enum reject_code code = wire_scan(wire, strlen(wire), &sc);
	if (code != REJECT_NONE) {
		return (int)code;
	}
	wire_canonical(wire, &sc, collect, &c);
	if (c.over) {
		return -1;
	}
	memcpy(s, seed, 32);
	crypto_ed25519_key_pair(secret, pub, s);
	crypto_ed25519_sign(sig, secret, canon, c.n);
	crypto_wipe(secret, sizeof(secret));
	return 0;
}
