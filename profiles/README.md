# 两套真实交付的查表入口

表格保存制作结果中的公开候选数值与文件指纹。每张表对应明确修订，禁止把不同角色的格点和对象名直接拼在一起。[复建命令](../docs/09-rebuild.md) · [已知例外](../docs/10-evidence.md)

| 查什么 | Alan R19 F | Bocchi R10 RC4 E |
|---|---|---|
| 输入和完整导出文件 SHA-256 | [84 / 34](alan-r19/lock.json) | [63 / 30](bocchi-rc4e/lock.json) |
| 绑定 PSD 层名、父级、网格、物理意图 | [41 层](alan-r19/layers.csv) | [56 层](bocchi-rc4e/layers.csv) |
| 参数范围、默认值和已绑定对象数 | [48 项](alan-r19/parameters.csv) | [45 项](bocchi-rc4e/parameters.csv) |
| 对象、轴、关键档位 | [235 条](alan-r19/axes.csv) | [265 条](bocchi-rc4e/axes.csv) |
| expression、淡入淡出、混合和值 | [21 组](alan-r19/expressions.csv) | [17 组](bocchi-rc4e/expressions.csv) |
| 物理链、输入类型、权重、方向、输出和摆参数 | [16 组 / 19 输出](alan-r19/physics.csv) | [18 组 / 22 输出](bocchi-rc4e/physics.csv) |
| 跟踪输入与实际写入目标 | [18 条](alan-r19/tracking.csv) | [18 条](bocchi-rc4e/tracking.csv) |
| 马尾与后脑断面 | [4 条](alan-r19/seams.json) | 不使用这套断面 |

读表建议按参数 ID 反查。以 `ParamMouthOpenY` 为例，先看 parameters 的最大和最小，去 axes 查口腔、舌、牙、唇、下巴中哪些对象直接绑定，再查 expressions 和 tracking 谁写它。物理优先从实际输出反查，防止手工动作也写入该值。一个对象可能有多个轴，一个轴也常绑定多个对象，绑定行数与最终关键形数量不同。
