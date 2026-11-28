/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Temporary muzzle / blast vertex RGB bumps (pool-capped).
 */
#include "engine/dynlight.h"

#include <string.h>

static DynLightWorld *g_active;

void dynlight_set_active(DynLightWorld *dl)
{
	g_active = dl;
}

DynLightWorld *dynlight_get_active(void)
{
	return g_active;
}

void dynlight_init(DynLightWorld *dl)
{
	memset(dl, 0, sizeof(*dl));
}

static DynLight *alloc_slot(DynLightWorld *dl)
{
	u16 i;
	DynLight *oldest = 0;
	u8 oldest_life = 255;

	for (i = 0; i < MAX_DYN_LIGHTS; i++) {
		if (!dl->lights[i].active) {
			return &dl->lights[i];
		}
		if (dl->lights[i].life < oldest_life) {
			oldest_life = dl->lights[i].life;
			oldest = &dl->lights[i];
		}
	}
	/* Steal soonest-to-expire slot so fire never hard-fails. */
	return oldest;
}

void dynlight_muzzle(DynLightWorld *dl, i16 x, i16 z)
{
	DynLight *L = alloc_slot(dl);
	if (!L) {
		return;
	}
	L->active = true;
	L->x = x;
	L->z = z;
	L->radius = 56;
	L->r = 90;
	L->g = 55;
	L->b = 20;
	L->life = 4;
}

void dynlight_explosion(DynLightWorld *dl, i16 x, i16 z)
{
	DynLight *L = alloc_slot(dl);
	if (!L) {
		return;
	}
	L->active = true;
	L->x = x;
	L->z = z;
	L->radius = 96;
	L->r = 120;
	L->g = 70;
	L->b = 30;
	L->life = 10;
}

void dynlight_tick(DynLightWorld *dl)
{
	u16 i;
	for (i = 0; i < MAX_DYN_LIGHTS; i++) {
		DynLight *L = &dl->lights[i];
		if (!L->active) {
			continue;
		}
		if (L->life > 0) {
			L->life--;
		}
		if (L->life == 0) {
			L->active = false;
		} else {
			/* Soft fade */
			L->r = (u8)((L->r * 7) / 8);
			L->g = (u8)((L->g * 7) / 8);
			L->b = (u8)((L->b * 7) / 8);
		}
	}
}

static i32 iabs16(i32 v)
{
	return v < 0 ? -v : v;
}

Rgb8 dynlight_apply(const DynLightWorld *dl, Rgb8 baked, i16 x, i16 z)
{
	u16 i;
	i32 r = baked.r;
	i32 g = baked.g;
	i32 b = baked.b;

	if (!dl) {
		return baked;
	}

	for (i = 0; i < MAX_DYN_LIGHTS; i++) {
		const DynLight *L = &dl->lights[i];
		i32 dx, dz, d, atten;
		if (!L->active || L->radius <= 0) {
			continue;
		}
		dx = iabs16((i32)x - L->x);
		dz = iabs16((i32)z - L->z);
		d = dx > dz ? dx + (dz >> 1) : dz + (dx >> 1);
		if (d >= L->radius) {
			continue;
		}
		atten = L->radius - d;
		r += (L->r * atten) / L->radius;
		g += (L->g * atten) / L->radius;
		b += (L->b * atten) / L->radius;
	}

	if (r > 255) r = 255;
	if (g > 255) g = 255;
	if (b > 255) b = 255;
	baked.r = (u8)r;
	baked.g = (u8)g;
	baked.b = (u8)b;
	return baked;
}
