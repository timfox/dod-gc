#!/usr/bin/env bash
# Build native GameCube Ethernet drivers in a private devkitPro overlay.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${DODGC_SYSTEM_DEVKITPRO:-/opt/devkitpro}"
DEST="${DODGC_NETWORK_TOOLCHAIN:-$ROOT/out/network-toolchain}"
OGC_REV=30134d2f98b1c0d65023089b8cd4ac9de3cbe2c7
FAT_REV=b3f286561f4d2e0495f07af5c0952aba1524cdcd
[[ -x "$BASE/devkitPPC/bin/powerpc-eabi-gcc" ]] || { echo "missing devkitPPC under $BASE" >&2; exit 1; }
mkdir -p "$DEST/sources" "$DEST/devkitpro/libogc2/gamecube/lib"
# The game-code SDK build still looks for classic libogc under DEVKITPRO.
for entry in devkitPPC tools portlibs libogc; do
	[[ -e "$BASE/$entry" ]] && ln -sfn "$BASE/$entry" "$DEST/devkitpro/$entry"
done
checkout() {
	local url=$1 dir=$2 rev=$3
	if [[ ! -d "$dir/.git" ]]; then
		git clone "$url" "$dir"
	fi
	[[ "$(git -C "$dir" rev-parse HEAD)" == "$rev" ]] || git -C "$dir" checkout --detach "$rev"
}
checkout https://github.com/timfox/libogc2.git "$DEST/sources/libogc2" "$OGC_REV"
checkout https://github.com/timfox/libfat.git "$DEST/sources/libfat" "$FAT_REV"
export DEVKITPRO="$DEST/devkitpro" DEVKITPPC="$BASE/devkitPPC"
# Lean lwIP pools (PBUF_POOL_SIZE 24, MEM_SIZE 64K): the stock desktop-sized pools cost
# ~420 KiB of MEM1 .bss and starve the engine heap on BBA-linked builds. Idempotent.
# Order matters: the link-wait patch is made on top of the receive fix.
for patch in libogc2-lwip-lean.patch libogc2-eth-rx-validate.patch libogc2-wiznet-link-wait.patch \
		libogc2-lwip-netbuf.patch libogc2-iso-directory.patch libogc2-bba-probe-lock.patch libogc2-lwip-ring.patch; do
	patch_path="$ROOT/scripts/patches/$patch"
	# This one has grown since it was first applied: a toolchain holding the older version starts over from upstream.
	if [[ "$patch" == libogc2-iso-directory.patch ]] \
			&& ! git -C "$DEST/sources/libogc2" apply --check --reverse "$patch_path" 2>/dev/null; then
		git -C "$DEST/sources/libogc2" checkout -- libiso9660/iso9660.c
	fi
	if git -C "$DEST/sources/libogc2" apply --check "$patch_path" 2>/dev/null; then
		git -C "$DEST/sources/libogc2" apply "$patch_path"
		PATCHED=1
	elif ! git -C "$DEST/sources/libogc2" apply --check --reverse "$patch_path" 2>/dev/null; then
		echo "error: $patch neither applies nor is already applied" >&2
		exit 1
	fi
done
export PATH="$BASE/tools/bin:$DEVKITPPC/bin:$PATH"
# libogc2's unused MP3 player wrappers need the libmad declarations to build.
# They are not linked by this port. libmad itself must match libogc2 if used.
export C_INCLUDE_PATH="${DODGC_LIBMAD_INCLUDE:-$BASE/libogc/include}${C_INCLUDE_PATH:+:$C_INCLUDE_PATH}"
[[ -z "${PATCHED:-}" ]] || make -C "$DEST/sources/libogc2" clean
make -C "$DEST/sources/libogc2" cube -j"${DODGC_BUILD_JOBS:-4}"
cp -a "$DEST/sources/libogc2/include/." "$DEVKITPRO/libogc2/gamecube/include/"
cp "$DEST/sources/libogc2/lib/cube/"*.a "$DEVKITPRO/libogc2/gamecube/lib/"
cp "$DEST/sources/libogc2/gamecube_rules" "$DEVKITPRO/libogc2/"
cp "$DEST/sources/libogc2/"*_license.txt "$DEVKITPRO/libogc2/"
make -C "$DEST/sources/libfat" include/libfatversion.h
make -C "$DEST/sources/libfat/libogc2" PLATFORM=gamecube BUILD=gamecube_release -j"${DODGC_BUILD_JOBS:-4}"
cp "$DEST/sources/libfat/libogc2/gamecube/lib/libfat.a" "$DEVKITPRO/libogc2/gamecube/lib/"
cp "$DEST/sources/libfat/include/"*.h "$DEVKITPRO/libogc2/gamecube/include/"
{
	printf 'libogc2=%s\nlibfat=%s\n' "$OGC_REV" "$FAT_REV"
	"$DEVKITPPC/bin/powerpc-eabi-gcc" --version | head -1
	sha256sum "$DEVKITPRO/libogc2/gamecube/lib/libbba.a" "$DEVKITPRO/libogc2/gamecube/lib/libiso9660.a"
} > "$DEST/versions.txt"
echo "Native network toolchain ready: $DEVKITPRO"
