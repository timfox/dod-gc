# Pearl Harbor event maps: one shared base, a map per event state

Status: plan only, nothing built (29 Nov 2026). The complete cut that exists today is `film-complete/`
(see its README); this is the longer-term design that follows from it.

## Goal

One shared base of geometry and a set of event maps that change over time, like USD layers: `m1e1a`,
`m1e1b`, ... `m1e1e` and so on, each one the harbour at a later point in the attack. Moving between them
should look like the tram ride in the Half-Life campaign: a continuous camera move hides the hand-over, with
as little load time as the engine allows. The whole film is recorded in real time from the engine in
Dolphin.

For now black gaps are acceptable: the output is for social media and gaps are cut in the edit. The design
below keeps that as the first stage and treats shorter loads as later stages.

## How it maps onto what exists

| Idea | What exists today |
|---|---|
| Base layer | One BSP family on one coordinate frame. The old map is `ph_full_attack` (v29, schematic). The chart frame is the harbour map `ph_full_attack_harbor` (`claude-cinematic-notes/map_transform_v29_to_chart.md`). Rails are authored in one frame and refitted to the other (`tools/pearl_harbor/newmap/refit2.py`). |
| Override layers | The film's point entities (aircraft cards, crowd impostors, fx) are `film_imposter` entities that `graft.py` can copy onto another BSP's entity lump without recompiling. |
| Flattening | Each variant is a separate BSP: base geometry plus its entity lump (and, where hulls are world brushes, its brush edits). The engine only ever loads one BSP at a time. |
| Switching state | `build_long_iso.py --map-change SHOT:MAP`: the shot before SHOT ends into `PHMAP_<shot>`, which blanks the screen, points `lservercfgfile` at `ph/m_<shot>.cfg` and runs `changelevel MAP`. The cfg repeats the film settings and carries on. The hybrid cut uses this with 3-5 changes. `film-complete` uses it for same-map reloads. |
| Tram hop | The engine already does a landmark `changelevel` from the Half-Life tram map (`c0a0e` to `c1a0`): `engine/server/sv_init.c` (G68 "changelevel ready", G356 second hop) and `engine/server/sv_save.c` (G97-G100 lean landmark stash, used because a full save OOMs under MEM1). It carries the player across and re-grants weapons. It is not yet used by the film. |
| Real-time recording | `tools/pearl_harbor/run_long_dolphin_xvfb.sh`, started with `systemd-run` (see `film-complete/README.md`). |

Measured facts that shape the plan:
- A same-map `changelevel` releases the world arena and gives the heap back: about 103 KB free afterwards,
  against 17-22 KB free late in an un-reloaded run. This is why `film-complete` reloads every 12 shots.
- From the log, a reload takes about 5 s from "old world released" to server data, plus client load.
- `ph_full_attack.bsp` is 4.28 MB. The harbour port added 199 KB of BSS (NM2); the heap per shot is 14-26 KB
  free. A second resident map does not fit.

## Variant set (first proposal)

Names follow `m<family><event group><state>`. The 16 packet events (`data/pearl_harbor/events.json`) group
into five visible states:

| Variant | Events | Visible state |
|---|---|---|
| m1e1a | carrier_launch, ward_engagement, radar_contact, approach_oahu | Intact harbour, morning, no fires |
| m1e1b | first_wave_attack, torpedo_attacks | Torpedo wakes, first smoke, Oklahoma and West Virginia struck |
| m1e1c | oklahoma_capsize, arizona_explosion | Oklahoma listing, Arizona burning, magazine smoke |
| m1e1d | defenses_organize, first_wave_withdrawal, rescue_and_damage_control | West Virginia settled, rescue boats, smoke over the harbour |
| m1e1e | second_wave_arrival, nevada_sortie, continued_attacks, japanese_withdrawal, aftermath | Nevada beached in the channel, further fires, final state |

In `events.json` the first three events have their own locations (`carrier_stage`, `harbor_entrance`,
`opana_radar`), so `m1e1a` may need to keep those staged areas or hand them to a separate family. Further
families (`m2...`) can cover other locations, such as the airfields, with the same naming.

## Stages

Each stage is a separate decision. Only stage 1 needs no engine change.

1. **Variants with black gaps (no engine work).**
   - Check how the ships are built. The chart whitebox BSP has only worldspawn and spawn entities, so its
     ships are world brushes. The v29 film map has nine `func_train` silhouettes that can be posed with
     origin and angles. The real harbour map's ship entities are not yet checked.
   - Write a variant generator: base BSP plus a per-variant override list gives one BSP per variant. Check
     that the brush data (lump hash) is identical across variants unless a hull edit is intended.
   - Prototype `m1e1a` to `m1e1b` across one event and measure the black gap and the heap after the change.
   - Then build the five-variant film with the existing `--map-change` mechanism. Expect about 5 s of black per
     transition, and the heap is restored at each one.
2. **Tram-style hops with the existing engine path.**
   - Put an `info_landmark` at the same world position in every variant so the camera and any carried
     entities stay continuous.
   - Try the landmark `changelevel` (the G68/G100 path) in place of the blank-and-reload, and cover the load
     with a continuous camera move.
   - Measure the load time and what the film state does across the hop (cine clock, music bed, cast).
3. **Shorter or no loading (engine work, only with approval).** Options: an in-place world swap that replaces
   entities and brushes without `changelevel`; a streamed BSP load that overlaps the end of the current shot;
   resident shared geometry so each variant stores only its differences. Each needs memory the film does not
   have (BSS, heap, ARAM, which also holds the 3.65 MB animation pack).

## Risks and open questions

- **Memory:** the heap and BSS limits above are what ended the earlier harbour ports. Any resident-map idea has
  to start from them.
- **Hull states:** a listing or sunk ship is a brush edit if hulls are world brushes, a pose if they are
  entities. This decides how much of stage 1 is cheap.
- **Film state across a hop:** the cine clock, the music bed offset and the cast are set by `cfg` per shot
  today; a landmark hop has not been tried with them.
- **Grouping:** whether five event groups are the right ones, or some should be split.
- **Packet times:** `historical_time_hst` is editorial and differs from the historical record in places; the
  variant boundaries follow the packet, not the record.
