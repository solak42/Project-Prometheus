# look.sh out.png model... : previews side by side, five at a time
cd "$(dirname "$0")"; o=$1; shift
printf '%s\n' "$@" | xargs -P 5 -I{} sh -c '/f/Blender/blender.exe -b -P make.py -- {} look 2>&1 | grep -E "^MODEL|Error|^  File.*(models)" -A1 | grep -v "^--" | grep -v "HIPEW"'
python - "$o" "$@" <<'P'
import sys; from PIL import Image, ImageDraw
o,*n=sys.argv[1:]; c=3 if len(n)>4 else 2; r=-(-len(n)//c); W=640
s=Image.new('RGB',(W*c,W*r))
for i,k in enumerate(n):
    a=Image.open(f'out/{k}_a.png').convert('RGB').resize((W,W)); b=Image.open(f'out/{k}_b.png').convert('RGB').resize((210,210)); a.paste(b,(W-210,0)); ImageDraw.Draw(a).text((8,8),k,fill='white'); s.paste(a,(i%c*W,i//c*W))
s.save(o)
P
