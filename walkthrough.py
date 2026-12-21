"""Generate the narrated-by-captions walkthrough from CLI runs and Qt frames."""
from pathlib import Path
from functools import lru_cache
import json
import subprocess as sp
from PIL import Image, ImageDraw, ImageFont

build = Path('build')
source = Path('examples/wrong.h')
fixed = build/'fixed.h'


def check(header, expected_status):
    cmd = ['./miolab', 'examples/demo.eprj3', str(header)]
    run = sp.run(cmd, capture_output=True, text=True)
    if run.returncode != expected_status:
        raise RuntimeError(run.stderr or run.stdout)
    return ['$ '+' '.join(cmd), *run.stdout.splitlines(), f'exit code: {run.returncode}']


before = check(source, 1)
rows = json.loads((build/'wrong.json').read_text())['checks']
fault, = [r for r in rows if not r['ok']]
old, new = [f"#define {fault['macro']} {fault[k]}" for k in ('actual','expected')]
fixed.write_text(source.read_text().replace(old, new))
after = check(fixed, 0)
report = build/'fixed.json'
report.write_bytes(sp.check_output(['./miolab','examples/demo.eprj3',str(fixed),'--json']))
sp.run(['viewer/miolab',str(report),'--record','build/fixed'],check=True)


@lru_cache(None)
def font(size, mono=False):
    family = 'monospace' if mono else ':lang=zh-cn:charset=4e2d'
    path = sp.check_output(['fc-match','-f','%{file}',family],text=True)
    face = ImageFont.truetype(path,size)
    if not mono and bytes(face.getmask('按')) == bytes(face.getmask('键')):
        raise RuntimeError('Install a Chinese font such as Noto Sans CJK')
    return face


bg, white, mint, orange, muted = '#101726','#f0f5ff','#69f4cd','#ffa377','#9fb4cf'
scenes = [
    ('为什么上一条按键没有反应？','同一份 PCB，八个引脚定义中有一处不匹配。'),
    ('运行检查，找到唯一失败项','退出码为 1。先看 BTN_LEFT，不用逐行翻找其余七个宏。'),
    ('沿 PCB 网络追到主控焊盘','焊盘号 18 不是 GPIO18。板级配置将 U5 的第 18 脚映射到 GPIO0。'),
    ('只改一行，保留原始错例','在 build/fixed.h 中修改 BTN_LEFT，PCB 和其他七个宏保持不变。'),
    ('用同一份 PCB 再检查一次','退出码变为 0。用新报告重新加载预览器，验证按键行为。'),
    ('同步操作：从第 3 条按 PREV','左侧停在第 3 条，右侧回到第 2 条。这里演示的是报告驱动的交互，不是 CPU 仿真。')]


def draw_frame(n):
    stage, t = divmod(n,60)
    image = Image.new('RGB',(1280,720),bg)
    d = ImageDraw.Draw(image)
    def text(x,y,value,size=22,color=white,mono=False):
        d.text((x,y),value,font=font(size,mono),fill=color)
    text(48,25,'MioLab   /   PCB × Firmware',21,mint,True)
    text(900,25,'寻呼机示例   ·   合成测试工程      %02d / 06'%(stage+1),19,muted)
    title,caption = scenes[stage]
    text(48,70,title,38)
    text(48,630,caption,23)
    d.rectangle((48,692,1232,696),'#304159')
    d.rectangle((48,692,48+1184*(n+1)//360,696),mint)
    if stage in (1,4):
        output = before if stage==1 else after
        d.rounded_rectangle((48,158,1232,600),16,'#080f1c')
        for i,line in enumerate(output):
            if i==0: line=line[:2+t*4]
            elif t<13+2*i: continue
            color = orange if line.startswith('FAIL') or line.endswith('code: 1') else mint if i in (0,1,9) else muted
            text(80,183+i*40,line,22,color,True)
    elif stage==2:
        for i,(label,value) in enumerate(zip(['按键焊盘','PCB 网络','主控焊盘','板级映射'],[fault['endpoint'],fault['nets'][0],fault['pads'][0],f"GPIO{fault['expected']}"])):
            if t<i*9: break
            x=48+i*306
            d.rounded_rectangle((x,235,x+258,380),15,'#1d3046')
            text(x+22,252,label,21,muted)
            text(x+22,307,value,30,mint,True)
            if i: text(x-40,285,'→',26)
        if t>=33: text(48,465,'固件头文件却写着：  '+old,29,orange)
    elif stage==3:
        text(55,185,'examples/wrong.h    ->    build/fixed.h',23,muted,True)
        text(65,265,'- '+old,32,orange,True)
        if t>=15: text(65,335,'+ '+new,32,mint,True)
        for i,line in enumerate(fixed.read_text().splitlines()[1:4]):
            text(65,420+i*44,'  '+line,23,muted,True)
    elif stage==0:
        with Image.open(build/'wrong'/f'{min(39,22+t//2):04}.png') as frame:
            image.paste(frame,(0,120))
        text(830,260,'PREV   /   上一条',28,orange)
        text(830,325,'按键变灰，消息没有切换。',23)
        text(830,385,'先检查 PCB 和固件是否一致。',22,muted)
    else:
        index = min(39,30+t//4)
        for x,name,label,color in [(0,'wrong','修复前   /   GPIO8',orange),(640,'fixed','修复后   /   GPIO0',mint)]:
            text(x+198,161,label,24,color)
            with Image.open(build/name/f'{index:04}.png') as frame:
                image.paste(frame.resize((640,400),Image.Resampling.LANCZOS),(x,205))
    return image


cmd = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','10','-i','-',
       '-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart','-metadata','comment=#嘉立创EDA AI生态热身赛','docs/demo.mp4']
with sp.Popen(cmd,stdin=sp.PIPE) as encoder:
    for n in range(360):
        encoder.stdin.write(draw_frame(n).tobytes())
    encoder.stdin.close()
if encoder.returncode:
    raise SystemExit(encoder.returncode)
