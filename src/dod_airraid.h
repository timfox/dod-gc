/* Pearl Harbor air raid: Japanese aircraft strafe and bomb the tarmac in escalating waves; the player shoots them
 * down with the Thompson. See dod_airraid.cpp. */
#ifndef DOD_AIRRAID_H
#define DOD_AIRRAID_H

class CBasePlayer;
struct DodWeaponDef;

/* A new map (CHalfLifeDoD constructor): forget the last map's arena and waves. */
void DodAirRaid_Init( void );
/* Every server frame (CHalfLifeDoD::Think): the wave director. */
void DodAirRaid_Think( void );
/* The map has an info_ph_airraid arena and ph_airraid is not 0. */
int DodAirRaid_Active( void );
/* the pad menu (ph_menu): 1 when it took the D-pad command */
int DodAirRaid_MenuCommand( class CBasePlayer *pl, const char *cmd );
/* The primary gun a human gets while the raid runs (the Thompson for the Allies), or the class gun. */
const DodWeaponDef *DodAirRaid_PrimaryFor( int team, int is_bot, const DodWeaponDef *class_gun );

#endif
