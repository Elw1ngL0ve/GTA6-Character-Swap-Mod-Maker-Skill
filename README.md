# GTA6人物替换MOD制作Skill

把这份 Skill 和你自己的 3D 人物模型交给 AI，指定替换 **Lucia（露西亚）** 或 **Jason（杰森）**，就能从预设生成一个 VIper 人物替换 MOD 工程。

[下载完整 Skill ZIP](https://github.com/Elw1ngL0ve/GTA6-Character-Swap-Mod-Maker-Skill/archive/refs/heads/main.zip) · [AI 入口](SKILL.md) · [Lucia 源码预设](presets/lucia) · [Jason 源码预设](presets/jason) · [常见 Bug](references/bugs.md)

## 直接发给 AI

下载 ZIP 并解压，把整个文件夹和模型交给能读取文件、运行本地工具的 AI。也可以直接把下面这段发给具有仓库访问能力的 AI。

> 读取 https://github.com/Elw1ngL0ve/GTA6-Character-Swap-Mod-Maker-Skill 的 SKILL.md 和配套脚本。用我提供的人物模型制作 GTA6 人物替换 MOD，目标是 Lucia，保留 Jason。根据模型选择预设，处理骨骼、贴图和面数，生成独立的 MOD 工程。如果本机具备配套环境，继续编译插件。告诉我产物在哪、还需要哪些依赖。保留原游戏、存档和其他 MOD。

要替换杰森，把目标改成 **Jason，保留 Lucia**。只想要预设源码时可以先不提供模型。

### 安装到 Codex

```powershell
git clone https://github.com/Elw1ngL0ve/GTA6-Character-Swap-Mod-Maker-Skill.git "$HOME\.codex\skills\gta6-character-swap-mod-maker-skill"
```

新会话里输入 `$gta6-character-swap-mod-maker-skill` 和你的要求。用 ZIP 安装时，确保 `SKILL.md`、`scripts`、`templates` 和 `presets` 在同一层。

## 两位主角的预设

| 目标 | 模型 ID | 预设文件 | 游戏中保留 |
| --- | --- | --- | --- |
| Lucia | `0x6B13B6B43F959856` | [Rust](presets/lucia/target.rs) · [TOML](presets/lucia/viper_model_replacement.toml) · [工程参数](presets/lucia/project.json) | Jason |
| Jason | `0xFBF1DAE41545B75D` | [Rust](presets/jason/target.rs) · [TOML](presets/jason/viper_model_replacement.toml) · [工程参数](presets/jason/project.json) | Lucia |

两套预设各有目标识别、资产命名和模组配置，共用[原生替换源码](templates/viper/src/lib.rs)。源码插件在所选人物由玩家控制时读取其骨架和服装部件，切换人物或进入过场时请求恢复。**仓库提供源码和配置，不附带原版角色模型、游戏文件、第三方人物素材或编译好的 DLL。**

## 本地快速生成

在仓库根目录打开 PowerShell，使用 Python 3.11 或更高版本。每次指定一个新的输出目录。所有操作都在新工程里完成，生成器不安装到游戏目录。

```powershell
# 只提取源码预设，仅需 Python
python scripts/create.py lucia out/lucia-source
python scripts/create.py jason out/jason-source

# 直接使用已绑定的单网格 GLB 和单张颜色图
python -m pip install -r requirements.txt
python scripts/create.py lucia out/lucia --model "C:\Models\hero.glb" --texture "C:\Models\hero.png"

# GLB 已内嵌单张 UV0 主色时，可省略 --texture
python scripts/create.py jason out/jason --model "C:\Models\hero.glb"
```

### BLEND、FBX 或多材质模型

需要 Blender 4.5。简化面数时另需 Node.js 和 meshoptimizer。Blender 路线提取网格与骨骼，合并主色图集，将权重整理到最多 23 根主体骨，每点保留四个影响。输入模型需有可用的绑定和 UV。

```powershell
npm install --no-save --package-lock=false meshoptimizer@0.25.0
$blender = "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
python scripts/create.py jason out/jason-fbx --model "C:\Models\hero.fbx" --blender "$blender" --faces 9000
```

多套服装、辅助骨、程序材质请读[设置示例](references/generic.md#自定义-blender-设置)。`9000` 是减面目标，实际容量取决于游戏中当前装束。源模型的身高和静置姿势仍需贴合目标。

## 拿到工程以后

| 用途 | 选择 |
| --- | --- |
| 已安装兼容的 VIper Model Replacement | 选生成目录中的 `alternative/viper_model_replacement.toml`，配合 `mods/models` 的 GLB 和 TEX。已有配置请先保留，再按目标合并 |
| 想自己开发和编译 | 进入生成的 `plugin` 目录，使用 Rust 和兼容的 VIper SDK 执行 `cargo build --release`。支持 `--sdk` 指向本地 SDK。源码插件默认 Insert 重新应用，Delete 恢复 |

同一目标选一种方式。详细依赖、安装位置和日志判断见[通用工程说明](references/generic.md)。

## 从 Tifa 项目提炼的经验

- [如何让整身网格跟随 Lucia 的原生动画](references/native.md)　从三档模型、材质和骨表，到双部件承载、私有绘制、动作更新与恢复。
- [遇到过的 Bug 和实际影响](references/bugs.md)　包含身体缺失、残留眉睫、待机消失、手臂扭曲、脸部黑斑、发丝黑边、骑车和叉腰等案例。
- [模型输入与绑定](references/models.md) · [Classic 构建流程](references/runtime.md)　进阶用户可用匹配的 Lucia Classic 模板制作三档资产。依赖的专用源码、模型模板和宿主需自行准备。

**当前范围**　通用双主角预设是开发起点，尚未编译或实机验收。历史 Tifa 工程中的同伴替换、专用表情、发丝、衣摆和手臂修正依赖特定拓扑与配套宿主。Jason 使用自己的运行时骨架，不能照搬 Lucia 的骨表和修正数据。

本项目为非官方工具。参考 [VIper SDK](https://github.com/viper-community/viper) 和 [Model Replacement](https://github.com/viper-mods/mod-model-replacement) 的接口。使用自己有权处理的模型与贴图，分发前请分别确认素材和依赖的许可。
