# bake_people.sh : every person and tool, six at a time, straight into the game
cd "$(dirname "$0")"
D=../../frontend/src/map3d/models/people; mkdir -p out
N=${*:-$(python - <<'P'
import re
s=open('people.py',encoding='utf8').read()
n=[x for x in re.findall(r'^def ((?:body|tail|hair|beard|hat|tool)_\w+)\(\)',s,re.M)]
n+=[f'head_{a}_{b}' for a in ("human","helmed","elf","dwarf","mermaid","siren","beastfolk","demon","dragonkin") for b in 'mf']
print(' '.join(n))
P
)}
for n in $N; do case $n in body_*) echo $n:512;; *) echo $n:256;; esac; done | tr -d '\r' | xargs -P 6 -I{} sh -c 'a={}; n=${a%:*}; /f/Blender/blender.exe -b -P make.py -- $n bake ${a#*:} 2>&1 | grep -E "^BAKED|^MODEL|Error|line [0-9]+, in" | grep -v HIPEW; [ -f out/$n.glb ] && cp out/$n.glb '$D/
