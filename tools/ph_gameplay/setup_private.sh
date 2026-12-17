#!/usr/bin/env bash
# Recreate the private build area /dev/shm/phg after a reboot (tmpfs). Never touches shared trees.
# usage: setup_private.sh   (engine + hlsdk copies come from /mnt/datasets/dodgc-japan)
set -euo pipefail
P=/dev/shm/phg; WT=/dev/shm/ph-gameplay-claude; PH=/home/tim/Desktop/dodpt-gc/pearl-harbor
STEAM=/home/tim/snap/steam/common/.local/share/Steam/steamapps/common/Half-Life
mkdir -p $P/tmp $P/out $P/runs $P/content/{maps,sprites,media,sound/ambience,sound/weapons,sound/ph,models}
[[ -d $P/engine ]] || { cp -a /mnt/datasets/dodgc-japan/engine $P/engine; ( cd $P/engine && patch -p1 < $WT/tools/ph_gameplay/engine-raid-sprites.diff ); }
[[ -d $P/hlsdk-portable ]] || cp -a /mnt/datasets/dodgc-japan/hlsdk-portable $P/hlsdk-portable
cp -f $PH/out/december7th_capture_lane_aaa/disc/xash3d/dod/sprites/ph_aircraft_*_8dir.spr $P/content/sprites/
cp -f $PH/out/december7th_continuous_expanded/sky/media/sky_ph_kloppenheim*.cmp $P/content/media/
D=$STEAM/dod/sound; O=$P/content/sound
c(){ ffmpeg -v error -y -ss $2 -i $D/$1 -t $3 -ar 11025 -ac 1 -c:a pcm_u8 \
  -af "afade=t=in:d=0.08,afade=t=out:st=$(python3 -c "print($3-0.15)"):d=0.15" $O/$1; }
c ambience/fd_flyby1.wav 16.9 1.45; c ambience/flybycrash.wav 29.3 1.45; c ambience/siren.wav 0 1.45
c weapons/mg34_shoot.wav 0 0.7; c weapons/explode3.wav 0 1.45
# manned AA gun (ph_aa_gun): the stock .30 cal burst and overheat, under their own names
mkdir -p $O/ph
ffmpeg -v error -y -i $D/weapons/30cal_shoot.wav -t 0.36 -ar 11025 -ac 1 -c:a pcm_u8 -af "afade=t=out:st=0.30:d=0.06" $O/ph/aa30cal.wav
ffmpeg -v error -y -i $D/weapons/mgoverheat.wav -t 1.45 -ar 11025 -ac 1 -c:a pcm_u8 -af "afade=t=out:st=1.3:d=0.15" $O/ph/aa_overheat.wav
# round 5 raid foley: stock DoD recordings only, cut and resampled, nothing synthesized (STATUS.md lists the gaps)
cp_ph(){ ffmpeg -v error -y -ss $2 -i $D/$1 -t $3 -ar 11025 -ac 1 -c:a pcm_u8 \
  -af "afade=t=in:d=0.06,afade=t=out:st=$(python3 -c "print($3-0.15)"):d=0.15" $O/ph/$4; }
cp_ph ambience/flyby.wav 2.3 1.4 drone.wav          # steady prop engine: the drone of a plane at altitude
cp_ph ambience/fd_flyby2.wav 9.9 1.4 dive.wav       # the loudest pass, played pitched up as the dive
cp_ph weapons/mortar_incoming.wav 0.85 1.45 bombfall.wav  # incoming-shell whistle, for the falling bomb
cp_ph weapons/explodewater.wav 0 1.45 splash.wav    # bomb in the harbour
cp_ph ambience/burning1.wav 0 1.45 burn.wav         # fires on decks, roofs and wrecks
cp_ph ambience/aa3.wav 0 1.1 flak.wav               # distant anti-aircraft bursts
cp_ph weapons/hit_metal1.wav 0 0.6 hitmetal.wav     # strafing rounds on steel
python3 -B $WT/tools/ph_gameplay/build_aa_gun_sprite.py $P/content/sprites/ph_m2_aa_8dir.spr
python3 -B $WT/tools/ph_gameplay/build_m2_fp_sprite.py $P/content/sprites/ph_m2_fp.spr
python3 -B $WT/tools/ph_gameplay/build_parked_plane_sprites.py $P/content/sprites
mkdir -p $P/mapwork
python3 $WT/tools/ph_gameplay/build_hickam_map.py $P/mapwork/dod_ph_hickam.map --compile $P/content/maps > $P/mapwork/compile.log 2>&1
python3 $WT/tools/ph_gameplay/build_wheeler_map.py $P/mapwork/dod_ph_wheeler.map --compile $P/content/maps > $P/mapwork/wheeler.log 2>&1
python3 $WT/tools/ph_gameplay/build_battleshiprow_map.py $PH/out/december7th_capture_lane_aaa/source-map.bsp $P/content/maps/dod_ph_battleshiprow.bsp
cp -f $WT/tools/ph_gameplay/build_private.sh $P/build.sh; cp -f $WT/tools/ph_gameplay/capture_private.sh $P/capture.sh
chmod +x $P/build.sh $P/capture.sh
ls -la $P/content/*/ | head -40
