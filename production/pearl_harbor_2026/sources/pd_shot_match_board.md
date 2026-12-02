# PD shot-match board — Pearl Harbor Dec 7 campaign

Updated: 2026-12-01 America/Los_Angeles

## Locked public-domain sources

| ID | Work | Catalog / ID | Rights | Local extract |
|---|---|---|---|---|
| PD-DEC7-LONG | *December 7th* (Long Version, 1943), Ford/Toland, OSS Field Photographic | NARA NAID [40099](https://catalog.archives.gov/id/40099) / Local ID 226.1; IA [gov.ntis.ava18528vnb1](https://archive.org/details/gov.ntis.ava18528vnb1) | US Gov work / IA mark `license:http://creativecommons.org/licenses/publicdomain/` | `/home/tim/Desktop/dodpt-gc/film-reference/december7th-40-45/`, `.../december7th-45-55/` (40–55 min attack reels) |
| PD-DEC7-IA-ALT | Same film, NARA transfer on IA | IA [gov.archives.arc.40099.bl](https://archive.org/details/gov.archives.arc.40099.bl) (CC0 1.0 mark on item) | CC0 / US Gov | (remote; use for rights cross-check) |
| PD-COMBAT-INDEX | Pearl Harbor Attack Film (combat visual info; Arizona/Oklahoma/Nevada/Oglala beats) | Described at [The Archive Project](https://thearchiveproject.com/video/330-dimoc-dndee161692_1) (OSD combat visual series) | US Gov combat film (verify per reel before publish) | Not yet ingested locally — drama targets only until pull |
| PD-NPC-16440 | Navy outtake “Result of Pearl Harbor raid” | NARA/Navy ref NPC-16440 (~8:10); PD listings e.g. [buyoutfootage pd_dc_324](https://www.buyoutfootage.com/pages/titles/pd_dc_324.php) | Listed Public Domain (US Gov/Navy) | Not yet ingested — aftermath boat/hill pans |
| PD-NHHC-DAUGHTRY | Pearl Harbor attack footage (CWO4 Clyde Daughtry copy) | NHHC commemorations toolkit [Digital Resources](https://www.history.navy.mil/browse-by-topic/commemorations-toolkits/wwii/pearl-harbor/resources.html) | US Navy historical release (confirm use terms per clip) | Remote reference for Nevada underway / Oglala roll |

Primary match reel for engine cameras: **PD-DEC7-LONG 45:00–55:00** (attack act), already broken into 251 auto candidates / 155 engine setups in `pearl-harbor/out/december7th_recreation/`.

## Policy (Tim hard correction 2026-12-01)

- Greybox `ph-complete-reload` cuts are **WIP/dated only** — zero approved minutes.
- Approved minutes require **new** Dolphin captures of PD-matched setups (composition/pacing/drama), not re-packages of the old reload editorial.
- Dramatized composites stay labeled as reconstruction.

## Capture job completed

- ISO: `/home/tim/Desktop/dodpt-gc/pearl-harbor/out/december7th_recreation/december7th-reference-cut.iso`
- Authored span: 600.0 s (155 shots SQ13_SH001–…)
- Unit: `ph-pd-dec7-refcut2.service`
- Dump dir: `/dev/shm/ph-pd-capture/dec7-refcut-20261201-165936` (155/155 CINE DONE)
- Raw NEW master: store `media/pd-matched-2026-12-01/pd_dec7_refcut_full_NEW.mp4` (765.7 s)
- Approved cin/doc exports from that master only

## Wave 2 expansion (2026-12-01)

- Added `december7th_40_55` (197 setups / 900 s authored, PD 40:00–55:00) for Battleship Row / Arizona / airfields / rescue coverage beyond the first 45–55 refcut.
- Added attack-corrections focused aircraft drama ISO and directed-scale / directed-final continuous ISOs.
- Greybox remains quarantined (0 approved).

## Shot-match board (wave 1 captured + wave 2 queued)

| match_id | PD source | PD time (film) | Engine shot | Setup | Drama intent | Capture job | Status |
|---|---|---|---|---|---|---|---|
| PDM-W1-REF | PD-DEC7-LONG | 45:00–55:00 | SQ13_* | wave1_refcut_155 | Full 45–55 attack act (prior NEW capture) | CAP-PD-DEC7-REFCUT-20261201 | captured_new |
| PDM-W2-001 | PD-DEC7-LONG | 40:54.188–41:01.395 | SQ13_SH009 | rescue_wide | Launch crosses quiet harbor | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-002 | PD-DEC7-LONG | 46:55.048–47:02.189 | SQ13_SH056 | formation_side | Aircraft across smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-003 | PD-DEC7-LONG | 52:24.645–52:30.384 | SQ13_SH150 | hickam_wide | Airfield smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-004 | PD-DEC7-LONG | 49:29.670–49:34.141 | SQ13_SH098 | arizona_wide | Arizona smoke column | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-005 | PD-DEC7-LONG | 51:37.531–51:41.268 | SQ13_SH138 | california_wide | Ship surrounded by spray and smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-006 | PD-DEC7-LONG | 50:19.853–50:23.323 | SQ13_SH115 | gun_medium | Gun station with smoke behind | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-007 | PD-DEC7-LONG | 54:16.423–54:19.760 | SQ13_SH182 | formation_wide | Distant aircraft over harbor | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-008 | PD-DEC7-LONG | 54:36.777–54:39.847 | SQ13_SH189 | california_wide | Battleship firing | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-009 | PD-DEC7-LONG | 50:17.150–50:19.853 | SQ13_SH114 | california_wide | California firing through smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-010 | PD-DEC7-LONG | 53:55.302–53:57.971 | SQ13_SH174 | gun_medium | Gun crew against smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-011 | PD-DEC7-LONG | 54:06.680–54:09.349 | SQ13_SH178 | gun_low | Gun barrel against smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-012 | PD-DEC7-LONG | 53:38.652–53:41.188 | SQ13_SH167 | gun_low | Gun against smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-013 | PD-DEC7-LONG | 54:19.760–54:22.262 | SQ13_SH183 | hickam_wide | Aircraft across black smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-014 | PD-DEC7-LONG | 54:59.066–55:00.000 | SQ13_SH197 | rescue_wide | Tug and burning harbor | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-015 | PD-DEC7-LONG | 44:03.177–44:32.539 | SQ13_SH037 | formation_wide | Distant formation with long hold | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-016 | PD-DEC7-LONG | 45:00.000–45:45.312 | SQ13_SH043 | formation_wide | Incoming formation above cloud | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-017 | PD-DEC7-LONG | 46:10.504–46:20.781 | SQ13_SH047 | hickam_wide | Hickam waterfront | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-018 | PD-DEC7-LONG | 47:02.189–47:12.099 | SQ13_SH057 | hickam_blast | Impact plume | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-019 | PD-DEC7-LONG | 44:32.539–44:41.281 | SQ13_SH038 | formation_wide | Formation approaches | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-020 | PD-DEC7-LONG | 50:50.217–50:58.659 | SQ13_SH126 | gun_detail | Ammunition belt and gun mechanism | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-021 | PD-DEC7-LONG | 46:20.781–46:29.156 | SQ13_SH048 | formation_side | Bombers in profile | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-022 | PD-DEC7-LONG | 41:09.303–41:17.477 | SQ13_SH012 | harbor_aerial | Harbor aerial continuation | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-023 | PD-DEC7-LONG | 51:25.419–51:33.327 | SQ13_SH136 | gun_medium | Gunner at burning station | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-024 | PD-DEC7-LONG | 50:10.511–50:17.150 | SQ13_SH113 | formation_wide | High bomber formation | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-025 | PD-DEC7-LONG | 53:33.113–53:38.652 | SQ13_SH166 | hickam_blast | Airfield blasts | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-026 | PD-DEC7-LONG | 52:10.297–52:15.636 | SQ13_SH147 | rescue_wide | Rescue boat beside damaged ship | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-027 | PD-DEC7-LONG | 46:45.672–46:50.811 | SQ13_SH054 | hickam_wide | Burning flight line | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-028 | PD-DEC7-LONG | 46:29.156–46:34.194 | SQ13_SH049 | formation_wide | Distant formation | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-029 | PD-DEC7-LONG | 41:04.831–41:09.303 | SQ13_SH011 | harbor_aerial | Broad harbor aerial | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-030 | PD-DEC7-LONG | 48:24.771–48:29.109 | SQ13_SH080 | gun_low | Low angle antiaircraft gun | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-031 | PD-DEC7-LONG | 49:25.732–49:29.670 | SQ13_SH097 | harbor_aerial | Harbor establishing aerial | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-032 | PD-DEC7-LONG | 53:42.823–53:46.627 | SQ13_SH169 | gun_detail | Gun mechanism close-up | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-033 | PD-DEC7-LONG | 52:20.974–52:24.645 | SQ13_SH149 | rescue_wide | Rescue launch against burning ship | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-034 | PD-DEC7-LONG | 44:56.430–45:00.000 | SQ13_SH042 | formation_wide | Return to incoming formation | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-035 | PD-DEC7-LONG | 41:01.395–41:04.831 | SQ13_SH010 | harbor_aerial | Calm harbor and anchored ships | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-036 | PD-DEC7-LONG | 53:25.005–53:28.342 | SQ13_SH163 | hickam_wide | Burning airfield | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-037 | PD-DEC7-LONG | 46:37.264–46:40.467 | SQ13_SH052 | hickam_blast | Hickam impact | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-038 | PD-DEC7-LONG | 54:33.574–54:36.777 | SQ13_SH188 | formation_side | Three aircraft approach | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-039 | PD-DEC7-LONG | 54:03.710–54:06.680 | SQ13_SH177 | smoke_sky | Smoke and falling debris | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-040 | PD-DEC7-LONG | 54:24.665–54:27.501 | SQ13_SH185 | gun_detail | Crew fires gun mechanism | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-041 | PD-DEC7-LONG | 47:22.209–47:24.912 | SQ13_SH060 | hickam_wide | Aircraft over burning hangars | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-042 | PD-DEC7-LONG | 47:32.719–47:35.355 | SQ13_SH065 | plane_high | Aircraft through smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-043 | PD-DEC7-LONG | 51:15.309–51:17.878 | SQ13_SH133 | smoke_sky | Sky obscured by smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-044 | PD-DEC7-LONG | 50:36.136–50:38.539 | SQ13_SH119 | california_wide | California with shell splash | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-045 | PD-DEC7-LONG | 54:22.262–54:24.665 | SQ13_SH184 | gun_low | Low angle gun crew | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-046 | PD-DEC7-LONG | 48:29.109–48:31.445 | SQ13_SH081 | hickam_blast | Airfield impact near building | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-047 | PD-DEC7-LONG | 47:38.292–47:40.627 | SQ13_SH067 | hickam_wide | Burning airfield | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-048 | PD-DEC7-LONG | 48:08.222–48:10.557 | SQ13_SH074 | plane_head | Aircraft approaches through smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-049 | PD-DEC7-LONG | 53:57.971–54:00.140 | SQ13_SH175 | gun_detail | Gun sight insert | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-050 | PD-DEC7-LONG | 46:34.194–46:36.296 | SQ13_SH050 | formation_side | Near bomber pass | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-051 | PD-DEC7-LONG | 51:59.052–52:01.121 | SQ13_SH143 | interior_run | Crew silhouettes through smoke | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-052 | PD-DEC7-LONG | 49:51.992–49:53.994 | SQ13_SH106 | gun_medium | Antiaircraft gun crew | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-053 | PD-DEC7-LONG | 51:07.801–51:09.803 | SQ13_SH130 | formation_side | Bombers release bombs | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-054 | PD-DEC7-LONG | 49:42.482–49:43.450 | SQ13_SH103 | formation_wide | Bombers overhead | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-055 | PD-DEC7-LONG | 43:41.722–43:47.327 | SQ13_SH032 | plane_high | Incoming aircraft | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-056 | PD-DEC7-LONG | 54:53.694–54:59.066 | SQ13_SH196 | interior_run | Sailor runs down passage | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-057 | PD-DEC7-LONG | 46:40.467–46:45.672 | SQ13_SH053 | plane_high | Aircraft overhead | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-058 | PD-DEC7-LONG | 43:54.635–43:59.806 | SQ13_SH035 | plane_high | Aircraft through cloud | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-059 | PD-DEC7-LONG | 47:40.627–47:44.631 | SQ13_SH068 | plane_high | Aircraft through cloud | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2-060 | PD-DEC7-LONG | 51:45.606–51:49.576 | SQ13_SH140 | interior_run | Crew inside burning compartment | CAP-PD-DEC7-4055-20261201 | queued |
| PDM-W2C-061 | PD-DEC7-LONG | 44:32.539–44:41.281 | SQ13_SH038 | formation_wide | attack-correction Formation approaches | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-062 | PD-DEC7-LONG | 50:10.511–50:17.150 | SQ13_SH113 | formation_wide | attack-correction High bomber formation | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-063 | PD-DEC7-LONG | 44:56.430–45:00.000 | SQ13_SH042 | formation_wide | attack-correction Return to incoming formation | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-064 | PD-DEC7-LONG | 54:33.574–54:36.777 | SQ13_SH188 | formation_side | attack-correction Three aircraft approach | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-065 | PD-DEC7-LONG | 54:03.710–54:06.680 | SQ13_SH177 | smoke_sky | attack-correction Smoke and falling debris | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-066 | PD-DEC7-LONG | 47:32.719–47:35.355 | SQ13_SH065 | plane_high | attack-correction Aircraft through smoke | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-067 | PD-DEC7-LONG | 46:34.194–46:36.296 | SQ13_SH050 | formation_side | attack-correction Near bomber pass | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-068 | PD-DEC7-LONG | 49:42.482–49:43.450 | SQ13_SH103 | formation_wide | attack-correction Bombers overhead | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-069 | PD-DEC7-LONG | 43:54.635–43:59.806 | SQ13_SH035 | plane_high | attack-correction Aircraft through cloud | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-070 | PD-DEC7-LONG | 47:40.627–47:44.631 | SQ13_SH068 | plane_high | attack-correction Aircraft through cloud | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-071 | PD-DEC7-LONG | 43:41.722–43:47.327 | SQ13_SH032 | plane_high | attack-correction Incoming aircraft | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-072 | PD-DEC7-LONG | 48:18.732–48:21.935 | SQ13_SH078 | plane_head | attack-correction Aircraft head-on | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-073 | PD-DEC7-LONG | 48:44.992–48:47.761 | SQ13_SH086 | plane_head | attack-correction Aircraft head-on | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-074 | PD-DEC7-LONG | 54:14.388–54:16.423 | SQ13_SH181 | plane_fall | attack-correction Aircraft meets water | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-075 | PD-DEC7-LONG | 54:09.349–54:11.151 | SQ13_SH179 | plane_head | attack-correction Attacking aircraft approaches | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-076 | PD-DEC7-LONG | 50:38.539–50:40.140 | SQ13_SH120 | plane_head | attack-correction Aircraft head-on | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-077 | PD-DEC7-LONG | 48:50.130–48:51.698 | SQ13_SH088 | plane_head | attack-correction Aircraft approaches | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-078 | PD-DEC7-LONG | 50:59.960–51:05.299 | SQ13_SH128 | plane_side | attack-correction Distant aircraft banks | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-079 | PD-DEC7-LONG | 51:41.268–51:45.606 | SQ13_SH139 | plane_side | attack-correction Banking aircraft | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2C-080 | PD-DEC7-LONG | 50:47.014–50:48.348 | SQ13_SH124 | plane_marking | attack-correction Aircraft underside | CAP-PD-DEC7-CORR-20261201 | queued |
| PDM-W2-DIR-001 | PD-DEC7-LONG | 40:00–55:00 | directed_* | directed_scale_retakes | Scale/drama retakes — Battleship Row & air attack emphasis | CAP-PD-DEC7-SCALE-20261201 | queued |
| PDM-W2-DIR-002 | PD-DEC7-LONG | 40:00–55:00 | directed_* | directed_final | Directed final continuous PD recreation (40–55 expanded) | CAP-PD-DEC7-DIRFINAL-20261201 | queued |

Wave1 detail rows (155 setups) remain in CAP-PD-DEC7-REFCUT capture; see `december7th_recreation/shot-map.csv`.

