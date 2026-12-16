# 11　来源、授权与 GitHub 发布准备

[实测](10-evidence.md)　/　[首页](../README.md)　/　[权利说明](../NOTICE.md)

## 用到的上游

- 可编辑文件和导出链依赖 [PSD2Live 3.6.7 发布页](https://github.com/tsunehimatoi/psd2live/releases/tag/v3.6.7)。自行取得完整程序。接口与语义名按该版本测试。
- 实际运行依赖 [Cubism SDK for Web](https://www.live2d.com/en/sdk/download/web/)。Web Core 由使用者依照适用条款取得。制作时可查 [Cubism 四角生成说明](https://docs.live2d.com/zh-CHS/cubism-editor-manual/synthesize-corners/)。本工具自行写入关键形。
- 展示层依赖 [PixiJS](https://github.com/pixijs/pixijs) 与 [pixi-live2d-display](https://github.com/guansss/pixi-live2d-display)。本机生成的 vendor 目录保留两份许可。网页由本仓运行程序加载模型，第三方库需另行准备。
- 历史项目的外部制作程序沿用 [Live2D-AutoRig 流程资料](https://github.com/InariNGT-Ofiicial/Live2D-AutoRig/blob/e845b31/docs/walkthrough.md) 相关方法。工具仓提供独立的语义绑定示例。历史项目自己的脚本留在获准使用的输入目录。
- 历史空间研究使用 [pixiv 的 VRM 约束样本](https://github.com/pixiv/three-vrm/blob/dev/packages/three-vrm/examples/models/VRM1_Constraint_Twist_Sample.vrm)。开发分支会变化，重做投影应核对实际样本、材质与骨骼。仓库不附 VRM。
- 进一步查阅 [高可动 Y 轴课程目录](https://juku.live2dcs.jp/course/course-54/)、[口型课程目录](https://juku.live2dcs.jp/course/course-7/)、[作品点评](https://juku.live2dcs.jp/course/course-22/)。只列学习入口，教学素材没有随仓分发。
- 影片用 [FFmpeg](https://ffmpeg.org/download.html) 和带 libx264 的本地构建。Python、Node 依赖版本分别见 [Python 锁](../requirements-lock.txt) 和 [npm 锁](../package-lock.json)。

## 哪些东西要分开放

| 去向 | 内容 |
|---|---|
| Git 源码 | 手册、工具、模板、两套数值表与指纹、精选实测数据、原创 Sprig 的源和三张实际检查图 |
| 持有人私有目录 | 设定、原画、PSD 与工程、角色专用代码、VRM、完整历史、复建输入、网页、影片与每次执行结果 |
| 自行安装 | 编辑器、Core、第三方运行库、浏览器、FFmpeg、语言运行时 |

网页的 `models.js` 内嵌完整角色数据。不要因为扩展名是 JS 就把它放入发布树。源代码仓尚未选定开源许可证。公开可见性、再分发和对外发送需由有权限的人另行确认。首次推送建议选择空的私有仓库。

## 发版步骤

1. 查看当前分支、历史和远端。独立仓库从干净历史开始，不复制任何旧项目的 .git 或历史分支。若只拿到 ZIP，解包先按[安装页](01-start.md)自检。
2. 在根目录运行以下检查。`check_release.py` 检查 Git 可见文件或干净解包目录的相对链接、路径与文本特征，只允许三张与示例记录摘要一致的图片。检查不能替代人工审阅或权利确认。
3. 如果改过生成和运行代码，按 [01](01-start.md) 重跑练习。若更换脚本使报告摘要失配，重做相应检查，再登记结果。不能只手动改摘要。
4. 仅暂存明确改过的文件。审查暂存差异、提交说明和作者信息。工作区干净后导出单一 ZIP，检查整个目录逐文件相符。

```powershell
git status --short --branch
git log --oneline --decorate -5
git remote -v
py -3.12 -B -m unittest discover -s tests -v
node tests/motion.cjs
py -3.12 -B tools/check_release.py
git diff --check
$zip = Join-Path $HOME 'live2d-production-kit-1.0.0.zip'
if (Test-Path -LiteralPath $zip) { throw '已有同名包，请使用新的版本名' }
git archive --format=zip --prefix=live2d-production-kit/ --output=$zip HEAD
py -3.12 -B tools/check_release.py --zip $zip
```

确认上传目的地与权限后，才将此目录的 main 关联目标 GitHub 空仓库并正常推送。若目标已有历史，先核对双方内容，不要强推。再从目标地址重新拉取，重复源检查和 Sprig 实验。记录实际提交号、下载方式、失败项和剩余限制。
