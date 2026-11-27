"""Film-lean fleet renderer (my NM engine copy only): no Arizona hero hull, near ships at 128 px except
the Arizona (256 px), no pose stamp in the frame. Gets back most of the fleet's MEM1 BSS."""
import pathlib
g = pathlib.Path('/dev/shm/ph-newmap-engine/ref/gx')

h = g / 'hero.inc'
s = h.read_text()
old = "static byte hull_list[HERO_LIST_BYTES] ATTRIBUTE_ALIGN(32);\nstatic byte hull_texture[131072] ATTRIBUTE_ALIGN(32);"
assert old in s
s = s.replace(old, "/* film: the hero hull is the flyby's; the film draws the Arizona as a fleet view (-390 KB BSS) */\n"
                   "static byte hull_list[32] ATTRIBUTE_ALIGN(32);\nstatic byte hull_texture[32] ATTRIBUTE_ALIGN(32);")
old = "    if(hull_ready) return;\n    hull_ready=-1;\n"
assert old in s
s = s.replace(old, old + "    return;\n")
h.write_text(s)

f = g / 'fleet_stream.inc'
s = f.read_text()
old = "    static byte pixels[5][frame_bytes] ATTRIBUTE_ALIGN(32);"
assert old in s
s = s.replace(old, "    /* film: the Arizona keeps its 256 px views, the other near ships their 128 px mips (-131 KB BSS) */\n"
                   "    enum { near_bytes = 10912, near_offset = frame_bytes - near_bytes };\n"
                   "    static byte arizona[frame_bytes] ATTRIBUTE_ALIGN(32);\n"
                   "    static byte pixels[4][near_bytes] ATTRIBUTE_ALIGN(32);")
old = "    PrepareViews(pixels[0]);"
assert old in s
s = s.replace(old, "    PrepareViews(arizona);")
old = """        int full=i<5;
        byte *dest=full ? *(pixels+i) : distant[i-5];
        unsigned offset=full ? 0 : 40960;"""
assert old in s
s = s.replace(old, """        int full=i==1, near=i<5 && !full;
        byte *dest=full ? arizona : near ? pixels[i<1?i:i-1] : distant[i-5];
        unsigned offset=full ? 0 : near ? near_offset : 40960;""")
old = """        GX_InitTexObj(&texture,dest,proxy?32:(full?256:64),proxy?32:(full?256:64),GX_TF_CMPR,GX_CLAMP,GX_CLAMP,GX_TRUE);
        GX_InitTexObjLOD(&texture,GX_LIN_MIP_LIN,GX_LINEAR,0,proxy?2:(full?5:3),0,GX_FALSE,GX_FALSE,GX_ANISO_1);"""
assert old in s
s = s.replace(old, """        unsigned edge=proxy?32:(full?256:near?128:64);
        GX_InitTexObj(&texture,dest,edge,edge,GX_TF_CMPR,GX_CLAMP,GX_CLAMP,GX_TRUE);
        GX_InitTexObjLOD(&texture,GX_LIN_MIP_LIN,GX_LINEAR,0,proxy?2:(full?5:near?4:3),0,GX_FALSE,GX_FALSE,GX_ANISO_1);""")
old = "    if(fleet_manual){r_gx_bound_texnum=-1;return;}"
assert old in s
s = s.replace(old, "    if(1 || fleet_manual){r_gx_bound_texnum=-1;return;}   /* film: no pose stamp in the frame */")
f.write_text(s)
print('ok')
