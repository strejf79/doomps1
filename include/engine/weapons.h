/*
 * Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
 * Hitscan + pool-capped projectiles.
 */
#ifndef ENGINE_WEAPONS_H
#define ENGINE_WEAPONS_H

#include "engine/entities.h"
#include "engine/fx.h"
#include "engine/player.h"
#include "engine/types.h"
#include "engine/world.h"

#define MAX_PROJECTILES 8

typedef struct Projectile {
	bool active;
	i32 x, z;       /* 16.12 world */
	i16 yaw;
	i16 sector;
	i16 life;       /* ticks remaining */
	i16 speed;      /* world units / tick */
	u8  kind;       /* 0 rocket */
} Projectile;

typedef struct ProjectileWorld {
	Projectile shots[MAX_PROJECTILES];
} ProjectileWorld;

void projectiles_init(ProjectileWorld *pw);
void projectiles_tick(ProjectileWorld *pw, EntityWorld *ew, const World *w, Player *player, FxWorld *fx);

/* Hitscan (also declared in entities.h for legacy includes). */
i16 weapon_hitscan(EntityWorld *ew, const World *w, Player *player);
i16 weapon_shotgun(EntityWorld *ew, const World *w, Player *player);
i16 weapon_chaingun(EntityWorld *ew, const World *w, Player *player);
i16 weapon_rocket(ProjectileWorld *pw, EntityWorld *ew, const World *w, Player *player);

#endif /* ENGINE_WEAPONS_H */
