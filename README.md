<img src="examples/Sprig.svg" width="235" align="right" alt="仓内原创练习角色 Sprig，青绿色短发，橙色围巾，叶形发夹">

# Live2D Production Kit

**从已确认的角色设定，到可以重开的工程、能交互的模型和经核对的成片。**

面向接手制作的 Agent 与画师。这里把 Alan R19 F 和 Bocchi R10 RC4 E 的制作过程整理成可运行的工程。每一个关键判断都有观察位置、修法、复测方法和已知反例。

[Agent 入口](AGENTS.md) · [开工与安装](docs/01-start.md) · [做自己的角色](docs/02-art.md) · [复建已有模型](docs/09-rebuild.md) · [实测与例外](docs/10-evidence.md)

## 先选一条路线

| 手中已有 | 第一步 | 能交付的证据 |
|---|---|---|
| 只有 Git 副本 | 运行下方离线自检，读 [Sprig 标定](examples/Sprig.json) | 35 姿标定、九向索引、245 条预测轨迹 |
| 有制作工具，暂时没有原画 | [跑通 Sprig](docs/01-start.md) | 从分层 SVG 生成双 PSD、可编辑工程、4K 模型、离线网页、检查图和影片 |
| 有新角色原画 | [生成独立工作区](docs/02-art.md)，确认中性母图和遮挡关系 | 针对新比例制作的候选、同驱对照、复测记录 |
| 有上一版模型 | [先检查实物](docs/06-preview.md)，冻结对照 | 关物理的九向和 35 姿、单眼与元音、物理和异常帧 |
| 有获准使用的原工程 | [按摘要复建](docs/09-rebuild.md) | 双 PSD、运行文件逐项差异及 PSD2Live / CMO3 结构回读 |

## 五分钟内能做的检查

从仓库根目录运行。规划和 Python 单元测试只用标准库。每次选一个尚不存在的输出目录。

```powershell
py -3.12 -B -m live2dkit doctor
py -3.12 -B -m unittest discover -s tests -v
node tests/motion.cjs
py -3.12 -B -m live2dkit plan examples/Sprig.json --out ../Sprig-plan-01
```

拥有本地工具后，按[安装页](docs/01-start.md)设置路径，执行这一条命令完成一次制作练习。

```powershell
& $py tools/demo.py --editor $editor --vendor $vendor --browser $browser --ffmpeg $ffmpeg --out "$lab/Sprig-01"
```

打开 `Sprig-01/preview/index.html` 拖动脸部，按 `H` 查裸头、`B` 查后发，按 `0` 回到原画零位。优先看转头时眼线是否上漂、下巴是否接得住脖子、眨眼有无双线、微张时牙舌是否越界。再读 `review/probe.json`。

## 看真实运行结果

以下为仓内练习角色实际导出后由 Web Core 在同一镜头渲染的九个姿势。上排两侧主动关闭展示限位，以便暴露问题。另看 [32 格眼睑过渡](docs/gallery/Sprig-Blink.png) 和 [65 格口型](docs/gallery/Sprig-Mouth.png)。

![Sprig 的真实运行时九向图](docs/gallery/Sprig-Nine.png)

## 制作手册

| 阶段 | 可直接应用的办法 |
|---|---|
| [01　建立环境](docs/01-start.md) | 依赖、离线边界、首个真实样片与失败定位 |
| [02　原画与双 PSD](docs/02-art.md) | 区分定稿和精修稿，拆出完整底面，检查层序、碎片和独立回叠 |
| [03　头颈和空间](docs/03-space.md) | 35 姿，三维蒙皮差分，颌底、耳、远眼、颈肩、根部与饰物 |
| [04　眼口和神态](docs/04-face.md) | 连续眨眼、单眼笑眼、三个口腔曲面、五元音、低幅度表情与跟踪 |
| [05　物理和限位](docs/05-physics.md) | 分束、重力和反向、固定与随动断面、身体余量和闭口演示 |
| [06　实际演出](docs/06-preview.md) | 生成原生可交互校样、同机对照、近景与三种影片 |
| [07　验收与排错](docs/07-quality.md) | 自动检查的边界、例外处理、故障定位与可搬迁交付 |
| [08　两个项目的取舍](docs/08-cases.md) | 把改坏和修回的过程还原成可复用的判断 |
| [09　持有者复建](docs/09-rebuild.md) | 私有输入清单、复建命令、回读与差异解释 |
| [10　本版实测](docs/10-evidence.md) | 复建结果、已知失败、未验证范围 |
| [11　来源与发布](docs/11-release.md) | 上游、权限、上传前检查和单一源码包 |

## 达到同一档质量的条件

先校准角色的零位，保留用户认可的眼神、轮廓、笔触和细小不对称。每轮先展示真实模型最明显的差异。静态成立后才调动态，候选稳定后再做完整回归。交付时以 [70 项检查表](templates/review.csv)逐项登记通过、未测和例外。

**工具能复现工序，画面仍需要看。** 新画的遮挡补件、脸部切线、视差与发梢权重需要逐角色修形。示例用于验证生产链。两份实际案例的[参数和关键形表](profiles/README.md)可查可对照，部分历史检查仍有失败，详见[实测记录](docs/10-evidence.md)。

仓库内有原创练习素材与制作代码。角色母图、历史模型、第三方运行库和编辑器保留在持有者一侧。完整制作需要自行取得 [PSD2Live 3.6.7](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.6.7) 与 [Cubism Web Core](https://www.live2d.com/en/sdk/download/web/)。使用和发布范围见 [NOTICE](NOTICE.md)。
