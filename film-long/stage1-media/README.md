# Stage 1 media overlays for the option-B disc

These files are copied over the v29 base ISO at package time by
`tools/pearl_harbor/build_long_iso.py`. The v29 ISO itself is not modified.

- `gw_ph_full_attack.gcw` — 93 packed water faces with plane z set to 0, matching
  the BSP water datum. Source (read-only): the 26 Nov sky-water candidate pack,
  SHA-256 `0f6e1973860f6de44ad0ca222503042b7abbb619b4b93123c57a6340e0eaa17c`.
- `sky_ph_kloppenheim{rt,bk,lf,ft,up,dn}.cmp` — 128×128 GX CMPR sides packed
  from the Reinhard-tonemapped Kloppenheim TGAs
  (`pearl-harbor/out/kloppenheim-tonemapped/gfx/env/`), face mapping rt +X,
  bk +Y, lf -X, ft -Y, up +Z, dn -Z.

Regenerate the sky faces with `tools/pearl_harbor/stage1_pack_media.py`.
