# Blender 角色动作工作台

用 Blender 4.5 的真实骨架和时间轴做可交互预览。人看视口，AI 通过本机命令读场景、摆姿势、写关键帧。控制端只需 Python 3.11+ 标准库。需要能执行本地命令的 AI。插件不需要 API 密钥，也不会把模型发到云端。

## 打开工作台

**方案一，在已有 Blender 中使用**

1. 在技能根目录把 `blender/gta6_avatar_studio` 整个目录打包为 ZIP，保留顶层 `gta6_avatar_studio/__init__.py`。已有插件 ZIP 可直接使用。
2. 在 Blender 的「编辑 → 偏好设置 → 插件」菜单选「从磁盘安装」，选中 ZIP，启用 **GTA6 Avatar Studio**。
3. 在 3D 视口按 `N`，进入 **GTA6 → 角色动作工作台**。选择已有骨架，或用「导入 GLB」添加模型。外部主色图留在 GLB 所引用的位置。
4. 点击「允许 AI 控制」。用户随时可以断开。打开其他 .blend 文件时会断开，需在新场景重新连接。

**方案二，直接启动独立预览窗口**

从技能根目录执行，换成已有的可信 Blender 路径和自备模型。脚本只用于一个全新的 Blender 进程，直接加载同目录下的插件源码。省略 `--model` 时手动导入。省略 `--connect` 时从侧栏连接。省略 `--motion` 时保持导入后的姿势。

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
& $blender --factory-startup --disable-autoexec --python "$PWD\scripts\open_studio.py" -- --chinese --connect --model 'C:\Models\hero.glb' --motion walk
```

导入后在侧栏选择呼吸待机、原地行走、跑步、挥手或下蹲。调节幅度和周期后再点动作生成。0 帧按场景帧率计算，手动周期为 12–600 帧。可暂停、拖动时间轴、切换正侧背面或显示骨架。手动调姿时选中骨骼，使用 Blender 原生旋转和关键帧工具。

### Classic 手臂预览

使用已经定稿的 Tifa 2.1.6 高清模型时，给启动命令或 `blender_ai.py load` 加 `--rest-fit "C:\Models\Classic\fit324_0.bin"`。该文件来自已有角色源码的 `tifa/client/viper-main/crates/viper/src/`，由使用者本机提供。模型摘要、点号和位移范围匹配后，在临时导入数据中应用静置坐标和法线，保持原文件不变。侧栏显示「已应用 Classic 静置修形」，`scene` 的骨架记录会带 `rest_fit=true`。

插件对匹配的 Classic 高清模型按肘部截面平滑上臂与前臂的权重，保留原有手指、手腕与躯干分配，开启保持体积。动作预设按实际屈肘平面和手掌方向控制扭转。Blender 使用预览权重。游戏中的 ARM365 会从当时加载的 Lucia 高清表面取样，不能凭预览判断正式版动作效果。其他模型保留自己的导入权重。

## AI 操作顺序

1. 在技能根目录调用 `scripts/blender_ai.py`。先取 `scene`，按需要用 `bones` 查实际名称。用户指定窗口时使用对应 ID。多个窗口在线必须先用 `sessions`，然后把 `--session ID` 放在子命令之前。
2. 只修改明确指定的骨架或对象。姿势变化优先使用 `pose`。制作连贯动作优先一次性发送 `clip`，避免逐帧往返。用 `frame` 停到需要观察的帧，`play` 播放，`pause` 原地暂停。每条命令等待 Blender 对本次操作的回执。
3. 用户调整同一段动作时继续用 `pose --key`。新建预设或 `clip` 将替换尚未保留的临时动作。需要保留时先 `keep`。保留只把动作留在当前场景，保存到磁盘由用户决定。
4. 预览前的动作、骨架局部姿势和帧范围可通过 `restore` 恢复。手动变换对象、表情、直接摆姿势和导入属于场景编辑，使用 Blender 的撤销。`restore` 仅处理工作台管理的临时骨架动作。切到别的骨架前先处理现有预览。

### 常用命令

下面是独立示例。用实际的骨架名、对象名、形态键名替换示例值。

```powershell
$ai = 'scripts/blender_ai.py'
python -B $ai sessions
python -B $ai scene
python -B $ai bones --rig Armature --match Arm
python -B $ai --timeout 60 load 'C:\Models\hero.glb'
python -B $ai select Armature
python -B $ai view three --object Armature --bones on
python -B $ai motion walk --rig Armature --strength 0.85 --frames 32
python -B $ai frame 12
python -B $ai pose RightForearm --rig Armature --rot 15 0 -20 --key 12
python -B $ai morph Tifa00_0 JawOpen 0.35
python -B $ai transform Camera --loc 0 -4 1.5 --rot 85 0 0
python -B $ai play
python -B $ai pause
python -B $ai restore
```

- `scene` 返回当前视图层的对象、骨架、形态键、动作和帧。`bones` 返回骨名、父级、世界坐标的首尾位置和局部变换。`--match` 按骨名片段过滤。`view` 支持 `front / back / left / right / three / current`，控制视口。`transform Camera` 才会移动名为 Camera 的真实相机对象。
- `rot` 为局部 XYZ 欧拉角的度数，`loc` 为局部位移，`scale` 为缩放比例。给出的通道按绝对值设置。骨骼坐标以各自的静置方向为基准。不同骨架同样的角度可能产生不同动作。`--key` 写到指定帧，不给帧号时只摆当前姿势，播放已有动画时可能被覆盖。
- `motion` 支持 `idle / walk / run / wave / squat`，`--paused` 从起始帧暂停。预设使用身体方向、肢段长度和足部目标做程序化运动。需要可识别的骨盆、躯干、头和左右四肢。控制器、约束和自定义命名的骨架用实际骨名直接调姿。
- `morph` 修改已有的非基形键。当前 Classic 高清模型可以有 `JawOpen、BlinkL、BlinkR、LookRight、LookUp、LipWide`。自备角色以 `scene` 实际列出的形态键为准。[三档导出](models.md) 的基础蒙皮包需另做形变数据。
- `transform` 和 `pose` 的位置、旋转和缩放可组合。`morph` 与 `transform` 指定 `--key` 时会写入对应对象或形态键自己的动画。预览动作中可读取 `scene.preview` 确认当前受控骨架。

### 一次提交自定义动作

将以下 JSON 存为工作目录下的 `nod.json`。示例在 25 帧内让头部沿骨骼局部 X 轴转动再回来。若模型的头部轴向不同，按该骨架调整。动作数据保存在 Blender 的 Action 里，可用曲线编辑器继续调节。

```json
{
  "op": "clip",
  "rig": "Armature",
  "name": "点头",
  "keys": [
    {"frame": 1,  "bones": {"Head": {"rot": [0, 0, 0]}}},
    {"frame": 12, "bones": {"Head": {"rot": [14, 0, 0]}}},
    {"frame": 25, "bones": {"Head": {"rot": [0, 0, 0]}}}
  ]
}
```

```powershell
python -B scripts/blender_ai.py send nod.json
```

每组 `bones` 可同时指定多根骨骼，帧号严格递增。`send -` 接受 UTF-8 标准输入。其他 Python 程序也可从 `scripts/blender_ai.py` 导入 `request(payload, session=None, timeout=12)`。例如 `request({"op":"frame","frame":12})`。

## 连接与限制

插件用当前用户的本机文件目录传递 JSON，窗口定时器在 Blender 主线程执行限定操作。Windows 下会话位于 `%LOCALAPPDATA%\GTA6Avatar\blender`。无网络监听，无通用 Python 执行、删场景或覆盖存盘命令。连接期间，同一用户权限下的其他本地程序也能发送命令。只连接可信环境，不用时随时断开。

- 无在线窗口时确认已启用插件并连接。视口正在渲染或有阻塞对话框时命令可能等待。大模型可调高 `--timeout`。命令已被取走但未收到结果时，先查看当前状态，再决定剩余动作。
- 调姿后效果被覆盖时看活动动作、自动关键帧、约束和 NLA。对动画控制骨写入时先确认它实际控制的部位。动作明显朝错方向时先处理源模型的左右、正面和静置轴。
- 这里预览的是 Blender 的蒙皮、局部动作和已导入形态键。可以观察穿模和关节变形。GTA6 原生发束、游戏内表面权重、游戏特定服装数据和实际 LOD 切换需在对应运行时观察。
