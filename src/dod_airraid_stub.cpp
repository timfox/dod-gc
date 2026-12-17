/* Stands in for dod_airraid.cpp on discs with no Pearl Harbor map (DODGC_AIRRAID=0). The full mode is ~30 KB of
 * code, and on the GameCube code shares MEM1 with the game heap. */
#include "extdll.h"
#include "util.h"
#include "cbase.h"
#include "dod_airraid.h"

void DodAirRaid_Init( void ) {}
void DodAirRaid_Think( void ) {}
int DodAirRaid_Active( void ) { return 0; }
int DodAirRaid_MenuCommand( CBasePlayer *, const char * ) { return 0; }
const DodWeaponDef *DodAirRaid_PrimaryFor( int team, int is_bot, const DodWeaponDef *class_gun )
{
	(void)team; (void)is_bot;
	return class_gun;
}
