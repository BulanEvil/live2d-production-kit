# 09　由有权持有输入的人复建历史工程

[案例](08-cases.md)　/　[对照表](../profiles/README.md)　/　[本版实测](10-evidence.md)

这条路线用于复现已知版本。新角色直接走 [02](02-art.md)。单靠仓内 CSV 无法恢复原角色的像素、私有修形程序或原工程。若持有者只提供运行文件，用 [06](06-preview.md) 校验运行件，保留双 PSD 和可编辑工程为缺件。

## 1　准备独立输入

沿用 [01](01-start.md) 的环境。`$source` 可以是获准的原发行目录、其中的 `Project`，或用本工具提取的输入目录。输入目录必须包含 [对应锁](../profiles/README.md) 列出的全部文件。仅使用可信来源，`rebuild` 与 `baseline` 会执行经摘要校验的外部制作程序。校验防版本混淆，不能替代对来源的判断。

```powershell
# 本次用其中一套。另一套把下面两个值同时替换为 bocchi-rc4e 与 Bocchi
$id = 'alan-r19'
$name = 'Alan'
$source = "$lab/authorized/$id"
$owner = "$lab/owner-copy/$id"
$run = "$lab/rebuild/$id-R01"
$modules = (Resolve-Path node_modules).Path
& $py -m live2dkit inputs $id $source --out $owner
```

程序先逐个核实 SHA-256，再仅复制锁内的 Project 文件，并在副本内重新验证。Alan 84 个，Bocchi 63 个。含制作脚本、部分分析文件、原画与分层源、双 PSD 和旁表。**私有副本不得加入 Git 或公开压缩包。** 原包另外保留，精选输入不等于完整历史存档。

如果手头另有原发行目录，先对其中的 `Model` 运行 `audit --strict --profile`。例如 `& $py -m live2dkit audit "$source/Model/$name.model3.json" --strict --profile $id`。此选项核整个目录，放入额外报告也会判不同。只有 Project 时跳过原件的目录核对。

## 2　干净重建

```powershell
& $py -m live2dkit rebuild $id $owner --editor $editor --modules $modules --out $run
$model = "$run/Candidate/runtime_4k/$name.model3.json"
& $py -m live2dkit audit $model --strict --out "$run/Audit"
& $py -m live2dkit readback "$run/Candidate/$name.psd2live" "$run/Candidate/runtime_4k/$name.cmo3" --profile $id --editor $editor --out "$run/Readback"
```

1. 工具再次从锁定输入复制。自行挑选的 PSD 或不匹配的脚本会拒绝进入锁定复建。
2. `Project` 工作副本中的双 PSD、两份同名 JSON 和透明参考移至 `InputPSD` 留证。用角色自己的分层程序重新生成五件，保留 `layers.json`。绝不移动原发行目录中的文件。
3. 新副本使用角色自己的 `engine13/autorig.py` 和 spherical-xy 分支。生成 `Candidate`、`Candidate/runtime_4k` 与质量报告。只须复核绑定时可选择 `--from-psd`，这会使用自带 PSD，不能填写“从分件重建双 PSD”。
4. `reproduction.json` 记录导出目录差异。MOC3、图集、表情、物理、跟踪和入口的任何变化都要查。CMO3、CAN3 允许单独列为待回读的二进制差异，此时 `runtime_identical` 仍为 false。回读结果在 `Readback/readback.json` 另存，不能抹掉前一条记录。
5. 复查静态时 `layers` 的历史隐藏名单用 `--exclude` 传入。Alan 为 `mouth,sheen_east,sheen_west,sheen_zenith,smile_lash-l,smile_lash-r,tongue_surface,upper_teeth`。Bocchi 在此基础上加 `happy_lash-l,happy_lash-r`。指定输入副本中的独立 `Reference-alpha.png`。

## 3　复现 28 秒的历史压力动作

```powershell
& $py -m live2dkit baseline $id $owner --out "$run/Baseline"
$cuts = @()
if ($id -eq 'alan-r19') { $cuts = @('--seams','profiles/alan-r19/seams.json') }
& $py -m live2dkit probe $model --vendor $vendor --browser $browser --calibration $id --warmup 120 --drive "$run/Baseline/stress.motion3.json" @cuts --out "$run/BaselineReview"
$probeExit = $LASTEXITCODE
Get-Content "$run/BaselineReview/probe.json" -Raw -Encoding utf8 | ConvertFrom-Json | Select-Object passed,problems,touches,seamStats
```

两套输入中的生成程序与姿势文件指纹相同，适配结果不同。按实际参数上下界缩放原轨迹，排除物理输出。Alan 原生 X 可达 ±45，Bocchi 将该输入整体乘 2/3。不得拿前者的运动直接交给后者再靠引擎硬截断。加载器会拒绝越界输入。动作包含结尾点，测试取前 1,680 帧。每次重新预热，保留原始 JSON 和程序版本。

**预期有检查返回 1。** 对照 [10](10-evidence.md) 的问题种类、帧号、缺测和实际显示情况。不要把非零返回值转成成功。工具自带的 `--stress` 用另一套独立驱动和 240 步预热，另选目录复测。

## 4　从验证转入优化

复制已验证的制作源到独立修订，保留原锁和复建报告。修改原画拆件时回到该角色自己的分层程序，修改静态空间时回到其标定和控制格，修改眼口时核对口内网格和透明度轴。历史构建器只服务该原工程。改动过的源不能再声称完全匹配原锁。用相同机位和已验证的驱动对照，生成新版本的校验清单，再按 [07](07-quality.md) 交付。
