#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
make -C viewer
mkdir -p build docs
export QT_QPA_PLATFORM=offscreen
for case in ok wrong missing; do
    status=0
    ./miolab examples/demo.eprj3 examples/$case.h --json > build/$case.json || status=$?
    if [[ $case == ok ]]; then test $status = 0; else test $status = 1; fi
    viewer/miolab build/$case.json --record build/$case
done
python3 - <<'PY'
import json, subprocess
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
base = Path('build')
out = base/'frames'
out.mkdir(exist_ok=True)
font = ImageFont.truetype(subprocess.check_output(['fc-match','-f','%{file}','monospace'], text=True), 17)
for i, name in enumerate(['ok','wrong','missing']):
    rows = json.loads((base/f'{name}.json').read_text())['checks']
    for n in range(100):
        frame = Image.new('RGB',(1280,600),'#101726')
        frame.paste(Image.open(base/name/f'{n:04}.png'),(0,65))
        d = ImageDraw.Draw(frame)
        def line(x,y,msg,color='#b9d2ed'):
            d.text((x,y),msg,fill=color,font=font)
        line(30,25,f'MioLab   |   {i+1}/3   ./miolab examples/demo.eprj3 examples/{name}.h   |   Behavioral preview, not CPU emulation')
        line(805,92,'Signal            PCB    FW   Endpoint')
        for j,r in enumerate(rows):
            actual = str(r['actual']) if r['actual'] is not None else '--'
            line(805,135+38*j, f"{r['macro']:<18}{r['expected']:<7}{actual:<5}{r['endpoint']}", '#69f4cd' if r['ok'] else '#ff976e')
        line(805,460,['All eight pin checks passed','BTN_LEFT mismatch: PREV disabled','LCD_CLK missing: blank display'][i])
        line(805,509,'Synthetic PCB fixture  /  Qt 6')
        frame.save(out/f'{100*i+n:04}.png')
PY
ffmpeg -loglevel error -y -framerate 10 -i build/frames/%04d.png -frames:v 300 -vcodec libx264 -pix_fmt yuv420p -movflags +faststart -metadata comment='#嘉立创EDA AI生态热身赛' docs/demo.mp4
# Use the first four seconds of each case for a compact looping preview.
ffmpeg -loglevel error -y -framerate 10 -i build/frames/%04d.png -filter_complex "select='lt(n,300)*lt(mod(n,100),40)',setpts=N/(10*TB),scale=960:-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none" -loop 0 docs/preview.gif
