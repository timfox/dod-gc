# Day 1 inventory + measured throughput

Date: 2026-12-01 America/Los_Angeles  
Session window: ~16:52–17:00 PT (production edits from existing capture)

## Inventory (what works)

| Asset | Path | Duration / note |
|---|---|---|
| Film-complete cut definition | `/home/tim/Desktop/dodpt-gc/pearl-harbor-long-claude/film-complete/` | 113 shots, 28:50 packet |
| Best capture | `/home/tim/Desktop/dodpt-gc/pearl-harbor-long-claude/out/complete-cut/ph-complete-reload-SQ01-to-SQ10_SH009.mp4` | **1500.0 s** (~25:00), shots 1–91 |
| Store mirror of capture | `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/pearl-harbor-complete-cut/ph-complete-reload-SQ01-to-SQ10_SH009.mp4` | same |
| Generator | `tools/pearl_harbor/recut_complete.py` | present |
| Event maps plan | `docs/PEARL_HARBOR_EVENT_MAPS.md` | **already committed** 27a4d22 |
| Prior BTS review | `/home/tim/Desktop/dodpt-gc/out/behind-the-scenes-20261125/pearl-harbor-dod-behind-the-scenes-60min-review.mp4` | 3600 s |
| Engine tree | `/home/tim/xash3d-gc-hl1` | cine-load patch applied locally |
| Capture DOL | `/dev/shm/ph-dols/nm20b.dol` | tmpfs; may be lost after reboot |

## Measured throughput (Day 1 edit path)

| Step | Wall time (approx) | Output |
|---|---:|---|
| Inventory + locate tools/footage | ~3 min | this report |
| Cut cinematic segs + 3 shorts + BTS extract | ~20 s encode wall | intermediate mp4s |
| Documentary cards + segments + extend | ~15 s | intermediate mp4s |
| Normalize + concat finals | ~25 s | finished cuts |
| Manifests + patch + reports | ~5 min | production records |
| **Approved finished media produced this session** | **~10–12 min wall** | 6 playable files |

### Throughput rates (from this session)

- Finished approved minutes produced: cinematic 3:05 + documentary 3:15 + BTS 1:00 + shorts 1:52 ≈ **9.2 finished minutes**
- Edit/export rate from existing capture: ~**45–55 finished min / hour** (edit-only; no new Dolphin capture)
- Prior full capture rate (from COVERAGE): 91 shots / ~24 min picture before hard fail — **not** a stable full-cut path until cine-load fix is rebuilt into DOL and re-captured
- Fail class blocking full capture: heap `FS_LoadFile` for `.cam` at ~18 KB free (patch written; DOL rebuild pending)

### Forecast implication

At Day 1 edit rates from existing material, packaging finished minutes is not the bottleneck — **new capture past shot 91** is. Until the patched DOL is rebuilt and the remaining ~5 cut minutes (plus future chapter material) are captured, long-form growth is gated by engine rebuild + Dolphin wall time, not FFmpeg.

## Day 1 finished media (absolute paths + durations)

| File | Duration | Bytes |
|---|---:|---:|
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/day1_cinematic_3min.mp4` | 185.05 s (3:05) | 38607930 |
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/day1_documentary_3min.mp4` | 195.11 s (3:15) | (see store) |
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/short01_cinematic_arizona.mp4` | 35.00 s | 26099767 |
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/short02_historical_ward.mp4` | 32.00 s | 4442251 |
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/short03_bts_process.mp4` | 45.00 s | 3117733 |
| `/home/tim/.local/state/cursor/agent-stores/cursor_agent_stores/bc-1f49ca5d-b0bb-47bb-b36a-08f5e2158178/files/media/day1-2026-12-01/bts_day1_pipeline_review.mp4` | 60.00 s | 3855045 |

Working copies also under: `/home/tim/Desktop/dodpt-gc/pearl-harbor-long-claude/out/day1-2026-12-01/`
