/* Pearl Harbor air raid (Tim, 14 Dec 2026: "the player uses the Thompson gun; no enemy bots; the targets are
 * Japanese planes making repeated strafing sweeps over the tarmac"). A map opts in with one info_ph_airraid point
 * entity (dod_ph_hickam has it); the ph_airraid cvar turns the mode off.
 *
 * The planes are the cinematic's 8-direction aircraft cards (sprites/ph_aircraft_{zero,val,kate}_8dir.spr) on a
 * point edict each, flown here rather than on film rails. Their strafing follows the long cut's air_action.py
 * (pearl-harbor-long-claude/tools/pearl_harbor): short tracer streams forward and down, dirt puffs walking along
 * the ground ahead of the aircraft; here the rounds are real traces and hurt whatever they hit.
 *
 *   Zero (A6M)    fighter: strafes, fast, light
 *   Val  (D3A)    dive bomber: dives on a player, strafes on the way down, drops one bomb at the bottom
 *   Kate (B5N)    level bomber: higher, slower, tougher, lays a stick of three bombs along its run
 *
 * Each plane flies straight runs across the arena (the circle info_ph_airraid gives, under its ceiling): it picks
 * a living Allies player, comes in high from the edge, dives to strafing height, fires through the lane, climbs out
 * past the far edge, turns unseen and comes back for the next run. The player shoots it down: Thompson rounds hit
 * the plane's box (it is SOLID_BBOX and takes damage), sparks show the hits, a downed plane trails smoke, falls and
 * blows up where it lands. Waves escalate: more planes, more types, faster, tougher, more runs each.
 *
 *   ph_airraid 1          the mode on maps with an arena (0 off)
 *   ph_raid_maxplanes 6   planes at once at most (each is one edict)
 *   ph_raid_log 1         console lines for runs, hits, kills and waves (the Dolphin probes read them)
 *   ph_raid_cards 3       3 = own card per kind, 1 = the Zero card for every kind
 *   ph_raid_autogun 0     probes only: 1 the defender aims the Thompson at the nearest aircraft and fires,
 *                         2 he takes the nearest ph_aa_gun and fires that
 *   ph_raid_waves 8       waves in a raid (0: endless); then the score screen, and a new raid after 20 s
 *   ph_raid_startwave 1   probes: the first wave of a raid
 *   ph_raid_tracers 1     TE_TRACER streaks for guns and strafing (0: none)
 *   ph_probe_cpwalk 0     probes, with ph_airraid 0: set the human down on each control point in turn
 *   ph_probe_fires 0      probes: a bomb on each Battleship Row deck and one in the harbour as the raid starts
 * Maps: dod_ph_hickam (tools/ph_gameplay/build_hickam_map.py) and dod_ph_battleshiprow (the film's Battleship Row
 * stage, tools/ph_gameplay/build_battleshiprow_map.py). ph_aa_gun entities are manned .50 cal AA guns.
 */
#include "extdll.h"
#include "util.h"
#include "cbase.h"
#include "player.h"
#include "weapons.h"
#include "gamerules.h"
#include "dod_runtime.h"
#include "dod_bot.h"
#include "dod_game.h"
#include "dod_weapons.h"
#include "dod_airraid.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static cvar_t ph_airraid = { "ph_airraid", "1", FCVAR_SERVER };
static cvar_t ph_raid_maxplanes = { "ph_raid_maxplanes", "6", FCVAR_SERVER };
static cvar_t ph_raid_log = { "ph_raid_log", "1", FCVAR_SERVER };
/* Automated Dolphin probes only (no pad in the capture): the local defender aims at the nearest aircraft in sight and
 * fires the Thompson it holds. Real rounds through the weapon's own Fire(); only the aim and the trigger are scripted. */
static cvar_t ph_raid_autogun = { "ph_raid_autogun", "0", FCVAR_SERVER };
/* 3: each kind its own card. 1: every kind flies the Zero card (scaled per kind), the fallback for an engine
 * without the texture-region alignment fix (there the Val and Kate cards drew as striped garbage). */
static cvar_t ph_raid_cards = { "ph_raid_cards", "3", FCVAR_SERVER };
/* A raid is ph_raid_waves waves (0: endless). After the last wave the score screen shows, then a new raid starts. */
static cvar_t ph_raid_waves = { "ph_raid_waves", "8", FCVAR_SERVER };
static cvar_t ph_raid_startwave = { "ph_raid_startwave", "1", FCVAR_SERVER };	/* probes: begin at this wave */
static cvar_t ph_probe_cpwalk = { "ph_probe_cpwalk", "0", FCVAR_SERVER };
static cvar_t ph_probe_fires = { "ph_probe_fires", "0", FCVAR_SERVER };	/* probes: bomb the battleship decks as the raid starts */
static cvar_t ph_raid_tracers = { "ph_raid_tracers", "1", FCVAR_SERVER };

#define RAID_MAX_PLANES 8

enum RaidKind { RAID_ZERO = 0, RAID_VAL, RAID_KATE, RAID_KINDS };

struct RaidKindDef {
	const char *name;
	const char *sprite;
	float health;		/* Thompson rounds are 24 */
	float speed;		/* units per second on a run */
	float alt_high, alt_low;	/* entry height, attack height above the tarmac */
	float gun_damage;	/* per round that hits a player; 0 = no guns */
	int bombs;		/* bombs per run */
	float scale;		/* card scale: the 128 px views at about a real wingspan */
};

static const RaidKindDef g_kinds[RAID_KINDS] = {
	{ "Zero", "sprites/ph_aircraft_zero_8dir.spr", 72.0f, 1500.0f, 1700.0f, 300.0f, 9.0f, 0, 3.4f },
	{ "Val", "sprites/ph_aircraft_val_8dir.spr", 96.0f, 1300.0f, 2300.0f, 380.0f, 7.0f, 1, 3.6f },
	{ "Kate", "sprites/ph_aircraft_kate_8dir.spr", 132.0f, 1050.0f, 1500.0f, 900.0f, 0.0f, 3, 4.0f },
};

static const char *const RAID_SND_FLYBY = "ambience/fd_flyby1.wav";
static const char *const RAID_SND_GUNS = "weapons/mg34_shoot.wav";
static const char *const RAID_SND_CRASH = "ambience/flybycrash.wav";
static const char *const RAID_SND_BOMB = "weapons/explode3.wav";
static const char *const RAID_SND_SIREN = "ambience/siren.wav";

struct RaidArena {
	int present;
	Vector center;
	float radius, ceiling, floor;
};

enum RaidPhase { RAID_WAIT_PLAYER = 0, RAID_INTERMISSION, RAID_WAVE, RAID_OVER };

static struct {
	RaidArena arena;
	RaidPhase phase;
	int wave;
	int to_spawn;		/* planes of this wave still to launch */
	float next_spawn, next_phase, wave_end;
	int downed_total, downed_wave, launched_wave;
	int launched_total, deaths;		/* this raid: planes sent, defenders killed */
	unsigned char was_alive[33];		/* per client: alive last think, for counting deaths */
	EHANDLE planes[RAID_MAX_PLANES];
	int registered;
	int precached;
	float next_status, next_score;
} g_raid;

static int RaidLog( void )
{
	return CVAR_GET_FLOAT( "ph_raid_log" ) != 0.0f;
}

static float RaidSmooth( float a )
{
	if( a <= 0.0f ) return 0.0f;
	if( a >= 1.0f ) return 1.0f;
	return a * a * ( 3.0f - 2.0f * a );
}

static float RaidClampF( float v, float lo, float hi )
{
	return v < lo ? lo : ( v > hi ? hi : v );
}

/* How far from p along d (unit, xy) to the arena circle. p inside the circle. */
static float RaidToEdge( const Vector &p, const Vector &d )
{
	const float px = p.x - g_raid.arena.center.x, py = p.y - g_raid.arena.center.y;
	const float b = px * d.x + py * d.y;
	const float c = px * px + py * py - g_raid.arena.radius * g_raid.arena.radius;
	const float disc = b * b - c;
	return disc > 0.0f ? -b + sqrtf( disc ) : 0.0f;
}

/* Living, playing Allies humans (bots are off in the raid, but never aim at one). */
static int RaidTargets( CBasePlayer **out, int max )
{
	int n = 0;
	for( int i = 1; i <= gpGlobals->maxClients && n < max; i++ ) {
		CBasePlayer *p = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if( !p || !p->IsPlayer() || !p->IsAlive() || p->IsObserver() || p->pev->deadflag != DEAD_NO )
			continue;
		if( DodGC_PlayerTeam( p ) != DOD_TEAM_ALLIES )
			continue;
		out[n++] = p;
	}
	return n;
}

/* Centre prints go out as the engine's own svc_centerprint: the lean GameCube client HUD swallows the TextMsg
 * user message (cl_dll/hud.cpp GC_MsgFunc_Presentation), but the engine draws svc_centerprint itself. */
static void RaidCenter( CBasePlayer *pl, const char *text )
{
	if( pl && pl->edict() && !FNullEnt( pl->edict() ))
		CLIENT_PRINTF( pl->edict(), print_center, text );
}

static void RaidCenterAll( const char *text )
{
	for( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pl = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if( pl && pl->IsNetClient( ))
			RaidCenter( pl, text );
	}
}

static void RaidSmoke( const Vector &o, int scale, int rate )
{
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, o );
		WRITE_BYTE( TE_SMOKE );
		WRITE_COORD( o.x );
		WRITE_COORD( o.y );
		WRITE_COORD( o.z );
		WRITE_SHORT( g_sModelIndexSmoke );
		WRITE_BYTE( scale );
		WRITE_BYTE( rate );
	MESSAGE_END();
}

static void RaidExplosion( const Vector &o, int scale )
{
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, o );
		WRITE_BYTE( TE_EXPLOSION );
		WRITE_COORD( o.x );
		WRITE_COORD( o.y );
		WRITE_COORD( o.z );
		WRITE_SHORT( g_sModelIndexFireball );
		WRITE_BYTE( scale );
		WRITE_BYTE( 15 );
		WRITE_BYTE( TE_EXPLFLAG_NONE );
	MESSAGE_END();
}

static void RaidTracer( const Vector &a, const Vector &b )
{
	/* the GameCube renderer draws these since the engine tracer fix of 2026-12-15 (before it, no tracer drew at all) */
	if( CVAR_GET_FLOAT( "ph_raid_tracers" ) == 0.0f )
		return;
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, a );
		WRITE_BYTE( TE_TRACER );
		WRITE_COORD( a.x );
		WRITE_COORD( a.y );
		WRITE_COORD( a.z );
		WRITE_COORD( b.x );
		WRITE_COORD( b.y );
		WRITE_COORD( b.z );
	MESSAGE_END();
}

static void RaidStreaks( const Vector &o, int count, int speed )
{
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, o );
		WRITE_BYTE( TE_STREAK_SPLASH );
		WRITE_COORD( o.x );
		WRITE_COORD( o.y );
		WRITE_COORD( o.z );
		WRITE_COORD( 0 );
		WRITE_COORD( 0 );
		WRITE_COORD( 1 );
		WRITE_BYTE( 4 );	/* palette: dirt */
		WRITE_SHORT( count );
		WRITE_SHORT( speed );
		WRITE_SHORT( speed / 2 );
	MESSAGE_END();
}

/* Fires on the ships and hangars. A bomb, a crash or a lucky strafing burst that lands on a deck or a roof
 * (anything well above the arena floor) leaves it burning: flames flicker and black smoke rolls off for half a
 * minute. The spots live here on the server and go out as tempents, so they cost no entities. */
#define RAID_MAX_FIRES 10
static struct { Vector at; float until, next_flame, next_smoke; int big; } g_fires[RAID_MAX_FIRES];
static int g_fires_started;

static void RaidFlame( const Vector &o, int scale )
{
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, o );
		WRITE_BYTE( TE_EXPLOSION );
		WRITE_COORD( o.x );
		WRITE_COORD( o.y );
		WRITE_COORD( o.z );
		WRITE_SHORT( g_sModelIndexFireball );
		WRITE_BYTE( scale );
		WRITE_BYTE( 12 );
		WRITE_BYTE( TE_EXPLFLAG_NOSOUND | TE_EXPLFLAG_NODLIGHTS | TE_EXPLFLAG_NOPARTICLES );
	MESSAGE_END();
}

static void RaidSparks( const Vector &o )
{
	MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, o );
		WRITE_BYTE( TE_SPARKS );
		WRITE_COORD( o.x );
		WRITE_COORD( o.y );
		WRITE_COORD( o.z );
	MESSAGE_END();
}

static const char *RaidStructureName( const Vector &at )
{
	return strstr( STRING( gpGlobals->mapname ), "battleship" ) ? "ship" : "hangar";
}

static void RaidStartFire( const Vector &at, float secs, int big )
{
	const float now = gpGlobals->time;
	int slot = -1;
	float soonest = 1e9f;
	for( int i = 0; i < RAID_MAX_FIRES; i++ ) {
		/* a hit next to a fire feeds it rather than starting another */
		if( g_fires[i].until > now && ( g_fires[i].at - at ).Length() < 160.0f ) {
			if( g_fires[i].until < now + secs )
				g_fires[i].until = now + secs;
			g_fires[i].big |= big;
			return;
		}
		if( g_fires[i].until < soonest ) {
			soonest = g_fires[i].until;
			slot = i;
		}
	}
	g_fires[slot].at = at;
	g_fires[slot].until = now + secs;
	g_fires[slot].next_flame = now;
	g_fires[slot].next_smoke = now + 0.3f;
	g_fires[slot].big = big;
	g_fires_started++;
	if( RaidLog() )
		ALERT( at_console, "AIRRAID FIRE on a %s at (%.0f %.0f %.0f) for %.0fs (%d fires so far)\n",
			RaidStructureName( at ), at.x, at.y, at.z, secs, g_fires_started );
}

static void RaidFiresFrame( float now )
{
	for( int i = 0; i < RAID_MAX_FIRES; i++ ) {
		if( g_fires[i].until <= now )
			continue;
		const int big = g_fires[i].big;
		if( now >= g_fires[i].next_flame ) {
			g_fires[i].next_flame = now + RANDOM_FLOAT( 0.35f, 0.6f );
			RaidFlame( g_fires[i].at + Vector( RANDOM_FLOAT( -40, 40 ), RANDOM_FLOAT( -40, 40 ), big ? 36 : 20 ),
				big ? RANDOM_LONG( 14, 20 ) : RANDOM_LONG( 7, 10 ) );
		}
		if( now >= g_fires[i].next_smoke ) {
			g_fires[i].next_smoke = now + ( big ? 0.7f : 1.1f );
			RaidSmoke( g_fires[i].at + Vector( RANDOM_FLOAT( -24, 24 ), RANDOM_FLOAT( -24, 24 ), big ? 110 : 64 ),
				big ? 45 : 25, 6 );
		}
	}
}

static void RaidFiresOut( void )
{
	for( int i = 0; i < RAID_MAX_FIRES; i++ )
		g_fires[i].until = 0.0f;
}

/* A bomb or a crash: fireball, dirt or spray, smoke, shake, and real blast damage. On a deck or a roof it
 * starts a fire; in the harbour it throws up a column of water instead. */
static void RaidGroundBlast( const Vector &at, entvars_t *pevBy, float damage, float radius, int scale )
{
	TraceResult tr;
	Vector o = at;
	const float floor = g_raid.arena.floor;
	/* from high up, so a ship's superstructure or a hangar roof is what it lands on */
	UTIL_TraceLine( Vector( o.x, o.y, floor + 1400.0f ), Vector( o.x, o.y, floor - 1024.0f ), ignore_monsters, NULL, &tr );
	if( !tr.fAllSolid && tr.flFraction < 1.0f )
		o.z = tr.vecEndPos.z;
	const BOOL wet = o.z < floor - 8.0f && UTIL_PointContents( Vector( o.x, o.y, floor - 4.0f ) ) == CONTENTS_WATER;
	if( wet ) {
		o.z = floor;
		RaidExplosion( o + Vector( 0, 0, 24 ), scale / 2 );
		RaidSmoke( o + Vector( 0, 0, 48 ), 50, 14 );	/* white water and spray */
		RaidSmoke( o + Vector( 0, 0, 140 ), 40, 18 );
		if( RaidLog() )
			ALERT( at_console, "AIRRAID SPLASH in the harbour at (%.0f %.0f)\n", o.x, o.y );
	} else {
		RaidExplosion( o + Vector( 0, 0, 40 ), scale );
		RaidStreaks( o, 18, 300 );
		RaidSmoke( o + Vector( 0, 0, 64 ), 40, 8 );
		if( o.z > floor + 64.0f )
			RaidStartFire( o, RANDOM_FLOAT( 26.0f, 36.0f ), 1 );
	}
	UTIL_ScreenShake( o, 8.0f, 120.0f, 0.9f, radius * 2.5f );
	if( damage > 0.0f )
		::RadiusDamage( o + Vector( 0, 0, 24 ), pevBy, pevBy, damage, radius, CLASS_NONE, DMG_BLAST );
}

/* ---------------------------------------------------------------------------------------------------------- */

class CPhStrafer : public CBaseEntity
{
public:
	void Spawn( void );
	void Launch( int kind, int wave );
	void EXPORT FlyThink( void );
	int TakeDamage( entvars_t *pevInflictor, entvars_t *pevAttacker, float flDamage, int bitsDamageType );
	void TraceAttack( entvars_t *pevAttacker, float flDamage, Vector vecDir, TraceResult *ptr, int bitsDamageType );
	int Classify( void ) { return CLASS_MACHINE; }
	int ObjectCaps( void ) { return FCAP_DONT_SAVE; }
	void Retire( void ) { m_runs = 0; }
	BOOL Downed( void ) const { return m_state == STATE_FALLING; }
	BOOL Flying( void ) const { return m_state == STATE_RUN; }
	const char *KindName( void ) const { return g_kinds[m_kind].name; }

private:
	enum { STATE_IDLE = 0, STATE_RUN, STATE_TURN, STATE_FALLING };
	void StartRun( void );
	Vector RunPoint( float s ) const;
	void FireGuns( float s );
	void DropBombs( float s );
	void Crash( void );
	void Down( entvars_t *pevAttacker );

	int m_kind, m_wave, m_state, m_runs;
	float m_speed, m_hp, m_gunDamage, m_accuracy;
	Vector m_start, m_dir, m_target;
	float m_len, m_s1, m_s2, m_sTarget, m_altHigh, m_altLow, m_altExit, m_t0, m_nextShot, m_burstEnd, m_nextBurst;
	float m_turnUntil, m_fallStart, m_nextPuff, m_lastHitLog;
	int m_gun, m_shot, m_bombsLeft;
	float m_bombAt[3];
	Vector m_bombPos[3];
	int m_bombCount;
	EHANDLE m_killer;
};

LINK_ENTITY_TO_CLASS( ph_strafer, CPhStrafer )

void CPhStrafer::Spawn( void )
{
	pev->movetype = MOVETYPE_NOCLIP;
	pev->solid = SOLID_NOT;
	pev->takedamage = DAMAGE_NO;
	pev->effects |= EF_NODRAW;
	pev->rendermode = kRenderTransAlpha;
	pev->renderamt = 255;
	m_state = STATE_IDLE;
	m_bombCount = 0;
	m_lastHitLog = 0.0f;
}

void CPhStrafer::Launch( int kind, int wave )
{
	const RaidKindDef *k = &g_kinds[kind];
	m_kind = kind;
	m_wave = wave;
	const float w = (float)( wave - 1 );
	m_speed = k->speed * RaidClampF( 1.0f + 0.06f * w, 1.0f, 1.45f );
	m_hp = k->health * RaidClampF( 1.0f + 0.10f * w, 1.0f, 2.0f );
	m_gunDamage = k->gun_damage + 0.5f * w;
	m_accuracy = RaidClampF( 0.35f + 0.08f * w, 0.35f, 0.85f );	/* chance a stream walks onto a player in its lane */
	m_runs = 2 + wave / 2;
	pev->health = m_hp;
	/* ph_raid_cards 3: each kind its own card; else the Zero card scaled per kind. */
	SET_MODEL( ENT( pev ), CVAR_GET_FLOAT( "ph_raid_cards" ) >= 3.0f
		? k->sprite : g_kinds[0].sprite );
	pev->scale = k->scale;
	pev->frame = 0;
	UTIL_SetSize( pev, Vector( -150, -150, -40 ), Vector( 150, 150, 48 ) );
	StartRun();
	SetThink( &CPhStrafer::FlyThink );
	pev->nextthink = gpGlobals->time + 0.05f;
}

Vector CPhStrafer::RunPoint( float s ) const
{
	Vector p = m_start + m_dir * s;
	float z;
	if( s < m_s1 )
		z = m_altHigh + ( m_altLow - m_altHigh ) * RaidSmooth( s / ( m_s1 > 1.0f ? m_s1 : 1.0f ) );
	else if( s <= m_s2 )
		z = m_altLow;
	else
		z = m_altLow + ( m_altExit - m_altLow ) * RaidSmooth( ( s - m_s2 ) / ( m_len - m_s2 > 1.0f ? m_len - m_s2 : 1.0f ) );
	p.z = g_raid.arena.floor + z;
	return p;
}

void CPhStrafer::StartRun( void )
{
	const RaidKindDef *k = &g_kinds[m_kind];
	CBasePlayer *targets[32];
	const int n = RaidTargets( targets, 32 );
	Vector t = g_raid.arena.center;
	if( n > 0 ) {
		CBasePlayer *who = targets[RANDOM_LONG( 0, n - 1 )];
		t = who->pev->origin + Vector( RANDOM_FLOAT( -160, 160 ), RANDOM_FLOAT( -160, 160 ), 0 );
	} else {
		t = t + Vector( RANDOM_FLOAT( -900, 900 ), RANDOM_FLOAT( -900, 900 ), 0 );
	}
	/* keep the aim point well inside the arena so the run has room to dive */
	Vector off = t - g_raid.arena.center;
	off.z = 0;
	const float lim = g_raid.arena.radius * 0.55f;
	if( off.Length() > lim )
		t = g_raid.arena.center + off.Normalize() * lim;
	t.z = g_raid.arena.floor;
	const float yaw = RANDOM_FLOAT( 0, 360 );
	m_dir = Vector( cosf( yaw * ( 3.14159265f / 180.0f ) ), sinf( yaw * ( 3.14159265f / 180.0f ) ), 0 );
	const float back = RaidToEdge( t, m_dir * -1.0f ), ahead = RaidToEdge( t, m_dir );
	m_target = t;
	m_start = t - m_dir * back;
	m_start.z = 0;
	m_len = back + ahead;
	m_sTarget = back;
	const float ceiling = g_raid.arena.ceiling - g_raid.arena.floor - 120.0f;
	m_altHigh = RaidClampF( k->alt_high + RANDOM_FLOAT( -150, 150 ), k->alt_low + 200.0f, ceiling );
	m_altLow = k->alt_low + RANDOM_FLOAT( -40, 80 );
	m_altExit = RaidClampF( m_altHigh * 0.85f, m_altLow, ceiling );
	if( m_kind == RAID_KATE ) {		/* level bomber: no dive */
		m_s1 = back * 0.35f;
		m_s2 = back + 900.0f;
	} else if( m_kind == RAID_VAL ) {	/* steep dive, pull out over the target */
		m_s1 = back - 250.0f > 300.0f ? back - 250.0f : back * 0.8f;
		m_s2 = back + 450.0f;
	} else {
		m_s1 = back - 1500.0f > back * 0.35f ? back - 1500.0f : back * 0.35f;
		m_s2 = back + 350.0f;
	}
	if( m_s2 > m_len - 400.0f )
		m_s2 = m_len - 400.0f;
	m_t0 = gpGlobals->time;
	m_nextShot = 0.0f;
	m_burstEnd = 0.0f;
	m_nextBurst = 0.0f;
	m_gun = 0;
	m_shot = 0;
	m_bombsLeft = k->bombs;
	m_state = STATE_RUN;
	pev->effects &= ~EF_NODRAW;
	pev->solid = SOLID_BBOX;
	pev->takedamage = DAMAGE_YES;
	pev->angles = Vector( 0, yaw, 0 );
	UTIL_SetOrigin( pev, RunPoint( 0.0f ) );
	pev->velocity = ( RunPoint( 30.0f ) - RunPoint( 0.0f ) ) * ( m_speed / 30.0f );
	EMIT_SOUND_DYN( ENT( pev ), CHAN_BODY, RAID_SND_FLYBY, 1.0f, 0.25f, 0, RANDOM_LONG( 92, 108 ) );
	if( RaidLog() )
		ALERT( at_console, "AIRRAID RUN %s #%d wave %d: run %.0f units from (%.0f %.0f) yaw %.0f, aim (%.0f %.0f), %d runs left, %d targets\n",
			k->name, entindex(), m_wave, m_len, m_start.x, m_start.y, yaw, t.x, t.y, m_runs, n );
}

void CPhStrafer::FireGuns( float s )
{
	const RaidKindDef *k = &g_kinds[m_kind];
	if( k->gun_damage <= 0.0f )
		return;
	/* the guns talk from a little before the dive bottoms out to just past the aim point */
	if( s < m_s1 - 300.0f || s > m_s2 )
		return;
	const float now = gpGlobals->time;
	if( now >= m_burstEnd ) {
		if( now < m_nextBurst )
			return;
		m_burstEnd = now + RANDOM_FLOAT( 0.45f, 0.8f );
		m_nextBurst = m_burstEnd + RANDOM_FLOAT( 0.15f, 0.35f );
		EMIT_SOUND_DYN( ENT( pev ), CHAN_WEAPON, RAID_SND_GUNS, 1.0f, 0.3f, 0, RANDOM_LONG( 85, 100 ) );
	}
	if( now < m_nextShot )
		return;
	m_nextShot = now + 0.07f;
	Vector fwd = pev->velocity;
	fwd = fwd.Normalize();
	Vector right = CrossProduct( fwd, Vector( 0, 0, 1 ) ).Normalize();
	const Vector muzzle = pev->origin + right * ( ( m_gun ^= 1 ) ? 90.0f : -90.0f ) + fwd * 60.0f;
	/* the stream lands ahead of the aircraft; it walks along the ground as the plane flies */
	const float height = pev->origin.z - g_raid.arena.floor;
	Vector aim = Vector( pev->origin.x, pev->origin.y, g_raid.arena.floor ) + m_dir * ( height * 1.5f + 120.0f )
		+ Vector( RANDOM_FLOAT( -48, 48 ), RANDOM_FLOAT( -48, 48 ), 0 );
	/* a player in the lane ahead draws the stream (how often grows with the waves) */
	CBasePlayer *targets[32];
	const int n = RaidTargets( targets, 32 );
	for( int i = 0; i < n; i++ ) {
		const Vector to = targets[i]->pev->origin - pev->origin;
		const float along = to.x * m_dir.x + to.y * m_dir.y;
		const float side = fabsf( to.x * m_dir.y - to.y * m_dir.x );
		if( along > 150.0f && along < height * 3.0f + 600.0f && side < 220.0f && RANDOM_FLOAT( 0, 1 ) < m_accuracy ) {
			const float miss = 70.0f * ( 1.0f - m_accuracy );
			aim = targets[i]->pev->origin + Vector( RANDOM_FLOAT( -miss, miss ), RANDOM_FLOAT( -miss, miss ), RANDOM_FLOAT( -24, 16 ) );
			break;
		}
	}
	const Vector end = muzzle + ( aim - muzzle ) * 1.3f;
	TraceResult tr;
	UTIL_TraceLine( muzzle, end, dont_ignore_monsters, ENT( pev ), &tr );
	RaidTracer( muzzle, tr.vecEndPos );
	CBaseEntity *hit = tr.pHit ? CBaseEntity::Instance( tr.pHit ) : NULL;
	if( hit && hit->IsPlayer() && hit->pev->takedamage != DAMAGE_NO ) {
		ClearMultiDamage();
		hit->TraceAttack( pev, m_gunDamage, ( end - muzzle ).Normalize(), &tr, DMG_BULLET );
		ApplyMultiDamage( pev, pev );
		if( RaidLog() )
			ALERT( at_console, "AIRRAID STRAFE HIT %s #%d hit %s for %.0f (health now %.0f)\n", g_kinds[m_kind].name,
				entindex(), STRING( hit->pev->netname ), m_gunDamage, hit->pev->health );
	} else if( tr.flFraction < 1.0f ) {
		MESSAGE_BEGIN( MSG_PVS, SVC_TEMPENTITY, tr.vecEndPos );
			WRITE_BYTE( TE_GUNSHOT );
			WRITE_COORD( tr.vecEndPos.x );
			WRITE_COORD( tr.vecEndPos.y );
			WRITE_COORD( tr.vecEndPos.z );
		MESSAGE_END();
		if( tr.vecEndPos.z > g_raid.arena.floor + 48.0f ) {
			/* rounds on a deck or a roof: sparks off the steel, and now and then something catches */
			if( ( m_shot++ % 2 ) == 0 )
				RaidSparks( tr.vecEndPos );
			if( RANDOM_LONG( 0, 39 ) == 0 )
				RaidStartFire( tr.vecEndPos, RANDOM_FLOAT( 10.0f, 16.0f ), 0 );
		} else if( ( m_shot++ % 3 ) == 0 ) {
			RaidStreaks( tr.vecEndPos, 6, 180 );
			RaidSmoke( tr.vecEndPos + Vector( 0, 0, 8 ), 6, 20 );
		}
	}
}

void CPhStrafer::DropBombs( float s )
{
	if( m_bombsLeft <= 0 )
		return;
	/* Val: one bomb at the bottom of the dive. Kate: a stick of three across the aim point. */
	const float spacing = 260.0f;
	const int k = g_kinds[m_kind].bombs - m_bombsLeft;
	const float release = m_kind == RAID_KATE ? m_sTarget - m_speed * 1.1f + ( k - 1 ) * spacing : m_s1;
	if( s < release || m_bombCount >= 3 )
		return;
	m_bombsLeft--;
	/* it falls for about a second and lands ahead, carried by the aircraft's speed */
	const float fall = m_kind == RAID_KATE ? 1.1f : 0.6f;
	m_bombPos[m_bombCount] = Vector( pev->origin.x, pev->origin.y, g_raid.arena.floor ) + m_dir * ( m_speed * fall * 0.85f );
	m_bombAt[m_bombCount] = gpGlobals->time + fall;
	m_bombCount++;
	if( RaidLog() )
		ALERT( at_console, "AIRRAID BOMB %s #%d released over (%.0f %.0f)\n", g_kinds[m_kind].name, entindex(), pev->origin.x, pev->origin.y );
}

void CPhStrafer::FlyThink( void )
{
	const float now = gpGlobals->time;
	pev->nextthink = now + 0.05f;
	/* bombs on their way down land whatever the aircraft does now */
	for( int i = 0; i < m_bombCount; ) {
		if( now >= m_bombAt[i] ) {
			RaidGroundBlast( m_bombPos[i], pev, 110.0f, 380.0f, 50 );
			EMIT_SOUND_DYN( ENT( pev ), CHAN_ITEM, RAID_SND_BOMB, 1.0f, 0.2f, 0, RANDOM_LONG( 90, 105 ) );
			m_bombPos[i] = m_bombPos[m_bombCount - 1];
			m_bombAt[i] = m_bombAt[m_bombCount - 1];
			m_bombCount--;
		} else {
			i++;
		}
	}
	switch( m_state ) {
	case STATE_RUN: {
		const float s = ( now - m_t0 ) * m_speed;
		if( s >= m_len ) {
			/* past the far edge: turn around unseen, then the next run (or home) */
			pev->effects |= EF_NODRAW;
			pev->solid = SOLID_NOT;
			pev->takedamage = DAMAGE_NO;
			pev->velocity = g_vecZero;
			m_runs--;
			if( m_runs <= 0 && m_bombCount == 0 ) {
				if( RaidLog() )
					ALERT( at_console, "AIRRAID HOME %s #%d leaves the arena\n", g_kinds[m_kind].name, entindex() );
				UTIL_Remove( this );
				return;
			}
			m_state = STATE_TURN;
			m_turnUntil = now + RANDOM_FLOAT( 1.5f, 3.5f ) * ( m_wave >= 4 ? 0.6f : 1.0f );
			break;
		}
		const Vector next = RunPoint( s + m_speed * 0.05f );
		UTIL_SetOrigin( pev, RunPoint( s ) );
		pev->velocity = ( next - pev->origin ) * 20.0f;
		/* nose follows the climb and dive; the 8-view card picks its view by yaw */
		const float climb = pev->velocity.z / ( m_speed > 1.0f ? m_speed : 1.0f );
		pev->angles.x = -RaidClampF( climb, -0.8f, 0.8f ) * 40.0f;
		FireGuns( s );
		DropBombs( s );
		break;
	}
	case STATE_TURN:
		if( now >= m_turnUntil ) {
			if( m_runs <= 0 ) {
				UTIL_Remove( this );
				return;
			}
			StartRun();
		}
		break;
	case STATE_FALLING: {
		pev->velocity.z -= 700.0f * 0.05f;
		pev->velocity.x *= 0.995f;
		pev->velocity.y *= 0.995f;
		pev->angles.z += 14.0f;	/* rolls as it goes down */
		pev->angles.x = RaidClampF( pev->angles.x + 1.5f, -60.0f, 60.0f );
		if( now >= m_nextPuff ) {
			m_nextPuff = now + 0.1f;
			RaidSmoke( pev->origin, 14, 12 );
		}
		TraceResult tr;
		const Vector step = pev->origin + pev->velocity * 0.06f;
		UTIL_TraceLine( pev->origin, step - Vector( 0, 0, 32 ), ignore_monsters, ENT( pev ), &tr );
		const BOOL edge = ( pev->origin - g_raid.arena.center ).Length2D() > g_raid.arena.radius + 300.0f;
		if( tr.flFraction < 1.0f || tr.fStartSolid || now - m_fallStart > 7.0f || edge || pev->origin.z < g_raid.arena.floor - 200.0f )
			Crash();
		break;
	}
	default:
		break;
	}
}

void CPhStrafer::TraceAttack( entvars_t *pevAttacker, float flDamage, Vector vecDir, TraceResult *ptr, int bitsDamageType )
{
	if( m_state != STATE_RUN )
		return;
	UTIL_Sparks( ptr->vecEndPos );
	AddMultiDamage( pevAttacker, this, flDamage, bitsDamageType );
}

int CPhStrafer::TakeDamage( entvars_t *pevInflictor, entvars_t *pevAttacker, float flDamage, int bitsDamageType )
{
	if( m_state != STATE_RUN || flDamage <= 0.0f )
		return 0;
	/* only people shoot aircraft down: the raid's own bombs and crashes do not */
	CBaseEntity *by = pevAttacker ? CBaseEntity::Instance( pevAttacker ) : NULL;
	if( !by || !by->IsPlayer() )
		return 0;
	pev->health -= flDamage;
	if( RaidLog() && gpGlobals->time - m_lastHitLog > 0.25f ) {
		m_lastHitLog = gpGlobals->time;
		ALERT( at_console, "AIRRAID PLANE HIT %s #%d by %s for %.0f, health %.0f of %.0f\n", g_kinds[m_kind].name, entindex(),
			STRING( by->pev->netname ), flDamage, pev->health, m_hp );
	}
	if( pev->health <= 0.0f )
		Down( pevAttacker );
	return 1;
}

void CPhStrafer::Down( entvars_t *pevAttacker )
{
	CBaseEntity *by = CBaseEntity::Instance( pevAttacker );
	m_state = STATE_FALLING;
	m_fallStart = gpGlobals->time;
	m_nextPuff = 0.0f;
	pev->takedamage = DAMAGE_NO;
	pev->solid = SOLID_NOT;
	pev->velocity.z -= 150.0f;
	RaidExplosion( pev->origin, 25 );
	g_raid.downed_total++;
	g_raid.downed_wave++;
	if( by && by->IsPlayer() ) {
		by->AddPoints( 1, FALSE );
		m_killer = by;
	}
	RaidCenterAll( UTIL_VarArgs( "%s shot down!\nPlanes down: %d   Wave %d", g_kinds[m_kind].name,
		g_raid.downed_total, g_raid.wave ) );
	EMIT_SOUND_DYN( ENT( pev ), CHAN_BODY, RAID_SND_CRASH, 1.0f, 0.2f, 0, 100 );
	ALERT( at_console, "AIRRAID KILL %s #%d shot down by %s at (%.0f %.0f %.0f); planes down %d (wave %d: %d)\n",
		g_kinds[m_kind].name, entindex(), by ? STRING( by->pev->netname ) : "?", pev->origin.x, pev->origin.y, pev->origin.z,
		g_raid.downed_total, g_raid.wave, g_raid.downed_wave );
}

void CPhStrafer::Crash( void )
{
	CBaseEntity *by = m_killer;
	RaidGroundBlast( pev->origin, by ? by->pev : pev, 60.0f, 300.0f, 70 );
	RaidExplosion( pev->origin + Vector( RANDOM_FLOAT( -80, 80 ), RANDOM_FLOAT( -80, 80 ), 60 ), 45 );
	EMIT_SOUND_DYN( ENT( pev ), CHAN_ITEM, RAID_SND_BOMB, 1.0f, 0.2f, 0, 95 );
	if( RaidLog() )
		ALERT( at_console, "AIRRAID CRASH %s #%d at (%.0f %.0f %.0f)\n", g_kinds[m_kind].name, entindex(), pev->origin.x, pev->origin.y,
			pev->origin.z );
	UTIL_Remove( this );
}

/* ---------------------------------------------------------------------------------------------------------- */

/* The arena: one point entity in the map. Precaches the aircraft and their sounds while the map spawns. */
class CPhAirRaidArena : public CPointEntity
{
public:
	void KeyValue( KeyValueData *pkvd );
	void Spawn( void );
	void Precache( void );
};

LINK_ENTITY_TO_CLASS( info_ph_airraid, CPhAirRaidArena )

void CPhAirRaidArena::KeyValue( KeyValueData *pkvd )
{
	if( FStrEq( pkvd->szKeyName, "radius" ) ) {
		g_raid.arena.radius = atof( pkvd->szValue );
		pkvd->fHandled = TRUE;
	} else if( FStrEq( pkvd->szKeyName, "ceiling" ) ) {
		g_raid.arena.ceiling = atof( pkvd->szValue );
		pkvd->fHandled = TRUE;
	} else if( FStrEq( pkvd->szKeyName, "floor" ) ) {
		g_raid.arena.floor = atof( pkvd->szValue );
		pkvd->fHandled = TRUE;
	} else {
		CPointEntity::KeyValue( pkvd );
	}
}

void CPhAirRaidArena::Precache( void )
{
	/* listenserver.cfg runs after map precache, so the card choice is read per plane, not here. */
	for( int k = 0; k < RAID_KINDS; k++ )
		PRECACHE_MODEL( (char *)g_kinds[k].sprite );
	PRECACHE_SOUND( (char *)RAID_SND_FLYBY );
	PRECACHE_SOUND( (char *)RAID_SND_GUNS );
	PRECACHE_SOUND( (char *)RAID_SND_CRASH );
	PRECACHE_SOUND( (char *)RAID_SND_BOMB );
	PRECACHE_SOUND( (char *)RAID_SND_SIREN );
	g_raid.precached = 1;
}

void CPhAirRaidArena::Spawn( void )
{
	Precache();
	g_raid.arena.present = 1;
	g_raid.arena.center = pev->origin;
	if( g_raid.arena.radius < 1000.0f )
		g_raid.arena.radius = 3500.0f;
	if( g_raid.arena.ceiling <= g_raid.arena.floor + 800.0f )
		g_raid.arena.ceiling = g_raid.arena.floor + 2600.0f;
	ALERT( at_console, "AIRRAID arena at (%.0f %.0f %.0f) radius %.0f, floor %.0f, ceiling %.0f\n", pev->origin.x, pev->origin.y,
		pev->origin.z, g_raid.arena.radius, g_raid.arena.floor, g_raid.arena.ceiling );
	pev->effects |= EF_NODRAW;
}

/* ---------------------------------------------------------------------------------------------------------- */
/* ph_aa_gun: a manned .50 cal AA gun (the project's M2 Browning capture as an 8-view card) in a sandbag pit. +use at the gun takes it, +use
 * again leaves it. While manned the gunner stands behind it, frozen; the gun turns with his aim and +attack fires
 * long tracer bursts that reach the aircraft. Sustained fire overheats it for a few seconds. */

#define AA_MODEL "sprites/ph_m2_aa_8dir.spr"	/* tools/ph_gameplay/build_aa_gun_sprite.py: 64 px = 97.6 units */
#define AA_SCALE 1.52f	/* 64 px card */
#define AA_CARD_DROP 14.0f			/* map origin is 40 above the floor; the card's ground is 26 below its centre */
/* What the gunner sees: DoD has no first-person M2, so this is a card cut from the project's M2 capture
 * (tools/ph_gameplay/build_m2_fp_sprite.py). The engine draws a sprite view model at the bottom of the screen
 * (cl_game.c CL_GCDrawSpriteViewModel). It also spares the heap the .30 cal view model it replaces. */
#define AA_VIEWMODEL "sprites/ph_m2_fp.spr"
static const char *const AA_SND_FIRE = "ph/aa30cal.wav";
static const char *const AA_SND_HOT = "ph/aa_overheat.wav";
#define AA_MAX_GUNS 8

class CPhAAGun : public CBaseEntity
{
public:
	void Spawn( void );
	void Precache( void );
	int ObjectCaps( void ) { return ( CBaseEntity::ObjectCaps() & ~FCAP_ACROSS_TRANSITION ) | FCAP_IMPULSE_USE; }
	void Use( CBaseEntity *pActivator, CBaseEntity *pCaller, USE_TYPE useType, float value );
	void Mount( CBasePlayer *pl );
	void Dismount( void );
	void Frame( float now );
	CBasePlayer *Gunner( void ) { return (CBasePlayer *)(CBaseEntity *)m_gunner; }

	EHANDLE m_gunner;
	int m_autoFire;		/* probes: fire without a pad */
private:
	void Shoot( CBasePlayer *pl, float now );
	float m_nextShot, m_heat, m_cooledAt, m_mountedAt, m_leftAt;
	int m_shots, m_useHeld;
	string_t m_viewmodel;
};

LINK_ENTITY_TO_CLASS( ph_aa_gun, CPhAAGun )

static EHANDLE g_aa_guns[AA_MAX_GUNS];

void CPhAAGun::Precache( void )
{
	PRECACHE_MODEL( (char *)AA_MODEL );
	PRECACHE_MODEL( (char *)AA_VIEWMODEL );
	PRECACHE_SOUND( (char *)AA_SND_FIRE );
	PRECACHE_SOUND( (char *)AA_SND_HOT );
}

void CPhAAGun::Spawn( void )
{
	Precache();
	pev->movetype = MOVETYPE_NONE;
	pev->solid = SOLID_BBOX;
	SET_MODEL( ENT( pev ), AA_MODEL );
	pev->scale = AA_SCALE;
	pev->rendermode = kRenderTransAlpha;
	pev->renderamt = 255;
	pev->origin.z -= AA_CARD_DROP;
	UTIL_SetSize( pev, Vector( -24, -24, -26 ), Vector( 24, 24, 26 ) );
	UTIL_SetOrigin( pev, pev->origin );
	pev->angles.x = 0.0f;
	m_gunner = NULL;
	m_nextShot = m_heat = m_cooledAt = m_mountedAt = m_leftAt = 0.0f;
	m_shots = m_useHeld = 0;
	m_autoFire = 0;
	for( int i = 0; i < AA_MAX_GUNS; i++ ) {
		if( !(CBaseEntity *)g_aa_guns[i] ) {
			g_aa_guns[i] = this;
			break;
		}
	}
	ALERT( at_console, "AIRRAID AA gun at (%.0f %.0f %.0f)\n", pev->origin.x, pev->origin.y, pev->origin.z );
}

void CPhAAGun::Use( CBaseEntity *pActivator, CBaseEntity *pCaller, USE_TYPE useType, float value )
{
	if( !pActivator || !pActivator->IsPlayer() )
		return;
	CBasePlayer *pl = (CBasePlayer *)pActivator;
	if( Gunner() == pl ) {
		if( gpGlobals->time - m_mountedAt > 0.5f )
			Dismount();
		return;
	}
	if( Gunner() || !pl->IsAlive() || gpGlobals->time - m_leftAt < 0.75f )
		return;
	Mount( pl );
}

void CPhAAGun::Mount( CBasePlayer *pl )
{
	m_gunner = pl;
	m_mountedAt = gpGlobals->time;
	m_useHeld = 1;		/* the press that mounted does not also dismount */
	m_viewmodel = pl->pev->viewmodel;
	/* stand behind the gun, facing where it points */
	UTIL_MakeVectors( Vector( 0, pev->angles.y, 0 ) );
	Vector stand = pev->origin - gpGlobals->v_forward * 40.0f;
	stand.z = pev->origin.z + AA_CARD_DROP - 40.0f + 37.0f;	/* standing on the pit floor */
	UTIL_SetOrigin( pl->pev, stand );
	pl->pev->velocity = g_vecZero;
	pl->EnableControl( FALSE );
	/* the world model right under the gunner's eye drew as a dark slab: he sees the first-person gun instead */
	pev->effects |= EF_NODRAW;
	pl->pev->viewmodel = MAKE_STRING( AA_VIEWMODEL );
	RaidCenter( pl, ".50 cal AA gun\nFire at the aircraft. Use to leave the gun." );
	ALERT( at_console, "AIRRAID AA MOUNT %s on gun #%d at (%.0f %.0f %.0f), view (%.0f %.0f)\n", STRING( pl->pev->netname ), entindex(),
		pl->pev->origin.x, pl->pev->origin.y, pl->pev->origin.z, pl->pev->v_angle.x, pl->pev->v_angle.y );
}

void CPhAAGun::Dismount( void )
{
	CBasePlayer *pl = Gunner();
	if( pl ) {
		pl->EnableControl( TRUE );
		pl->pev->viewmodel = m_viewmodel;
		ALERT( at_console, "AIRRAID AA LEAVE %s, %d rounds fired\n", STRING( pl->pev->netname ), m_shots );
	}
	m_gunner = NULL;
	m_autoFire = 0;
	m_leftAt = gpGlobals->time;
	pev->effects &= ~EF_NODRAW;
	pev->angles.x = 0.0f;
}

void CPhAAGun::Shoot( CBasePlayer *pl, float now )
{
	UTIL_MakeVectors( pl->pev->v_angle );
	const Vector fwd = gpGlobals->v_forward;
	const Vector muzzle = pev->origin + Vector( 0, 0, 14 + AA_CARD_DROP ) + fwd * 36.0f;
	/* a little dispersion: about 1 degree */
	const Vector dir = ( fwd + gpGlobals->v_right * RANDOM_FLOAT( -0.012f, 0.012f )
		+ gpGlobals->v_up * RANDOM_FLOAT( -0.012f, 0.012f ) ).Normalize();
	TraceResult tr;
	UTIL_TraceLine( muzzle, muzzle + dir * 7000.0f, dont_ignore_monsters, ENT( pl->pev ), &tr );
	m_shots++;
	if( ( m_shots & 1 ) == 0 )
		RaidTracer( muzzle, tr.vecEndPos );
	if( m_shots % 3 == 1 )
		EMIT_SOUND_DYN( ENT( pev ), CHAN_WEAPON, AA_SND_FIRE, 1.0f, ATTN_NORM, 0, RANDOM_LONG( 96, 104 ) );
	CBaseEntity *hit = tr.pHit ? CBaseEntity::Instance( tr.pHit ) : NULL;
	if( hit && hit->pev->takedamage != DAMAGE_NO ) {
		ClearMultiDamage();
		hit->TraceAttack( pl->pev, 30.0f, dir, &tr, DMG_BULLET );	/* .50 BMG */
		ApplyMultiDamage( pev, pl->pev );
	}
	/* recoil kick */
	pl->pev->punchangle.x -= RANDOM_FLOAT( 0.4f, 0.9f );
}

void CPhAAGun::Frame( float now )
{
	CBasePlayer *pl = Gunner();
	if( !pl )
		return;
	if( !pl->IsAlive() || pl->IsObserver() ) {
		Dismount();
		return;
	}
	/* +use again leaves the gun (PlayerUse's view cone misses it while he looks up at the sky) */
	const int use = ( pl->pev->button & IN_USE ) ? 1 : 0;
	if( use && !m_useHeld && now - m_mountedAt > 0.5f ) {
		Dismount();
		return;
	}
	m_useHeld = use;
	/* hold the gunner in place; the gun follows his aim (studio pitch is negated) */
	pl->pev->velocity = g_vecZero;
	pev->angles = Vector( 0, pl->pev->v_angle.y, 0 );	/* the card turns with the gunner */
	/* the M2 card in view, not the Thompson, and the Thompson cannot fire */
	pl->pev->viewmodel = MAKE_STRING( AA_VIEWMODEL );
	if( pl->m_pActiveItem ) {
		CBasePlayerWeapon *w = (CBasePlayerWeapon *)pl->m_pActiveItem->GetWeaponPtr();
		if( w ) {
			w->m_flNextPrimaryAttack = UTIL_WeaponTimeBase() + 0.3f;
			w->m_flNextSecondaryAttack = UTIL_WeaponTimeBase() + 0.3f;
		}
	}
	/* heat: about 7 s of continuous fire, then 3 s to cool */
	if( now < m_cooledAt )
		return;
	const int trigger = ( pl->pev->button & IN_ATTACK ) || m_autoFire;
	if( !trigger ) {
		m_heat = m_heat > 0.0f ? m_heat - gpGlobals->frametime * 0.5f : 0.0f;
		return;
	}
	if( now >= m_nextShot ) {
		m_nextShot = now + 0.11f;		/* about 550 rounds a minute, the M2's rate */
		m_heat += 0.11f / 7.0f;
		Shoot( pl, now );
		if( m_heat >= 1.0f ) {
			m_heat = 0.0f;
			m_cooledAt = now + 3.0f;
			EMIT_SOUND_DYN( ENT( pev ), CHAN_ITEM, AA_SND_HOT, 1.0f, ATTN_NORM, 0, 100 );
			RaidCenter( pl, "Barrel overheated!" );
			ALERT( at_console, "AIRRAID AA OVERHEAT gun #%d after %d rounds\n", entindex(), m_shots );
		}
	}
}

static void RaidGunsFrame( float now )
{
	for( int i = 0; i < AA_MAX_GUNS; i++ ) {
		CPhAAGun *g = (CPhAAGun *)(CBaseEntity *)g_aa_guns[i];
		if( g )
			g->Frame( now );
	}
}

/* Probes (ph_raid_autogun 2): put the defender on the nearest free gun and fire it at the nearest aircraft. */
static int RaidAutoGunner( CBasePlayer *pl )
{
	CPhAAGun *mine = NULL, *nearest = NULL;
	float best = 1.0e9f;
	for( int i = 0; i < AA_MAX_GUNS; i++ ) {
		CPhAAGun *g = (CPhAAGun *)(CBaseEntity *)g_aa_guns[i];
		if( !g )
			continue;
		if( g->Gunner() == pl )
			mine = g;
		const float d = ( g->pev->origin - pl->pev->origin ).Length();
		if( !g->Gunner() && d < best ) {
			best = d;
			nearest = g;
		}
	}
	if( !mine && nearest ) {
		nearest->Mount( pl );
		mine = nearest;
	}
	if( !mine )
		return 0;
	const Vector eye = pl->pev->origin + pl->pev->view_ofs;
	CPhStrafer *target = NULL;
	float best_d = 5000.0f;
	for( int k = 0; k < RAID_MAX_PLANES; k++ ) {
		CPhStrafer *p = (CPhStrafer *)(CBaseEntity *)g_raid.planes[k];
		if( !p || !p->Flying() )
			continue;
		const float d = ( p->pev->origin - eye ).Length();
		if( d < best_d ) {
			best_d = d;
			target = p;
		}
	}
	mine->m_autoFire = 0;
	if( !target )
		return 1;
	Vector ang = UTIL_VecToAngles( target->pev->origin + target->pev->velocity * ( best_d / 9000.0f ) - eye );
	ang.x = -ang.x;
	pl->pev->v_angle = ang;
	pl->pev->angles = ang;
	pl->pev->fixangle = TRUE;
	mine->m_autoFire = best_d < 4200.0f;
	return 1;
}

/* ---------------------------------------------------------------------------------------------------------- */

void DodAirRaid_Init( void )
{
	if( !g_raid.registered ) {
		Dod_CvarRegisterKeep( &ph_airraid );
		Dod_CvarRegisterKeep( &ph_raid_maxplanes );
		Dod_CvarRegisterKeep( &ph_raid_log );
		Dod_CvarRegisterKeep( &ph_raid_autogun );
		Dod_CvarRegisterKeep( &ph_raid_cards );
		Dod_CvarRegisterKeep( &ph_raid_waves );
		Dod_CvarRegisterKeep( &ph_raid_startwave );
		Dod_CvarRegisterKeep( &ph_probe_cpwalk );
		Dod_CvarRegisterKeep( &ph_probe_fires );
		Dod_CvarRegisterKeep( &ph_raid_tracers );
		g_raid.registered = 1;
	}
	/* The gamerules are made before the map's entities spawn: the arena fills in after this. */
	const int registered = g_raid.registered;
	memset( &g_raid.arena, 0, sizeof( g_raid.arena ) );
	g_raid.phase = RAID_WAIT_PLAYER;
	g_raid.wave = 0;
	g_raid.to_spawn = 0;
	g_raid.downed_total = g_raid.downed_wave = g_raid.launched_wave = 0;
	g_raid.launched_total = g_raid.deaths = 0;
	memset( g_raid.was_alive, 0, sizeof( g_raid.was_alive ) );
	g_raid.next_spawn = g_raid.next_phase = g_raid.wave_end = g_raid.next_status = 0.0f;
	for( int i = 0; i < RAID_MAX_PLANES; i++ )
		g_raid.planes[i] = NULL;
	g_raid.registered = registered;
	g_raid.precached = 0;
}

int DodAirRaid_Active( void )
{
	return g_raid.arena.present && CVAR_GET_FLOAT( "ph_airraid" ) != 0.0f;
}

const DodWeaponDef *DodAirRaid_PrimaryFor( int team, int is_bot, const DodWeaponDef *class_gun )
{
	if( !DodAirRaid_Active() || is_bot || team != DOD_TEAM_ALLIES )
		return class_gun;
	const DodWeaponDef *tommy = Dod_FindWeaponDef( "weapon_dod_thompson" );
	return tommy ? tommy : class_gun;
}

static int RaidAlive( void )
{
	int n = 0;
	for( int i = 0; i < RAID_MAX_PLANES; i++ ) {
		CBaseEntity *e = g_raid.planes[i];
		if( e )
			n++;
		else
			g_raid.planes[i] = NULL;
	}
	return n;
}

/* Which aircraft the n-th plane of a wave is: Zeros first, Vals from wave 2, Kates from wave 3. */
static int RaidKindFor( int wave, int n )
{
	if( wave <= 1 )
		return RAID_ZERO;
	if( wave == 2 )
		return n == 2 ? RAID_VAL : RAID_ZERO;
	switch( n % 4 ) {
	case 0: return RAID_ZERO;
	case 1: return RAID_VAL;
	case 2: return wave >= 3 ? RAID_KATE : RAID_ZERO;
	default: return RAID_ZERO;
	}
}

static void RaidLaunch( void )
{
	int slot = -1;
	for( int i = 0; i < RAID_MAX_PLANES; i++ ) {
		CBaseEntity *e = g_raid.planes[i];
		if( !e ) { slot = i; break; }
	}
	if( slot < 0 )
		return;
	CPhStrafer *p = GetClassPtr( (CPhStrafer *)NULL );
	if( !p || !p->pev )
		return;
	p->pev->classname = MAKE_STRING( "ph_strafer" );
	p->Spawn();
	p->Launch( RaidKindFor( g_raid.wave, g_raid.launched_wave ), g_raid.wave );
	g_raid.planes[slot] = p;
	g_raid.launched_wave++;
	g_raid.launched_total++;
}

static void RaidAutogun( CBasePlayer **people, int count )
{
	static float next_log;
	for( int i = 0; i < count; i++ ) {
		CBasePlayer *pl = people[i];
		if( DodBots_IsBot( pl ) || !pl->m_pActiveItem )
			continue;
		const Vector eye = pl->pev->origin + pl->pev->view_ofs;
		CPhStrafer *best = NULL;
		float best_d = 2600.0f;
		for( int k = 0; k < RAID_MAX_PLANES; k++ ) {
			CPhStrafer *p = (CPhStrafer *)(CBaseEntity *)g_raid.planes[k];
			if( !p || !p->Flying() )
				continue;
			const float d = ( p->pev->origin - eye ).Length();
			if( d >= best_d )
				continue;
			TraceResult tr;
			UTIL_TraceLine( eye, p->pev->origin, ignore_monsters, ENT( pl->pev ), &tr );
			if( tr.flFraction < 0.98f )
				continue;
			best = p;
			best_d = d;
		}
		if( !best )
			continue;
		/* hitscan: aim where it is a frame from now */
		Vector ang = UTIL_VecToAngles( best->pev->origin + best->pev->velocity * 0.05f - eye );
		ang.x = -ang.x;
		pl->pev->v_angle = ang;
		pl->pev->angles = ang;
		pl->pev->fixangle = TRUE;
		CBasePlayerWeapon *w = (CBasePlayerWeapon *)pl->m_pActiveItem->GetWeaponPtr();
		if( !w )
			continue;
		if( w->m_iClip <= 0 ) {
			w->Reload();
			continue;
		}
		if( w->m_flNextPrimaryAttack <= UTIL_WeaponTimeBase() )
			w->PrimaryAttack();
		if( gpGlobals->time >= next_log ) {
			next_log = gpGlobals->time + 1.0f;
			ALERT( at_console, "AIRRAID AUTOGUN %s aims %s at %s #%d, %.0f units, clip %d\n", STRING( pl->pev->netname ),
				STRING( w->pev->classname ), best->KindName(), best->entindex(), best_d, w->m_iClip );
		}
	}
}

/* Defenders killed this raid: a client alive last think and dead now. */
static void RaidCountDeaths( void )
{
	for( int i = 1; i <= gpGlobals->maxClients && i < 33; i++ ) {
		CBasePlayer *p = (CBasePlayer *)UTIL_PlayerByIndex( i );
		const unsigned char alive = ( p && p->IsPlayer() && p->IsAlive() && !p->IsObserver()
			&& DodGC_PlayerTeam( p ) == DOD_TEAM_ALLIES ) ? 1 : 0;
		if( g_raid.was_alive[i] && !alive && p && !p->IsObserver() && g_raid.phase != RAID_WAIT_PLAYER ) {
			g_raid.deaths++;
			ALERT( at_console, "AIRRAID DEFENDER DOWN %s (%d this raid)\n", STRING( p->pev->netname ), g_raid.deaths );
		}
		g_raid.was_alive[i] = alive;
	}
}

static const char *RaidRating( void )
{
	const float share = g_raid.launched_total > 0 ? (float)g_raid.downed_total / (float)g_raid.launched_total : 0.0f;
	if( share >= 0.75f && g_raid.deaths == 0 ) return "Navy Cross";
	if( share >= 0.5f ) return "Silver Star";
	if( share >= 0.25f ) return "Bronze Star";
	return "Purple Heart";
}

static void RaidScoreScreen( void )
{
	RaidCenterAll( UTIL_VarArgs(
		"THE RAID IS OVER\n\nWaves survived: %d\nPlanes shot down: %d of %d\nTimes killed: %d\n\n%s",
		g_raid.wave, g_raid.downed_total, g_raid.launched_total, g_raid.deaths, RaidRating() ) );
}

static void RaidOver( float now )
{
	g_raid.phase = RAID_OVER;
	g_raid.next_phase = now + 20.0f;
	g_raid.next_score = now + 2.0f;
	RaidScoreScreen();
	ALERT( at_console, "AIRRAID OVER: %d waves, %d of %d planes down, %d defender deaths, %s\n", g_raid.wave,
		g_raid.downed_total, g_raid.launched_total, g_raid.deaths, RaidRating() );
}

/* Probe only (ph_probe_cpwalk 1, objective play with ph_airraid 0): a headless Dolphin run has no pad, so every
 * 12 s the human is set down on the next dod_control_point and stands in its capture sphere. */
unsigned DodGC_HeapLowestKB( void );
static void ProbeControlPointWalk( float now )
{
	static float next;
	static int index;
	if( now < next - 60.0f )
		next = 0.0f;	/* a new map: the clock restarted */
	if( now < next )
		return;
	next = now + 8.0f;
	CBasePlayer *pl = (CBasePlayer *)UTIL_PlayerByIndex( 1 );
	if( !pl || !pl->IsAlive() || pl->IsObserver() || DodGC_PlayerTeam( pl ) == 0 )
		return;
	CBaseEntity *points[8];
	int n = 0;
	CBaseEntity *e = NULL;
	while( n < 8 && ( e = UTIL_FindEntityByClassname( e, "dod_control_point" )) != NULL )
		points[n++] = e;
	if( !n )
		return;
	CBaseEntity *cp = points[index++ % n];
	Vector to = cp->pev->origin + Vector( 48, 0, 40 );
	UTIL_SetOrigin( pl->pev, to );
	pl->pev->velocity = g_vecZero;
	/* switch weapon at each stop, so a view model that lost its slot has to load back */
	static const char *slots[] = { "weapon_crowbar\n", "weapon_handgrenade\n", "weapon_crowbar\n", "\n" };
	if( ( index - 1 ) % 4 < 3 )
		pl->SelectItem( "weapon_crowbar" );
	if( ( index - 1 ) % 4 == 1 )
		pl->SelectItem( "weapon_handgrenade" );
	if( ( index - 1 ) % 4 == 3 )
		pl->SelectLastItem();
	{
		char line[96];
		snprintf( line, sizeof( line ), "probe %s: lowest free heap %u KB", STRING( cp->pev->targetname ), DodGC_HeapLowestKB() );
		RaidCenter( pl, line );
	}
	ALERT( at_console, "AIRRAID PROBE at control point %s (%.0f %.0f %.0f), team %d, %s", STRING( cp->pev->targetname ),
		to.x, to.y, to.z, DodGC_PlayerTeam( pl ), slots[( index - 1 ) % 4] );
}

void DodAirRaid_Think( void )
{
	if( CVAR_GET_FLOAT( "ph_probe_cpwalk" ) != 0.0f && !DodAirRaid_Active() )
		ProbeControlPointWalk( gpGlobals->time );
	if( !DodAirRaid_Active() )
		return;
	const float now = gpGlobals->time;
	/* no bots and no grunts in the raid: the aircraft are the enemy */
	if( CVAR_GET_FLOAT( "dod_bots" ) != 0.0f )
		CVAR_SET_FLOAT( "dod_bots", 0.0f );
	if( CVAR_GET_FLOAT( "dod_grunts" ) != 0.0f )
		CVAR_SET_FLOAT( "dod_grunts", 0.0f );
	RaidFiresFrame( now );
	CBasePlayer *targets[32];
	const int people = RaidTargets( targets, 32 );
	switch( g_raid.phase ) {
	case RAID_WAIT_PLAYER:
		if( people > 0 ) {
			g_raid.phase = RAID_INTERMISSION;
			g_raid.next_phase = now + 5.0f;
			g_raid.wave = (int)RaidClampF( CVAR_GET_FLOAT( "ph_raid_startwave" ), 1.0f, 50.0f ) - 1;
			g_raid.downed_total = g_raid.launched_total = g_raid.deaths = 0;
			RaidCenterAll( strstr( STRING( gpGlobals->mapname ), "battleship" )
				? "Battleship Row, 7 December 1941\nAir raid! Man the guns and shoot them down"
				: "Hickam Field, 7 December 1941\nAir raid! Take cover and shoot them down" );
			EMIT_SOUND_DYN( ENT( targets[0]->pev ), CHAN_STATIC, RAID_SND_SIREN, 0.8f, ATTN_NONE, 0, 100 );
			if( CVAR_GET_FLOAT( "ph_probe_fires" ) != 0.0f ) {
				static const float spots[4][2] = { { -632, -1000 }, { 8, -1130 }, { 776, -1000 }, { 300, -600 } };
				for( int i = 0; i < 4; i++ )
					RaidGroundBlast( Vector( spots[i][0], spots[i][1], 0 ), targets[0]->pev, 0.0f, 300.0f, 40 );
				/* and two in front of the defender, so a capture sees them burn */
				UTIL_MakeVectors( targets[0]->pev->v_angle );
				for( int i = 0; i < 2; i++ ) {
					const Vector at = targets[0]->pev->origin + gpGlobals->v_forward * ( 700.0f + 500.0f * i )
						+ gpGlobals->v_right * ( i ? 260.0f : -200.0f );
					RaidStartFire( Vector( at.x, at.y, g_raid.arena.floor + 40.0f ), 40.0f, 1 );
				}
			}
			ALERT( at_console, "AIRRAID start: %d defender(s) on the tarmac\n", people );
		}
		break;
	case RAID_INTERMISSION:
		if( now >= g_raid.next_phase ) {
			const int cap = (int)RaidClampF( CVAR_GET_FLOAT( "ph_raid_maxplanes" ), 1.0f, (float)RAID_MAX_PLANES );
			g_raid.wave++;
			g_raid.to_spawn = 1 + g_raid.wave < cap ? 1 + g_raid.wave : cap;
			g_raid.launched_wave = 0;
			g_raid.downed_wave = 0;
			g_raid.next_spawn = now;
			g_raid.wave_end = now + 50.0f + 10.0f * g_raid.wave;
			g_raid.phase = RAID_WAVE;
			RaidCenterAll( UTIL_VarArgs( "Wave %d: %d aircraft inbound!\nPlanes down: %d", g_raid.wave,
				g_raid.to_spawn, g_raid.downed_total ) );
			ALERT( at_console, "AIRRAID WAVE %d: %d planes\n", g_raid.wave, g_raid.to_spawn );
		}
		break;
	case RAID_WAVE: {
		if( g_raid.to_spawn > 0 && now >= g_raid.next_spawn ) {
			RaidLaunch();
			g_raid.to_spawn--;
			g_raid.next_spawn = now + RANDOM_FLOAT( 1.0f, 2.0f );
		}
		const int alive = RaidAlive();
		if( now >= g_raid.wave_end ) {
			/* time is up: whoever is still flying finishes this run and goes home */
			g_raid.to_spawn = 0;
			for( int i = 0; i < RAID_MAX_PLANES; i++ ) {
				CPhStrafer *p = (CPhStrafer *)(CBaseEntity *)g_raid.planes[i];
				if( p )
					p->Retire();
			}
		}
		const int last_wave = (int)CVAR_GET_FLOAT( "ph_raid_waves" );
		if( g_raid.to_spawn == 0 && alive == 0 && last_wave > 0 && g_raid.wave >= last_wave ) {
			RaidOver( now );
			break;
		}
		if( g_raid.to_spawn == 0 && alive == 0 ) {
			g_raid.phase = RAID_INTERMISSION;
			g_raid.next_phase = now + 7.0f;
			RaidCenterAll( UTIL_VarArgs( "Wave %d over: %d of %d shot down\nPlanes down: %d", g_raid.wave,
				g_raid.downed_wave, g_raid.launched_wave, g_raid.downed_total ) );
			ALERT( at_console, "AIRRAID WAVE %d over: %d of %d shot down, %d total\n", g_raid.wave, g_raid.downed_wave,
				g_raid.launched_wave, g_raid.downed_total );
		}
		break;
	}
	case RAID_OVER:
		/* the score screen stays up, then a new raid begins for whoever is on the tarmac */
		if( now >= g_raid.next_phase ) {
			g_raid.phase = RAID_WAIT_PLAYER;
			g_raid.wave = 0;
			RaidFiresOut();
		}
		else if( now >= g_raid.next_score ) {
			g_raid.next_score = now + 2.0f;	/* centre prints fade: keep the score up */
			RaidScoreScreen();
		}
		break;
	}
	RaidCountDeaths();
	RaidGunsFrame( now );
	const float autogun = CVAR_GET_FLOAT( "ph_raid_autogun" );
	if( autogun >= 2.0f && people > 0 && g_raid.phase != RAID_OVER ) {
		if( !RaidAutoGunner( targets[0] ) )
			RaidAutogun( targets, people );
	}
	else if( autogun != 0.0f && people > 0 )
		RaidAutogun( targets, people );
	/* Frames per second of game time: on the listen route the server thinks once per rendered frame. */
	static int frames;
	static float frames_since;
	frames++;
	if( RaidLog() && now >= g_raid.next_status ) {
		const float span = now - frames_since;
		g_raid.next_status = now + 10.0f;
		ALERT( at_console, "AIRRAID status: wave %d phase %d, %d flying, %d to launch, %d down, %d defender(s), %.1f fps\n",
			g_raid.wave, (int)g_raid.phase, RaidAlive(), g_raid.to_spawn, g_raid.downed_total, people,
			span > 0.5f && frames_since > 0.0f ? (float)frames / span : 0.0f );
		frames = 0;
		frames_since = now;
	}
}
