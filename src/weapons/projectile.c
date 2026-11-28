/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Slow rocket-style projectile — pool-capped, explode on hit.
 */
#include "engine/weapons.h"
#include "engine/audio.h"
#include "engine/dynlight.h"

#include <psxgte.h>
#include <string.h>

#define ROCKET_SPEED   10
#define ROCKET_LIFE    90
#define ROCKET_RADIUS  10
#define ROCKET_DMG     55
#define BLAST_RADIUS   48
#define BLAST_DMG      35
#define MON_HIT_RAD    18

static i32 iabs32(i32 v) { return v < 0 ? -v : v; }

static i32 dist_approx_wz(i32 ax, i32 az, i32 bx, i32 bz)
{
	i32 dx = iabs32(ax - bx);
	i32 dz = iabs32(az - bz);
	return dx > dz ? dx + (dz >> 1) : dz + (dx >> 1);
}

void projectiles_init(ProjectileWorld *pw)
{
	memset(pw, 0, sizeof(*pw));
}

static void blast(
	EntityWorld *ew,
	Player *player,
	i32 cx,
	i32 cz,
	FxWorld *fx
)
{
	u16 i;
	/* Hurt monsters in radius. */
	for (i = 0; i < MAX_MONSTERS; i++) {
		Monster *m = &ew->monsters[i];
		i32 d;
		if (!m->active || m->state == MON_DEAD) {
			continue;
		}
		d = dist_approx_wz(m->x >> 12, m->z >> 12, cx, cz);
		if (d > BLAST_RADIUS) {
			continue;
		}
		m->health = (i16)(m->health - BLAST_DMG);
		if (m->health <= 0) {
			m->health = 0;
			m->state = MON_DEAD;
			m->state_t = 0;
		} else {
			m->state = MON_PAIN;
			m->state_t = 0;
		}
	}
	/* Mild self-splash if player stands in the blast. */
	{
		i32 d = dist_approx_wz(player->x >> 12, player->z >> 12, cx, cz);
		if (d < BLAST_RADIUS / 2 && player->health > 0) {
			player->health = (i16)(player->health - 8);
			if (player->health < 0) {
				player->health = 0;
			}
			player->flash = 6;
			audio_play_sfx(SFX_HURT);
		}
	}
	fx_burst(fx, (i16)(SCREEN_W / 2), (i16)(SCREEN_H / 2 - 20), 12);
	{
		DynLightWorld *dl = dynlight_get_active();
		if (dl) {
			dynlight_explosion(dl, (i16)cx, (i16)cz);
		}
	}
}

i16 weapon_rocket(ProjectileWorld *pw, EntityWorld *ew, const World *w, Player *player)
{
	u16 i;
	Projectile *slot = 0;
	(void)ew;
	(void)w;

	if (player->ammo < 5 || player->health <= 0) {
		return -1;
	}
	if (player->fire_cooldown > 0) {
		return -1;
	}

	for (i = 0; i < MAX_PROJECTILES; i++) {
		if (!pw->shots[i].active) {
			slot = &pw->shots[i];
			break;
		}
	}
	if (!slot) {
		return -1; /* pool full */
	}

	player->ammo = (i16)(player->ammo - 5);
	player->fire_cooldown = 28;
	player->flash = 4;

	slot->active = true;
	/* Spawn ~20 units ahead (isin/icos are 12-bit frac). */
	slot->x = player->x - (isin(player->yaw) * 20);
	slot->z = player->z + (icos(player->yaw) * 20);
	slot->yaw = player->yaw;
	slot->sector = player->sector;
	slot->life = ROCKET_LIFE;
	slot->speed = ROCKET_SPEED;
	slot->kind = 0;
	return 0;
}

void projectiles_tick(
	ProjectileWorld *pw,
	EntityWorld *ew,
	const World *w,
	Player *player,
	FxWorld *fx
)
{
	u16 i, m;
	for (i = 0; i < MAX_PROJECTILES; i++) {
		Projectile *p = &pw->shots[i];
		i32 wx, wz, dx, dz;
		i16 sec;
		bool hit = false;

		if (!p->active) {
			continue;
		}

		dx = -(isin(p->yaw) * p->speed) >> 12;
		dz = (icos(p->yaw) * p->speed) >> 12;
		wx = p->x >> 12;
		wz = p->z >> 12;
		sec = p->sector;

		/* Try move; if blocked by world, explode. */
		{
			i16 before = sec;
			i32 bx = wx, bz = wz;
			world_move_cylinder(w, &sec, &wx, &wz, dx, dz, ROCKET_RADIUS);
			if (wx == bx && wz == bz && (dx != 0 || dz != 0)) {
				hit = true;
			}
			(void)before;
		}
		p->x = wx << 12;
		p->z = wz << 12;
		p->sector = sec;

		/* Monster impact. */
		for (m = 0; m < MAX_MONSTERS && !hit; m++) {
			Monster *mon = &ew->monsters[m];
			i32 d;
			if (!mon->active || mon->state == MON_DEAD) {
				continue;
			}
			d = dist_approx_wz(mon->x >> 12, mon->z >> 12, wx, wz);
			if (d <= MON_HIT_RAD) {
				mon->health = (i16)(mon->health - ROCKET_DMG);
				if (mon->health <= 0) {
					mon->health = 0;
					mon->state = MON_DEAD;
					mon->state_t = 0;
				} else {
					mon->state = MON_PAIN;
					mon->state_t = 0;
				}
				hit = true;
			}
		}

		if (p->life > 0) {
			p->life--;
		}
		if (p->life == 0) {
			hit = true;
		}

		if (hit) {
			blast(ew, player, wx, wz, fx);
			audio_play_sfx(SFX_SHOTGUN); /* reuse punchy bang */
			p->active = false;
		}
	}
}
