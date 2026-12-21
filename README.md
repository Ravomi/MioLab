# MioLab | 嘉立创 PCB 与固件引脚一致性检查台

#嘉立创EDA AI生态热身赛 · 工具生态赛道 · 自选题

改版后按键失灵，先查固件的 GPIO 还是拆机测量？MioLab 从外设焊盘沿 PCB 网络找到主控焊盘，按板级配置换算 GPIO，再核对固件头文件。CLI 给出差异和退出码，桌面寻呼机用按键禁用、显示空白等方式解释差异。

[36 秒中文排错演示：从错配到修复（MP4）](https://github.com/Ravomi/MioLab/raw/main/docs/demo.mp4) · [嘉立创工程格式](https://github.com/easyeda/easyeda-eprj3-format)

![MioLab 动态演示：正常操作、按键错配和时钟缺失](docs/preview.gif)

## 安装与运行

Linux，检查器仅需 Python 3.10+ 标准库。桌面预览另需 C++17、make、pkg-config 和 Qt 6 Widgets。以 Fedora 为例：

```sh
sudo dnf install git python3 gcc-c++ make pkgconf-pkg-config qt6-qtbase-devel
git clone https://github.com/Ravomi/MioLab.git
cd MioLab
python3 test.py -v
./miolab examples/demo.eprj3 examples/ok.h --json > report.json
make -C viewer
viewer/miolab report.json
```

拖动机身旋转，点击 PREV / NEXT 翻页，OK 标为已读，POWER 切换电源，SOUND 切换系统提示音。重新检查后需重新打开报告。直接运行 `viewer/miolab` 只预览控件，不代表检查通过。

## 目标验收表

以下三例使用自行编写的最小 PCB 记录夹具，供解析器测试，不是可生产或完整可编辑的 EDA 工程。每例独立执行，后两例返回 1 是预期结果。

|目标|运行命令|预期结果|打开相应 JSON 后的行为|
|---|---|---|---|
|基线|`./miolab examples/demo.eprj3 examples/ok.h --json > ok.json`|退出 0，8 项通过|可翻页、确认|
|引脚错配|`./miolab examples/demo.eprj3 examples/wrong.h --json > wrong.json`|退出 1，BTN_LEFT 预期 0，实际 8|PREV 禁用|
|时钟缺失|`./miolab examples/demo.eprj3 examples/missing.h --json > missing.json`|退出 1，LCD_CLK 预期 4，实际 null|屏幕无文字|

例如 `viewer/miolab wrong.json`。去掉 `--json` 查看人读报告。`python3 test.py -v` 自动检查三例的返回码和关键字段。复录视频用 `./demo.sh`，另需 Pillow、fontconfig、等宽字体、简体中文字体（如 Noto Sans CJK）及支持 libx264 的 FFmpeg。脚本会重新生成 `build/` 下的演示帧和 `docs/` 下的演示文件。GIF 展示三种状态。MP4 使用 CLI 实际输出追踪 BTN_LEFT，生成 build/fixed.h 并重新检查，最后同步对比两份报告驱动的预览器。

## 接入自己的工程

```sh
./miolab path/to/board.eprj3 path/to/include/config.h --profile pager.json
```

- `.eprj3` 入口定位同目录 `pcb/` 下唯一的 `.epcb2`。多板请直接传目标 `.epcb2`。也支持仅含一个 `.epru`、一个 PCB 的 `.epro2`。只读本地文件，不调用云服务。
- 复制并调整 `pager.json`：`mcu` 是主控位号，`pad_gpio` 是按具体封装核实的焊盘号到 GPIO 的映射，`signals` 从固件宏指向外设的 `位号.焊盘号`。不要跨封装照搬。匹配依据是 `Designator` 和 `PAD_NET`，不是网络名称猜测。
- 例：`SW3.1 → BT_LIFT → U5.18 → GPIO0 → BTN_LEFT`。未接通、多个候选、宏缺失或值不符均不能通过。只识别独立十进制整数宏，不展开条件编译、别名、表达式。仅追踪同名网络，不跨越串联电阻或电平转换器。检查前请同步 PCB 和原理图。
- 可在 PlatformIO 项目构建前运行 `./miolab board.eprj3 include/config.h --profile pager.json && pio run`（请按目录调整程序和文件路径）。构建由外部 PlatformIO 完成，MioLab 不执行上传或烧录。

## 验证范围与来源

- 实测嘉立创官方 `easyeda-eprj3-format` 的 `example/eprj3-example`：解析到 24 个有网络的焊盘。该例没有寻呼机主控，仅用于验证格式读取。
- 本地对照 JasonYANG170 的 EDA-Pager 寻呼机 `.epro2` 和下载附件 `include/config.h`，8 项匹配。附件按键为 0/1/2，背光为 3，与网页片段不同。Linux 下在临时源码副本为 `Speaker.h` 添加指向 `speaker.h` 的兼容链接后，独立 `pio run` 成功。未烧录或实板验证。第三方工程、模型和固件不随仓库分发。
- 本仓库新建检查器与 Qt 程序化投影模型，未打包 Mio、RavomIO 或其他现成仿真器。三条演示消息是本地样例，控件反馈是基于检查结果的示意，不是物理故障预测。当前不从 PCB 自动生成外壳，不执行 ESP32 固件，不模拟真实 LTE、总线时序或模拟电路。换板可复用 CLI，界面仅对应寻呼机配置中的八个宏。

## PCB 立体模型（独立桌面查看器）

使用 Python 3.12、uv 和带 OpenGL/GLU 的桌面环境。下面的路径需换成本地实际文件，仓库的最小引脚夹具没有板框。

```sh
uv venv --python 3.12 build/pcb-env
uv pip install --python build/pcb-env/bin/python -r requirements-pcb.txt
PY=build/pcb-env/bin/python
$PY pcb3d.py board.epro2 --glb build/board.glb --png build/top.png
$PY pcb3d.py build/board.glb --back --png build/back.png
$PY pcb3d.py build/board.glb
# 也可打开嘉立创导出的 OBJ 装配件，将 MTL 和贴图保留在原相对路径
$PY pcb3d.py assembly.obj
```

拖动旋转、滚轮缩放。工程输入沿用 `.epro2`、`.epcb2`、`.eprj3` 读取入口。按第 11 层闭合线段和圆弧重建单板，生成基板、双面走线与焊盘五组几何，GLB 使用米。默认基板厚 1.6 mm，可用 `--thickness 1.2` 调整。颜色与凸起为示意，不含铺铜、丝印或器件实体。缺少内嵌封装会列出位号并跳过，复杂孔型和自定义焊盘为近似。仅用于查看，不可作为加工数据。查看带器件的原始装配体请直接打开导出的 OBJ/GLB，不支持 STEP。此视图不执行固件。
