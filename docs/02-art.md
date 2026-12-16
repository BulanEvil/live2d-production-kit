# 02　从原画到两份能重建的 PSD

[环境](01-start.md)　/　[总览](../README.md)　/　下一步 [头颈与空间](03-space.md)

## G0–G1　锁定角色到底长什么样

```powershell
# 沿用 01 的 $py 和 $lab
$work = Join-Path $lab 'Meadow'
& $py -m live2dkit init Meadow --out $work
$spec = Join-Path $work 'character.json'
$run  = Join-Path $work 'runs/R01'
New-Item -ItemType Directory -Path $run
```

工具会建好画稿、图层、参考、迭代、交付目录以及可填写的 [任务卡](../templates/brief.md)。`Meadow` 是可替换的文件 ID。角色显示名另记，沿用委托人用名。

| 证据 | 决定什么 | 失真时如何处理 |
|---|---|---|
| 确认过的原始设定 | 身份、发型、配饰、服装、眼型、笔触 | 用户只确认过角色形象时，不能顺带把另一张图的笑容定为启动状态 |
| 选定的精修中性图 | 实际眼神、嘴角、光斑、脸长、位置和取景 | 原稿与精修稿并排，明确按哪张调零位。保留二者各自摘要 |
| 九向与小表情图 | 局部切线、远侧遮挡和神态 | 改了镜片、眉形或发量的部分弃用，禁止整幅混回原稿 |
| 透明静态参考 | 与 PSD 重建结果做像素对比 | 独立取自已批准的母图，不使用合成器自己导出的重组图 |
| 真实模型零位 | 检验导入、遮罩、网格和参数是否保真 | 重置跟踪、身体、物理、眼球和表情，实际渲染再比 |

先比较相同画布上的左右瞳心、高光、上眼线最高点、鼻尖、口角两端和下巴尖。记下像素差和方向。**默认参数为零也可能看起来不像本人。** 不要用临时的视线偏置、换构图、缩小嘴来掩盖错误。需要补件时可使用 [四种参考请求](../templates/prompts.md)。以原图作输入，保留真实生成记录、是否采用、采用区域和授权范围。

## G2　拆层先画遮挡关系

从最可能露底的大角度倒推底面。逐层做三件事。先孤立本层看有没有夹带邻件。再关掉正前方一层检查底面是否完整。最后沿实际偏转方向移动到预计最大相对位移，检查根部是否仍有重叠。余量来自邻件的相对位移和羽化宽度，不能所有边一律扩十像素。

| 组合 | 必须留出的底 | 常见破坏 |
|---|---|---|
| 眉、眼、刘海、镜框 | 完整额头、眉尾、眼白、虹膜边界与被镜框遮住的皮肤 | 肤层烙着另一副镜架，眨眼把镜腿拉弯 |
| 前后发、侧发、耳 | 头盖、耳后、颞侧根部及颈背 | 旋转露背景，单束边缘变成两道线 |
| 下巴、颈和领口 | 颌底、下巴阴影、颈根、领口内侧 | 抬头领口变细，低头下巴和颈粘成一片 |
| 嘴 | 去掉原嘴的脸皮、独立闭口线、口腔、牙、舌 | 张口仍有旧唇线，牙舌浮到脸上 |
| 发夹、眼镜、头带、扎口 | 前景、安装点、背层和被盖住的头发 | 整件和头发同权重，远侧穿帮或飘离 |

左右命名须落实到画面。模板按角色侧标 `-l` 与 `-r`，正面角色左眼通常在画面右边。先打单眼确认。`eyeScreenLeft` 始终按画面左边量。

### 图层输入契约

打开生成的 `character.json`。填 `canvas` 与七个 `anchors`。在 `layers/` 放与母图完全同尺寸、透明背景、已配准的 sRGB RGBA PNG，每层一张。列表从后到前，文件名与 JSON 保持一致。画像不能已经裁成各部件自己的局部画布。例子只展示两行。

```json
[
  {"name":"lip_closed","file":"layers/lip_closed.png","hidden":false,"editOnly":false},
  {"name":"mouth","file":"layers/mouth.png","hidden":true,"editOnly":false}
]
```

- `hidden` 指中性回叠时隐藏。绑定稿会把这些层带入编辑器，由实际关键形控制显示。新加的隐藏层需要实现对应显示逻辑。
- `editOnly` 仅保留在编辑稿，必须同时设为 `hidden`。范例用备用圆口 `o_mouth` 描述这一个层数差。
- `rig` 当前识别 `face`、`nose`、`neck`、`topwear`、`front hair`、`back hair`、`mouth`、`lip_closed` 以及双侧 `eyewhite`、`irides`、`eyelash`、`eyebrow`、`smile_lash`。保留牙舌层才有完整的三曲面示例。
- 没有耳饰、叶片、指定发束时，同时调整 `layers` 和 `mounts`。新发型可增加自有语义层并在 [controls.py](../live2dkit/controls.py) 接入动态。额外层只出现在 PSD 里不会自动获得专用物理。图层旁的 `rig_plan` 是记录，实际控制以导出结果为准。
- [Sprig.svg](../examples/Sprig.svg) 的顶层组是内置练习格式。解析器只适用于这个扁平样例。自有复杂 SVG 先按层导出注册到同一画布的 PNG。

## G3　双 PSD 与独立回叠

将从中性母图独立取得的透明参考保存到 `references/Neutral.png`。`$run` 已建立，子目录由命令创建。

```powershell
& $py -m live2dkit plan $spec --out "$run/plan"
node tools/assemble.cjs $spec "$run/source"
$edit = "$run/source/Meadow.psd"
$bind = "$run/source/AutoRig/Meadow.psd"
& $py -m live2dkit layers $edit $bind "$work/references/Neutral.png" --out "$run/static"
```

[合成脚本](../tools/assemble.cjs) 在原始画布上裁取有效像素，记录 `frame_size`、`parts[name].xyxy`、`rig_plan` 和 `hidden_at_rest`。右、下端为开区间。`xyxy` 是两角坐标，变形框 `box` 是左上位置加宽高。每份 PSD 都有一份同名 `.psd.json`。手工改了一张 PSD 后必须回到图层源同步位置、透明度、层序与另一份文件。

[检查程序](../live2dkit/layers.py) 只接受扁平分件，要求相同画布、唯一名称、层序、边界和元数据。透明度大于 24 的像素计入有效面积。有效像素超过 500 的层用八邻域统计面积小于 25 的岛。重组和独立参考在 RGB (226,230,236) 同底比较所有通道，平均绝对误差不超过 8，先判原始值再取整。不得有空层与碎岛。独立的细高光若被报出，先核原稿再记例外。

**手工再看一次。** 全图误差会稀释瞳孔和嘴角的偏移。以原图像素并排放大眼神、镜架、鬓发、耳、嘴角和下巴。先看裸脸后看完整发型，再检查九向。保留局部裁框与数值。全图过线仍可能需要返修。
