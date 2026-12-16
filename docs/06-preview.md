# 06　真实交互、同驱动对照与演示

[物理](05-physics.md)　/　[总览](../README.md)　/　下一步 [终验](07-quality.md)

沿用 [01](01-start.md) 设置的程序路径，以及 [02](02-art.md) 和 [03](03-space.md) 的 `$run`、`$model`、`$spec`。检查已有工程时直接令 `$model` 指向其 model3.json，在原包之外建一个空的 `$run`。模型没有标定文件时，把每处 `--spec $spec` 替换为 `--calibration alan-r19`、`--calibration bocchi-rc4e` 或 `--calibration linear`，不要根据角色名猜比例。

## 1　先看一眼模型本身

```powershell
& $py -m live2dkit audit $model --strict --out "$run/audit"
& $py -m live2dkit preview $model --spec $spec --vendor $vendor --out "$run/preview"
Invoke-Item -LiteralPath "$run/preview/index.html"
& $py tools/check_preview.py "$run/preview" --browser $browser --out "$run/page-check"
```

`audit` 检查文件引用，不能证明 MOC 可加载。校样页把实际资源放在同目录的 `models.js`，从本地构建文件对象交给 Web Core、PixiJS 和显示适配器。双击 `index.html` 即可使用。没有后端、远程图片或视频层。传递时整个目录一起带走。网页包含可提取的角色数据和依赖，不能混入公开源代码。

- 拖动画面或按姿势格，先关身体和物理。H 隐去头发，B 只保留后发，0 回原始姿势和表情。0 保留当前选用的镜头和检查开关。空格播放或暂停。
- 摄像机选半身、头肩、表情和口型。左闭、右闭、双闭与表情可以组合。按 A/E/I/O/U 按钮逐个看口型。展开参数读取实际 Core 值。用“闭口 · 80% 动作”检查交付演示。
- 脚本按绘件名称识别头发。新类名要修改 [runtime.js](../web/runtime.js) 的 front、rear 匹配，查看去发图里是否仍有残留。网页隐藏仅用于定位遮挡。
- 自有角色可在标定 JSON 添加 `"cameras":{"half":[0.5,0.48,1.04],"turn":[0.5,0.327,0.73],"face":[0.5,0.358,0.51],"mouth":[0.5,0.439,0.296]}`。每项为中心 x/原画宽、中心 y/原画高、取景方框高/原画高。示意值属于 Sprig。按本角色重设一次后锁住两版机位，留出发梢、头饰和身体摆动余量。

### 同驱新旧对照

```powershell
$old = "$work/runs/R00/build/runtime_4k/Meadow.model3.json"
& $py -m live2dkit preview $model --before $old --spec $spec --vendor $vendor --out "$run/compare"
& $py tools/check_preview.py "$run/compare" --browser $browser --out "$run/compare-check"
```

左侧为当前候选，右侧为旧版。两边共用同一个 WebGL 渲染器，保有独立的 Core 和物理状态。把当前模型算出的**同一组原生输入**同时写给两边。旧版没有的新参数会被忽略。适用于同角色、同角度刻度和画布。若刻度换过，需先用各自标定分别核对相同显示姿势。不能平移一个窗口去抵消真实漂移。

`check_preview.py` 以离线浏览器上下文加载页面，检查画布非空、限位和无限位实值、去发与后发切换、元音、闭口与播放，并保存 1440×960 和 390×844 两种视口。窄屏截图不能代替实体手机。

## 2　关键图与压力

```powershell
& $py -m live2dkit probe $model --spec $spec --vendor $vendor --browser $browser --stress --out "$run/review"
```

迭代时可去掉 `--stress`。先看 Nine、All35、Bare、Rear、Face，再看 Blink 和 Mouth。Blink 的两行标签值分别表示开度和笑眼，Mouth 表示开度和嘴形。完整压力会保存 `drive.json`、`outputs.csv` 和 `frames/`。`--seams` 与 `--drive` 均自动开启压力。新旧两次若需要完全相同输入，传入先前的 `--drive <drive.json>`。还可以传入逐帧线性采样的 28 秒 motion3 文件，用 `--warmup 120` 复查旧版的预热条件。详见[复建章](09-rebuild.md)。输出为 1 时先看 [例外分类](07-quality.md)。

## 3　导出影片和可复用的原生输入曲线

```powershell
$renderArgs = @('--spec',$spec,'--vendor',$vendor,'--browser',$browser,'--ffmpeg',$ffmpeg)
& $py -m live2dkit film $model @renderArgs --shot half --closed --scale .8 --out "$run/half"
& $py -m live2dkit film $model @renderArgs --shot turn --closed --scale .8 --out "$run/turn"
& $py -m live2dkit film $model @renderArgs --shot quiet --out "$run/quiet"
```

| 片段 | 长度 | 帧数 | 输入 |
|---|---:|---:|---|
| half | 20 秒 | 1,200 | 半身转向、身体、呼吸、眨眼。去掉闭口选项可演示元音 |
| turn | 8 秒 | 480 | 头肩机位，左右、俯仰、反向与回中 |
| quiet | 16 秒 | 960 | 固定近景，关闭物理，四个轻表情按时序演出 |

在独立浏览器中以 1/60 秒步进，运动镜头先预热 240 步。FFmpeg 接收实际渲染帧，输出 1600×1600、60 fps、无声 H.264 / yuv420p，完整解码核帧数。`film.json` 记录画幅核对后的片长、片源摘要和口部抽查值。闭口由输入层统一处理，输出口部在五个位置复读。交互页跳转时间轴不重放之前每一步惯性，精确比较请使用固定步长导出。

同目录另有 `*.motion3.json`。每 1/60 秒写一组线性参数关键点，额外含片尾点，保留驱动，排除物理输出。检查程序把文件读回核对时间和值。实际宿主还会影响淡入淡出、自然眨眼、跟踪和物理，请单独测播放。发布前至少看开头、最大侧转、斜向抬头、反转、回中，确认没有剪掉发梢和配件。
