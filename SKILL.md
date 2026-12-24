---
name: gta6-character-swap-mod-maker-skill
description: 制作 GTA6（GTA VI）Lucia 或 Jason 人物替换 MOD。支持 Blender 插件和 AI 实时控制场景、骨架、表情、动作和关键帧，以及 Tifa 的三档资产、原生蒙皮、发束、换装、VODKA 打包、同伴远景和乘车卡顿排查。
---

# GTA6人物替换MOD制作Skill

从用户指定的模型、目标人物和交付物开始。已有工程就从受影响的步骤接续。修改一套衣服时保留脸和发丝编号，修镜头时保留身体和手臂，改安装器时复用未变的模型。只处理明确指定的主角。目标无法从上下文确定时再问。

## 先选入口

| 手里的输入和任务 | 从哪里开始 | 能交付什么 |
| --- | --- | --- |
| 在 Blender 中看模型、让 AI 调姿、改表情、写关键帧或播放动作 | [Blender 角色动作工作台](references/blender.md) | 通过 `scripts/blender_ai.py` 操作已连接的窗口，动作可还原或保留 |
| 自备模型替换 Lucia 或 Jason，或只要源码 | [通用工程](references/generic.md) | `scripts/create.py` 生成单主控 VIper 工程和备选 TOML。两个入口选一个 |
| 要做类似 Tifa 的完整 Lucia 角色，有兼容的 Classic 高清骨架参考 | [资产制作](references/models.md) → [原生接入](references/native.md) | `scripts/avatar.py classic` 生成三档资产和顶点对应表。完整运行时需要配套源码 |
| 维护已有 Tifa 或移植其功能 | [动作与发束](references/animation.md)、[共用素体换装](references/wardrobe.md)、[构建与交付](references/runtime.md) | 按用户指定范围更新原工程 |
| 同伴残缺、切人后退回原模型、上车卡顿或远景拉伸 | [同伴与分档排查](references/companion.md) | 分清绘制请求、实际模型和姿势骨骼，定位破碎、原皮和重复加载出现的阶段 |
| 有日志、截图或具体缺陷 | [按症状定位](references/bugs.md) | 从最后一次有效绑定或失败步骤定位到代码与输入，明确的纠错直接处理 |

Lucia 预设在 [presets/lucia](presets/lucia)，Jason 在 [presets/jason](presets/jason)。通用插件只跟踪主控。Jason 使用自己的骨架和部件，制作同伴或完整换装需要另取其配装、骨表和材质数据。下文的手脚双部件、发型编号和服装布局来自 Lucia。

## 人看视口，AI 控制动作

已有窗口时先从技能目录运行 `python -B scripts/blender_ai.py scene`，按实际骨名和对象名操作。多窗口用 `sessions` 和 `--session` 定位。连续动作优先用 `clip`，修改已有动作时用 `pose --key`，不要用新预设覆盖用户正在调整的临时动作。以命令回执说明改动，区分 Blender 预览蒙皮和游戏运行时。详见[工作台用法](references/blender.md)。

## 做一个完整角色

1. **清点和选装。** 从用户提供的源文件选定一具人形骨架、一套连续可见的身体和初始服装。复杂模型先 `inspect`，按对象名、材质名和关节名填设置。保留原件，禁用素材脚本。只有图片时说明还缺什么三维数据。
2. **固定静置造型。** 在米制 Y-up 空间对齐肩、肘、腕、骨盆、膝、踝。绑定主骨，按同一区域的原生表面传递动作权重。先处理接缝和遮挡，再做 UV、材质和分档。输出物按[资产制作](references/models.md)选择。
3. **接入游戏。** 让游戏继续控制角色、剧情和动作。认准实体和当次配装，按整面骨权重选择承载部件。材质、几何与可见性只对该实例成对发布，失效时恢复。见[原生接入](references/native.md)。
4. **按需求增加表现。** 用各档顶点对应表重建表情、头发和视角遮罩。需要多套衣服时固定头脸和发型，复用一套身体，仅保存每套衣服的可见区域和新增面。见[动作与发束](references/animation.md)和[换装](references/wardrobe.md)。
5. **交付到指定阶段。** 源码、离线资产、插件、配套宿主、安装包、本机安装和对外发布分别记录。按[构建与交付](references/runtime.md)增量构建。仅在要求安装、启动、实机观察或发布时执行相应操作。保留原游戏、存档、个人设置、其他角色和未提交修改。

## 继续上次的工作

记录目标、实际入口、所用骨架、生成物路径、已完成的最后一步和下一步依赖。优先复用已有的 `project.json`、`report.json` 和构建清单。顶点顺序改变就重建引用这些编号的表。只改配色时复用几何和编号，只改一件衣服时保留其他套装。失败后只处理受影响的部分。交付时区分源码实现、已生成的文件和实际观察到的画面。

以下文档中的 `scripts/`、`templates/`、`presets/` 相对本技能目录。`tifa/`、`build.py`、`pair.py` 和 `package_local.py` 相对另备的角色源码工程。仓库只提供制作工具、预设和操作方法。
