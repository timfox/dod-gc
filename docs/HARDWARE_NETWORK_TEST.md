# Networking on a real GameCube: test checklist

Dolphin cannot show whether an adapter is detected, whether link comes up on your
switch, or whether the drivers survive real traffic. Run these in order and stop
at the first failure.

## What you need

- A GameCube that boots Swiss, with an SD card adapter.
- One Ethernet adapter: the retail Broadband Adapter or an ETH2SP1 (W5500) in
  Serial Port 1, or an ENC28J60/W5500 in Serial Port 2 or a card slot.
- A cable to your router or switch, and a PC on the same network.

## 1. Network test program (no game data)

```bash
scripts/setup-network-toolchain.sh
```

```bash
DEVKITPPC=/opt/devkitpro/devkitPPC DEVKITPRO="$PWD/out/network-toolchain/devkitpro" ENGINE/utils/gc-netdiag/build.sh out/netdiag
```

`ENGINE` is your xash3d-gc checkout. On the PC, start the echo helper and leave it running:

```bash
python3 ENGINE/utils/gc-netdiag/netdiag_peer.py
```

Copy `out/netdiag/netdiag.dol` to the SD card and start it from Swiss. It finds
the PC by broadcast. It saves `netdiag.txt` to the card; send that file back.

Optional `netdiag.cfg` in the card root:

```text
static 192.168.1.50 255.255.255.0 192.168.1.1
peer 192.168.1.10
master your.master.host 8080
```

| Line | Good | If it fails |
| --- | --- | --- |
| `adapter:` | names your adapter and port | reseat it; note the model |
| `link: up in N ms` | under 30 s | cable, switch port, DHCP; try `static` |
| `address:` / `mac:` | an address on your LAN | two consoles must show different MACs |
| `dns:` | at least one `ok` | router DNS or firewall |
| `tcp:` | `HTTP/1.1 200` | internet access or firewall |
| `peer:` / `udp` | 49 or 50 of 50 at every size | note the sizes that lose packets |

Dolphin lost 6 to 13 of 50 replies at 512 bytes and up. All requests reached the
PC, so the loss is on the way back; hardware numbers tell us whether that is the
emulator or the driver.

Also try once with the cable unplugged: it must finish with a clear failure, not hang.

## 2. The game

**Not ready yet.** On 2026-12-14 the networking disc built from `main` and engine
`master` brought the adapter up in Dolphin and then stopped with
"Couldn't find game directory 'dod'" (MEM1 is nearly full). Run section 1 now;
run this section once a networking disc reaches the menu.

1. Boot a networking disc (`scripts/build-network-pair.sh`, see NETWORKING.md).
2. When multiplayer starts, a panel reads "connecting", then "connected <ip>" or
   the reason it failed. After a DHCP timeout, starting multiplayer again picks
   up a late reply. Other failures need a reboot.
3. LAN: PC or second console joins; play 10 minutes, watch for freezes.
4. Pull the cable for 10 seconds during a match and plug it back.
5. Hosting over the internet: forward UDP 27015 to the console.
6. Send back `xash3d/dod/logs/swiss-evidence.txt` (lines starting `network`).

## Watch for

- An SD Gecko in Slot A shares the bus with the Broadband Adapter. Prefer SD2SP2.
- SD2SP2 and an SP2 Ethernet adapter cannot be used together.
