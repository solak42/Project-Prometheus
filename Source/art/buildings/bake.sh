# bake.sh model:size ... : four at a time
cd "$(dirname "$0")"
printf '%s\n' "$@" | xargs -P 4 -I{} sh -c 'a={}; /f/Blender/blender.exe -b -P make.py -- ${a%:*} bake ${a#*:} 2>&1 | grep -E "^BAKED|Error"'
