# 01　从干净副本到第一套可动工程

[总览](../README.md)　/　下一步 [准备自己的画稿](02-art.md)

这个仓库有两种可重复的实验。Sprig 可以直接使用仓内原创图层。历史模型必须另有相应的授权源件。先用前者验证工具，再把时间花在目标角色上。

## 1　选择环境

| 工序 | 需要 | 不会自动做的事 |
|---|---|---|
| 标定、文件审计、清单、单元测试 | Python 3.11 以上，建议 3.12 | 不启动编辑器、不下载模型 |
| PSD 生成 | Node.js 及锁定的 npm 依赖 | 不从一张合并图推断遮挡 |
| PSD 检查、绑定与回读 | Python 锁定依赖、[PSD2Live 3.6.7](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.6.7) 的完整解压目录 | 不接管你的编辑窗口 |
| 实时网页 | [Cubism SDK for Web](https://www.live2d.com/en/sdk/download/web/) 的 Core、PixiJS、显示适配器 | 不自动获取 Core 或接受许可 |
| 批量检查与影片 | Playwright、可执行的 Chromium 系浏览器，影片还需支持 libx264 的 FFmpeg | 不访问摄像头，不开启系统录屏 |

实测基线为 Windows x64、Python 3.12、Node 24.16、Web Core 5.1.0。以下按 PowerShell 编写。非 Windows 设备可以先跑标准库命令，原生编辑器与图形栈需要独立验证。没有预装浏览器时，可在装完 Python 依赖后运行 `& $py -m playwright install chromium` 并省去后续命令的 `--browser $browser`。

### 仓库里只装代码依赖

```powershell
# 当前目录为刚克隆或解包的 live2d-production-kit
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
py -3.12 -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install --only-binary=:all: -r requirements-lock.txt
npm.cmd ci --ignore-scripts --no-audit --no-fund
& $py -m unittest discover -s tests -v
node tests/motion.cjs
```

每个外部程序结束后检查 `$LASTEXITCODE`，非零时看原始输出。首次安装需要能访问包源。不要跳过锁文件改为任意版本。Node 模块在仓库根安装，不能只把 `package.json` 拷到别的地方。

### 仓库外准备工具与输出

把解压后的第三方软件放在本机自选目录。以下四个路径为可替换示意，运行之前按实物填写。`$lab` 应为工作根，生成目录不能预先存在。不要把 `vendor` 写入 Git。

```powershell
$lab     = Join-Path $HOME 'Live2D-Lab'
$editor  = Join-Path $lab 'tools/PSD2Live/PSD2Live.exe'
$core    = Join-Path $lab 'tools/CubismSdkForWeb/Core/live2dcubismcore.min.js'
$ffmpeg  = Join-Path $lab 'tools/ffmpeg/bin/ffmpeg.exe'
$browser = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft/Edge/Application/msedge.exe'
$vendor  = Join-Path $lab 'browser-libs'
& $py -m live2dkit doctor --editor $editor
& $py tools/vendor.py --core $core --out $vendor
```

`doctor` 只核对环境与路径。`vendor.py` 从 npm 取得 PixiJS 6.5.10 与 pixi-live2d-display 0.4.0，先验证锁定的 SHA-512，再提取逐个指定的文件和许可。已有准备好的本地目录直接复用。离线所需文件为 `live2dcubismcore.min.js` 或 `live2dcubismcore.js`、`pixi.min.js` 和 `cubism4.min.js`。保留附带的声明。打包时会拷贝这些库和真实角色数据。

## 2　跑一遍小型完整制作

```powershell
$demo = Join-Path $lab 'Sprig-01'
& $py tools/demo.py --editor $editor --vendor $vendor --browser $browser --ffmpeg $ffmpeg --out $demo
if ($LASTEXITCODE -ne 0) { throw '查看首个失败步骤及留存的报告' }
Invoke-Item -LiteralPath "$demo/preview/index.html"
```

只需验证真实交互时，去掉 `--ffmpeg $ffmpeg`，省下三段视频的编码时间。示例将启动临时的 PSD2Live MCP 会话和无头浏览器。单独的存储目录、随机本机回环端口与临时会话只属于这次运行。结束时只清理自己启动的进程和临时存储。

| 目录 | 打开什么 | 应当能确认什么 |
|---|---|---|
| `plan/` | `poses.json`、`tracks.csv` | 姿势与预计位置。这里没有实际绘件 |
| `source/` | `Sprig.psd`、`AutoRig/Sprig.psd` 与同名 JSON、可复用的 `character.json` 与 `layers/` | 编辑稿 29 层，绑定稿 28 层，单独保留的圆口草稿有解释 |
| `static/` | `layers.json` | 原矢量单次渲染与拆层复合的实测差值 |
| `build/` | `Sprig.psd2live`、`runtime_4k/Sprig.model3.json` | 可编辑工程和运行件各自存在 |
| `audit/`、`readback/` | `audit.json`、`readback.json` | 依赖图可解析，独立重新打开两份工程核对绑定档位 |
| `review/` | `Nine.png`、`All35.png`、`Face.png`、`Blink.png`、`Mouth.png`、`probe.json` | Web Core 实际加载、遮挡、接触和连续物理 |
| `preview/`、`checks/` | `index.html`、`check.json` | 断网加载、操作与两种视口 |
| `half/`、`turn/`、`quiet/` | MP4 与 `film.json` | 三种机位分别完整解码，前两种为闭口 80% |
| 根目录 | `steps.json` | 成功完成的步骤，含影片时共 12 项 |

## 3　定位失败

- `ModuleNotFoundError` 或 `Cannot find module` 时，检查当前目录和解释器。`py` 启动器不等于刚装好依赖的 `$py`。不要混用全局模块。
- `Editor exited`、`job_wait` 超时或返回结构不同，核对编辑器实际版本和完整工具目录。不要复用正在交互的个人工程或删除存储。保留失败输出，换一个新目录重试。
- 只有驱动或图形栈失败时，单独调用 [probe 或 film](06-preview.md) 配合 `--software` 复核，并注明软件渲染。`demo.py` 未提供此开关。
- 若 `readback` 报 `ArtMeshTongue` 档位不一致，按[口腔章](04-face.md)检查 0.15 的透明度键。若 `probe` 报错，先看 JSON 和同帧图片，保留非零返回值。不要先去改阈值。

## 4　开始真实项目

建议把各角色放在 `$lab` 下互相独立的子树中。读 [02](02-art.md) 并执行初始化。参考锁定项目则去 [09](09-rebuild.md)。只需要检查已有模型时跳到 [06](06-preview.md)，可跳过 PSD 与编辑器安装。
