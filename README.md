# GTA6人物替换MOD制作Skill

用自己的 3D 人物模型制作 GTA6（GTA VI）角色替换 MOD。可以直接生成 **Lucia 或 Jason 的 VIper 工程**，也可以按 **Tifa 2.1.13** 的制作流程，把一个已绑定模型做成带三档网格、皮肤、表情、发束和多套服装的角色。

[下载完整 Skill ZIP](https://github.com/Elw1ngL0ve/GTA6-Character-Swap-Mod-Maker-Skill/archive/refs/heads/main.zip) · [AI 工作流](SKILL.md) · [Lucia 预设](presets/lucia) · [Jason 预设](presets/jason) · [按症状排障](references/bugs.md)

## 在 Blender 里看 AI 调整动作

[角色动作工作台 1.1](references/blender.md) 和模型转换工具面向 **Blender 4.5 LTS、5.0、5.1、5.2 LTS 和 5.3**。4.5 是插件最低版本，已安装 5.x 可以直接用。5.x 按官方 API 适配，尚未逐版实测。

在侧栏导入 **GLB、glTF 或 FBX**，预览行走、跑步、挥手、下蹲和呼吸待机。连接后，AI 可以读骨架与表情、调关节、写关键帧并控制视角和播放。临时动作可还原或保留。

在仓库根目录用 Python 3.11+ 打开独立预览窗口。下面两种启动方式任选一种，把模型路径换成自己的。

```powershell
# 自动查找 Blender，使用标准库即可启动
python -B scripts/blender_ai.py open --chinese --connect --model 'C:\Models\hero.glb' --motion walk

# 多版本共存时指定其中一个，也可以指定便携版
python -B scripts/blender_ai.py open --blender 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --chinese --connect --model 'C:\Models\hero.fbx'
```

省略 `--connect` 就只用侧栏。`open` 返回进程号和启动路径。要定位已连接的窗口，用 `python -B scripts/blender_ai.py sessions` 查看 Blender 版本、插件版本和会话 ID。详见[版本选择与工作台用法](references/blender.md)。

已有 Blender 窗口时，可在仓库根目录用下面的命令将[插件目录](blender/gta6_avatar_studio)打包，再到 Blender 的插件偏好设置选择「从磁盘安装」。启用后按 **N → GTA6 → 允许 AI 控制**。

```powershell
python -m zipfile -c GTA6-Avatar-Studio.zip blender/gta6_avatar_studio
```

连接后，把下面的要求发给能运行本机命令的 AI。

> 用 $gta6-character-swap-mod-maker-skill 连接我打开的 Blender。选中当前角色，播放慢速挥手，切到正面，停在抬手最高的那一帧。保留原动作。

[AI 控制脚本](scripts/blender_ai.py) 使用本机 JSON 消息，无需网络服务。它直接调用 Blender 的骨架和时间轴。游戏内的原生蒙皮和发束求解仍需游戏运行时。

## 先选你要的结果

| 目标 | 需要准备 | 可直接生成 |
| --- | --- | --- |
| 先拿到源码框架 | 指定 Lucia 或 Jason，Python 3.11+ | 目标配置、Rust 插件工程、按键和备选 TOML |
| 把一个自备模型换到主控身上 | 绑定好的模型和贴图，编译时另备兼容 SDK | 单主控工程、GLB、颜色图。可用自编插件或已有 Model Replacement |
| 按 Tifa 的做法制作三档角色 | 自备模型、兼容的 Classic 高清绑定参考、Blender 或匹配的 bpy、Node | HD / MID / LOW、三张材质图、`Classic290.pack`、逐档顶点对应表和接入清单 |
| 开发同伴、表情、动态头发、换装和完整安装器 | 上述资产及可修改的配套角色源码和宿主 | 按下方工作流移植。每个角色要重建自己的动态数据 |

仓库附带工具、预设和通用插件源码。游戏、人物素材、Classic 参考模型、Tifa 专用运行时和编译成品需另备。三档导出完成后，仍要让读取器和角色代码匹配新网格，不能把新包直接覆盖到现用 Tifa 安装目录。

## 交给 AI 制作

下载并解压整个仓库，或按下面的命令安装到 Codex。把模型和工作目录告诉能读取本机文件、运行工具的 AI。

```powershell
git clone https://github.com/Elw1ngL0ve/GTA6-Character-Swap-Mod-Maker-Skill.git "$HOME\.codex\skills\gta6-character-swap-mod-maker-skill"
```

**从一个新模型开始**

> 用 $gta6-character-swap-mod-maker-skill 把我提供的模型做成替换 Lucia 的 GTA6 人物 MOD，保留 Jason。使用指定服装，处理骨架、UV、贴图和面数，生成可继续开发的 VIper 工程。工具链齐全时编译插件，告诉我输出位置和实际完成的步骤。

**按 Tifa 的流程接入已有源码**

> 用 $gta6-character-swap-mod-maker-skill，读取我的角色源码、源模型和 Classic 高清绑定参考。先做三档资产，保留每档顶点对应表，再接入原生蒙皮、表情和发束。让多套服装共用身体与头脸，第一人称保留身体和手臂。在原工程生成本地安装包。

要替换 Jason，就指定“目标是 Jason，保留 Lucia”。通用模板按本人的实时骨架工作。完整同伴、换装和动态数据以 Lucia 为例，移植前要取得新目标对应的部件和骨表。

## 命令行快速开始

在仓库根目录运行，按需求选一条。生成器只写新输出目录。

```powershell
# 只生成源码，两个目标任选
python -B scripts/create.py lucia out/lucia-source
python -B scripts/create.py jason out/jason-source

# 以下模型处理依赖只需准备一次
python -m pip install -r requirements.txt
npm install --ignore-scripts --no-save --package-lock=false meshoptimizer@0.25.0

# 已绑定、单网格单材质 GLB。主色已内嵌时可省略 --texture
python -B scripts/create.py lucia out/lucia --model 'C:\Models\hero.glb' --texture 'C:\Models\hero.png'

# FBX、BLEND 或多材质模型。auto 选用本机 Blender
python -B -X utf8 scripts/create.py jason out/jason --model 'C:\Models\hero.fbx' --blender auto --faces 9000

# 生成 Lucia 三档资产，只借用参考文件的静置骨架
python -B -X utf8 scripts/avatar.py classic 'C:\Models\hero.blend' out/hero --rig 'C:\Models\Classic\Tifa00_0.glb'
```

多套衣服、复杂材质或自定义骨架先[清点并填写设置](references/models.md)。离线转换也可用 `--bpy-python "C:\Tools\rig-py\Scripts\python.exe"` 指定装有匹配版 bpy 和 NumPy 的独立解释器。三档路线可按材质提供法线与高光图，缺省通道记录在 `report.json`。

## 从模型到安装包

| 工作阶段 | 做法与产物 |
| --- | --- |
| [01　选择目标与插件](references/generic.md) | 单主控识别、通用工程、两种加载入口、编译和恢复 |
| [02　制作模型与材质](references/models.md) | 静置对齐、权重、UV、三档减面、颜色 / 法线 / 高光、顶点来源 |
| [03　接入原生角色](references/native.md) | 按三角面选手脚部件，绑定实体、骨架和材质，保持同伴远近景 |
| [04　制作动作与头发](references/animation.md) | 原生手臂蒙皮、眼睑嘴型、发片导向、肩背接触、第一人称 |
| [05　制作多套服装](references/wardrobe.md) | 固定头脸和发型，共用一套身体，分别生成衣片和可见区域，成对切换 |
| [06　构建与交付](references/runtime.md) | 配套插件、镜像、VODKA 核心、安装器、升级和发布清单 |
| [同伴与分档排查](references/companion.md) | 用实测日志区分乘车破碎、超远景回原皮和切档卡顿，按实际模型和姿势骨骼定位。另见 [VODKA 适配与语音下载器更新](references/runtime.md) |
| [按症状定位](references/bugs.md) | 模型不出现、贴图异常、衣服缺面、发圈残留、同伴消失、动作停顿 |

Tifa 对应工程的按键为 `PageUp / PageDown` 循环换装、`Delete` 恢复、`Insert` 重新应用。通用源码插件提供后两项。生成资产或编译成功只说明对应步骤已完成，游戏里的动作和画面需要实机观察。

非官方制作工具。接口参考 [VIper SDK](https://github.com/viper-community/viper) 和 [Model Replacement](https://github.com/viper-mods/mod-model-replacement)。使用有权处理的模型与贴图，分发时遵守素材及依赖许可。
