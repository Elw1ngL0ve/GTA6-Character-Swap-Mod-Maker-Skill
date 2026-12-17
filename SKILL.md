---
name: gta6-character-swap-mod-maker-skill
description: 用用户提供的已绑定人物模型创建 GTA6 / GTA VI 的 Lucia 或 Jason 源码替换 MOD 工程。适用于人物换皮、VIper 插件预设、GLB 或 Blender 模型适配、Classic 原生双部件移植和排查缺件、叠模、骨骼与材质问题。
---

# GTA6人物替换MOD制作Skill

先确定替换谁、用哪个模型、要交付到哪一步。用户只问原理或反馈故障时只做解释或诊断。所有相对路径以本文件所在目录为准。只将明确要替换的目标传给生成器，保持另一位主角和故事进度。用户没指定主角且上下文无法判断时先问。

## 选择一条路径

| 现有条件 | 操作 |
| --- | --- |
| 要源码起点，模型未就绪 | `python scripts/create.py jason out/jason` 生成工程骨架，说明还需要模型和贴图 |
| 单个已绑定 GLB，单三角面图元、UV0、已烘焙单图集 | `python scripts/create.py lucia out/lucia --model "hero.glb"`。颜色未嵌入时加 `--texture "base.png"` 或 `--texture "hero.tex"` |
| BLEND、FBX、glTF、VRM、多材质 GLB | 用下方 Blender 流程，按需求选择一个服装、一个绑定骨架 |
| 已有特定 Classic 源码及匹配模板，需要 Lucia 专用三档、同伴与高级材质 | 读 [Classic 接入](references/native.md)、[模板构建](references/runtime.md) 与 [模型适配](references/models.md)。只对 Lucia 用 `scripts/avatar.py prepare`，不把模板换个 ID 给 Jason |
| 画面异常 | 先识别正在用的插件，再读 [通用排障](references/generic.md) 或 [Classic 故障记录](references/bugs.md) |

## 源文件预设

`presets/lucia` 对应 `0x6B13B6B43F959856`。`presets/jason` 对应 `0xFBF1DAE41545B75D`。每个目录都有 `project.json`、`target.rs` 和独立的 `viper_model_replacement.toml`。通用 Rust 入口在 `templates/viper/src/lib.rs`。使用目标主控的实时原生骨架与部件骨表，不内置原版网格。不要将 Lucia 的固定槽位、外观恢复、表情索引或手臂数据应用到 Jason。

## Blender 流程

仅处理用户提供或有权使用的素材。保留目录结构，禁用随模型提供的脚本。模型需要已绑定的人形骨架、合理的米制比例、静置姿势、有效 UV 与权重。OBJ 缺少骨架时先在单独工程绑定。VRM 依赖 glTF 兼容性。

```powershell
# 把以下路径换成用户机器上的真实路径。输出目录必须未占用
$blender = "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
$model = "C:\Models\hero.fbx"
python scripts/avatar.py --blender "$blender" inspect "$model" out/scan
python scripts/create.py jason out/jason --model "$model" --blender "$blender" --settings out/scan/settings.example.json --faces 9000
```

- 简单单人模型可省略清点和 `--settings`。复杂模型根据 `work/inventory.json` 编辑设置草稿，剔除替代服饰、重复皮肤和舞台。程序材质或独立遮罩先烘焙，按材质名在 `textures` 中给绝对路径。
- `bones` 把源骨名映射到 `scripts/biped.py` 的 `NAMES`，`fold` 将辅助骨归入已有锚点，`rigid` 把小配件绑到源骨。通用版最多 23 根主体骨，手指经父链合并。默认保留输入的静置尺寸。只调整有问题的绑定或材质，不按外貌性别猜目标。
- 输出 `work/mapping.json` 记录关节、边界和面数。`--faces` 决定通用版的简化目标，`settings.triangles` 只对 Classic 三档生效。减面时需 Node.js 与 meshoptimizer 0.25.0。生成结果中 `.tex` 与 GLB 配对使用。

## 交付

按 [通用工程说明](references/generic.md) 选择源码插件或已有 Model Replacement 配置。两者不要同时启用。仅当用户需要成品且已具备工具链时继续编译，明确报告生成、编译、安装、实机观察各自的状态。不要自动覆盖已有模组、启动器、存档或游戏主程序。涉及分发时只打包允许发布的产物，排除个人目录、日志、原始模型和游戏文件。
