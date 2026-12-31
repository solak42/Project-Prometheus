"""blender -b -P make.py -- <model> look|bake [size]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib, time
from kit import *
name, what = sys.argv[sys.argv.index("--") + 1:][:2]
size = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 2048
clean()
import catalog
model = catalog.MODELS[name]()
ob = model.finish()
here = os.path.dirname(os.path.abspath(__file__))
if what == "bake":
    bake(ob, size, os.path.join(here, "out", name + ".glb"))
else:
    high = {"watchtower": 0.5, "labyrinth": 1.0}.get(name, 0.42)
    zoom = {"watchtower": 3.6, "labyrinth": 5.6}.get(name, 2.5)
    # The baked look is lit like the game, so preview with a lit version of the same colours.
    for m in ob.data.materials:
        t = m.node_tree; em = next(n for n in t.nodes if n.type == "EMISSION"); o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        if m.name == "glow": continue
        b = t.nodes.new("ShaderNodeBsdfDiffuse"); t.links.new(em.inputs[0].links[0].from_socket, b.inputs[0]); t.links.new(b.outputs[0], o.inputs[0])
    if name.startswith(("person_", "tool_", "beast_")):
        # Paint this person's own colours for the preview.
        own = {1: "#5E7F9C", 2: "#E0A982", 3: "#6A4226"}
        if name.endswith("soldier") or name == "tool_shield": own[1] = "#A8382F"
        surf = ob.data.attributes["_SURF"].data; col = ob.data.color_attributes["Col"].data
        for l in ob.data.loops:
            slot = round(surf[l.vertex_index].vector[0])
            if slot in own: col[l.index].color = [a * b for a, b in zip(col[l.index].color, [*rgb(own[slot]), 1])]
        if name.startswith("beast_"):
            far = 3.6 if name[6:] == "warship" else 6.5 if name[6:] in ("drake", "wyvern") else 5 if name[6:] in ("stoneback",) else 4.6 if name[6:] in ("construct", "guardian", "cinder", "wraith", "archon", "sovereign", "tempest", "briarwarden") else 2.2 if name[6:] in ("hare", "sturgeon", "slime") else 3.4
            picture(os.path.join(here, "out", name + "_a.png"), look=(0, 0.35 if far < 3 else 0.65, 0.05), away=far, turn=0.9, high=0.25)
            picture(os.path.join(here, "out", name + "_b.png"), look=(0, 0.35 if far < 3 else 0.65, 0), away=far, turn=-2.4, high=0.3, px=600)
            sys.exit()
        picture(os.path.join(here, "out", name + "_a.png"), look=(0, 0.5, 0.05), away=2.3, turn=0.5, high=0.2)
        picture(os.path.join(here, "out", name + "_b.png"), look=(0, 0.5, 0), away=2.3, turn=-2.4, high=0.25, px=600)
        sys.exit()
    picture(os.path.join(here, "out", name + "_a.png"), look=(0, high * 0.85, 0), away=zoom, turn=0.55, high=0.45)
    picture(os.path.join(here, "out", name + "_b.png"), look=(0, high * 0.85, 0), away=zoom, turn=-2.4, high=0.6, px=600)
