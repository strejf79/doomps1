/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Doors (toggle portal) + elevators / lifts (floor + locked ceiling gap).
 */
#include "engine/doors.h"

#include <stdio.h>
#include <string.h>

#define EYE_HEIGHT 80
#define LIFT_SPEED 2
#define LIFT_WAIT  45

void movers_init(MoverWorld *mw, World *world)
{
	u16 i, j;
	u16 d = 0;
	u16 e = 0;

	memset(mw, 0, sizeof(*mw));
	for (i = 0; i < 512; i++) {
		mw->wall_portal_override[i] = -2;
	}

	for (i = 0; i < world->wall_count && d < MAX_DOORS; i++) {
		Wall *w = (Wall *)&world->walls[i];
		if (!(w->flags & WALL_FLAG_DOOR) || w->portal_to < 0) {
			continue;
		}
		mw->doors[d].active = true;
		mw->doors[d].open = false;
		mw->doors[d].wall_index = i;
		mw->doors[d].sector_a = -1;
		mw->doors[d].sector_b = w->portal_to;
		mw->doors[d].timer = 0;
		w->portal_to = -1;
		d++;
	}
	mw->door_count = d;

	/* Elevators: cook-tagged lift sectors first; fall back to mild demo lifts. */
	for (i = 0; i < world->sector_count && e < MAX_ELEVATORS; i++) {
		Sector *s = (Sector *)&world->sectors[i];
		Elevator *el;
		i16 high;
		i16 low;
		bool tagged = (s->elev != 0);

		if (!tagged && (i % 4) != 3) {
			continue;
		}

		high = s->floor_y;
		low = s->floor_y;
		for (j = 0; j < s->wall_count; j++) {
			const Wall *w = &world->walls[s->wall_begin + j];
			i16 dest = w->portal_to;
			i16 nf;
			if (dest < 0 || (u16)dest >= world->sector_count) {
				continue;
			}
			nf = world->sectors[dest].floor_y;
			if (nf < high) {
				high = nf; /* more elevated */
			}
			if (nf > low) {
				low = nf; /* lower platform */
			}
		}

		/* Need a real height delta; otherwise synthesize a short lift. */
		if (low <= high) {
			high = (i16)(s->floor_y - 32);
			low = s->floor_y;
		}

		el = &mw->elevators[e];
		el->active = true;
		el->sector = (i16)i;
		el->floor_high = high;
		el->floor_base = low;
		el->floor_cur = s->floor_y;
		/* Keep ceiling gap locked so rooms don't crush while the floor rides. */
		el->ceil_delta = (i16)(s->ceil_y - s->floor_y);
		el->ceil_base = s->ceil_y;
		el->dir = 0;
		el->wait = 0;
		e++;
	}
	mw->elev_count = e;
	printf("movers: %u doors, %u elevators\n", d, e);
}

static int near_wall(const Player *player, const Wall *w)
{
	i32 px = player->x >> 12;
	i32 pz = player->z >> 12;
	i32 mx = (w->x0 + w->x1) / 2;
	i32 mz = (w->z0 + w->z1) / 2;
	i32 dx = px - mx;
	i32 dz = pz - mz;
	if (dx < 0) dx = -dx;
	if (dz < 0) dz = -dz;
	return (dx + dz) < 48;
}

static int player_in_sector(const Player *player, const Sector *s)
{
	i32 px = player->x >> 12;
	i32 pz = player->z >> 12;
	return px >= s->min_x && px <= s->max_x && pz >= s->min_z && pz <= s->max_z;
}

static void elev_start(Elevator *el)
{
	if (el->dir != 0 || el->wait > 0) {
		return;
	}
	/* Prefer lower-on-use when sitting at the high stop (Doom lift feel). */
	if (el->floor_cur <= el->floor_high + 2) {
		el->dir = -1;
	} else {
		el->dir = 1;
	}
}

void movers_try_use(MoverWorld *mw, World *world, const Player *player)
{
	u16 i;

	for (i = 0; i < mw->door_count; i++) {
		Door *d = &mw->doors[i];
		Wall *w;
		if (!d->active || d->timer > 0) {
			continue;
		}
		w = (Wall *)&world->walls[d->wall_index];
		if (!near_wall(player, w)) {
			continue;
		}
		d->open = !d->open;
		if (d->open) {
			w->portal_to = d->sector_b;
		} else {
			w->portal_to = -1;
		}
		d->timer = 20;
		printf("door %u %s\n", i, d->open ? "OPEN" : "CLOSED");
		return;
	}

	/* Use near a lift-trigger linedef → start its portal sector's elevator. */
	for (i = 0; i < world->wall_count; i++) {
		const Wall *w = &world->walls[i];
		u16 e;
		if (!(w->flags & WALL_FLAG_LIFT) || !near_wall(player, w)) {
			continue;
		}
		for (e = 0; e < mw->elev_count; e++) {
			Elevator *el = &mw->elevators[e];
			if (!el->active) {
				continue;
			}
			if (w->portal_to == el->sector
				|| (player->sector == el->sector)
				|| near_wall(player, w)) {
				elev_start(el);
				printf("lift %u via linedef %u\n", e, i);
				return;
			}
		}
	}

	/* Standing on a platform: toggle. */
	for (i = 0; i < mw->elev_count; i++) {
		Elevator *el = &mw->elevators[i];
		const Sector *s;
		if (!el->active) {
			continue;
		}
		s = &world->sectors[el->sector];
		if (player_in_sector(player, s) || player->sector == el->sector) {
			elev_start(el);
			return;
		}
	}
}

void movers_tick(MoverWorld *mw, World *world)
{
	u16 i;

	for (i = 0; i < mw->door_count; i++) {
		if (mw->doors[i].timer > 0) {
			mw->doors[i].timer--;
		}
	}

	for (i = 0; i < mw->elev_count; i++) {
		Elevator *el = &mw->elevators[i];
		Sector *s;
		i16 step;

		if (!el->active) {
			continue;
		}
		s = (Sector *)&world->sectors[el->sector];

		if (el->wait > 0) {
			el->wait--;
			if (el->wait == 0) {
				/* After dwell at low, return up (Doom lift). */
				if (el->floor_cur >= el->floor_base - 2) {
					el->dir = 1;
				}
			}
			continue;
		}

		if (el->dir == 0) {
			continue;
		}

		step = (i16)(el->dir * LIFT_SPEED);
		el->floor_cur = (i16)(el->floor_cur - step);
		if (el->dir > 0 && el->floor_cur <= el->floor_high) {
			el->floor_cur = el->floor_high;
			el->dir = 0;
		} else if (el->dir < 0 && el->floor_cur >= el->floor_base) {
			el->floor_cur = el->floor_base;
			el->dir = 0;
			el->wait = LIFT_WAIT;
		}
		s->floor_y = el->floor_cur;
		s->ceil_y = (i16)(el->floor_cur + el->ceil_delta);
	}
}

void movers_ride_player(const World *world, Player *player)
{
	if (player->sector < 0 || (u16)player->sector >= world->sector_count) {
		return;
	}
	if (player->health <= 0) {
		return;
	}
	player->y = (world->sectors[player->sector].floor_y - EYE_HEIGHT) << 12;
}

i16 movers_effective_portal(const MoverWorld *mw, u16 wall_index, i16 map_portal)
{
	(void)mw;
	(void)wall_index;
	return map_portal;
}
