# bake_beasts.sh [name:size ...] : every animal, monster and labyrinth guardian, six at a time, straight into the game
cd "$(dirname "$0")"
D=../../frontend/src/map3d/models/beasts; mkdir -p out $D
N=${*:-deer:512 antlers:256 gazelle:512 hare:256 boar:512 wolf:512 lynx:512 sturgeon:256 slime:256 direwolf:512 cinder:512 construct:512 wraith:512 wyvern:1024 drake:1024 guardian:1024 briarwarden:1024 stoneback:1024 archon:1024 tempest:1024 sovereign:1024 horse:512 warship:1024}
printf '%s\n' $N | xargs -P 6 -I{} sh -c 'a={}; n=beast_${a%:*}; /f/Blender/blender.exe -b -P make.py -- $n bake ${a#*:} 2>&1 | grep -E "^BAKED|Error" | grep -v HIPEW; cp out/$n.glb '$D/
