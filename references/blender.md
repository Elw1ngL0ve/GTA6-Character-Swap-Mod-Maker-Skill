# Blender 角色动作工作台

人看视口，AI 通过本机命令读场景、摆姿势、写关键帧。控制端只需 Python 3.11+ 标准库，Blender 使用自带的 Python。插件不需要 API 密钥，也不会把模型发到云端。

## 版本选择

工作台 1.1 和离线提取器的适配范围为 Blender 4.5 LTS 至 5.3。插件的 `bl_info["blender"]` 声明[最低版本](https://docs.blender.org/manual/en/4.5/advanced/scripting/addon_tutorial.html)。保留 4.5 入口，5.x 依据官方 API 适配，尚未逐版实测。其他版本需以实际接口为准。

| 版本 | 导入与动画 |
| --- | --- |
| 4.5 LTS | FBX 优先沿用 `import_scene.fbx`。关闭节点的材质取基础颜色。用动作槽保存原绑定 |
| 5.0、5.1、5.2 LTS、5.3 | FBX 优先用 [`wm.fbx_import`](https://developer.blender.org/docs/release_notes/5.0/pipeline_io/)。直接读材质节点树。关键帧写入指定骨架的[动作槽](https://developer.blender.org/docs/release_notes/5.0/python_api/) |

`open` 和 `avatar.py` 默认自动查找，`create.py` 需写 `--blender auto` 才走 Blender。显式 `--blender` 优先，其次是 `BLENDER` 环境变量、`PATH` 和常见安装目录。Windows 下按版本号从高到低找 Blender Foundation 正式版目录，再找默认 Steam 位置。便携版可以直接传路径，也可在技能根目录的 `local/blender.txt` 写一行可执行文件绝对路径，作为自动查找的后备。指定路径失效时会报错。多个项目对导入结果有不同要求时，各自指定版本。

打开已有 `.blend` 时使用能读取该文件的 Blender，优先选择原保存版本或更新版本。工作台的 `load` 向当前场景添加模型。直接处理 `.blend` 请在 Blender 中打开后连接，或在独立进程中做[离线提取](models.md)。

离线提取的 `work/inventory.json` 记录 `blender` 和 `importer`。完整 Blender 自带 bpy。使用 `--bpy-python` 时选装有匹配版 bpy 和 NumPy 的独立解释器，例如 [Blender 5.1 使用 Python 3.13](https://developer.blender.org/docs/release_notes/5.1/python_api/)。另备的 Tifa 服装工程仍可保留原有 bpy 4.5 依赖。

## 打开工作台

**方案一，在已有 Blender 中使用**

1. 在技能根目录把 `blender/gta6_avatar_studio` 整个目录打包为 ZIP，保留顶层 `gta6_avatar_studio/__init__.py`。已有插件 ZIP 可直接使用。
2. 在 Blender 的「编辑 → 偏好设置 → 插件」菜单选「从磁盘安装」，选中 ZIP，启用 **GTA6 Avatar Studio**。
3. 在 3D 视口按 `N`，进入 **GTA6 → 角色动作工作台**。选择已有骨架，或用「导入 GLB / glTF / FBX」添加模型。外部贴图和缓冲文件保持原相对位置。FBX 只取静态绑定，保留原文件中的动画数据不变。
4. 点击「允许 AI 控制」。用户随时可以断开。打开其他 .blend 文件时会断开，需在新场景重新连接。

**方案二，直接启动独立预览窗口**

从技能根目录执行。启动器用 `--factory-startup --disable-autoexec` 打开新进程并加载随附的插件。省略 `--model` 时手动导入。省略 `--connect` 时从侧栏连接。省略 `--motion` 时保持导入后的姿势。一次导入多个骨架时先选定目标，再播放预设。

```powershell
python -B scripts/blender_ai.py open --chinese --connect --model 'C:\Models\hero.glb' --motion walk
```

`open` 只报告新进程的路径、PID 和是否请求连接。已连接窗口才出现在 `sessions`。要单独选定某个 Blender，把 `--blender 'C:\Tools\Blender\blender.exe'` 放在 `open` 后。原有快捷方式仍可直接调用 `blender.exe --factory-startup --disable-autoexec --python "<技能目录>\scripts\open_studio.py" -- --chinese --connect`。

导入后在侧栏选择呼吸待机、原地行走、跑步、挥手或下蹲。调节幅度和周期后再点动作生成。0 帧按场景帧率计算，手动周期为 12–600 帧。可暂停、拖动时间轴、切换正侧背面或显示骨架。手动调姿时选中骨骼，使用 Blender 原生旋转和关键帧工具。

### Classic 手臂预览

仅使用与 `classic.py` 内 HD 摘要匹配的 Classic 高清 GLB 时，给启动命令或 `blender_ai.py load` 加 `--rest-fit "C:\Models\Classic\fit324_0.bin"`。该文件来自已有角色源码的 `tifa/client/viper-main/crates/viper/src/`，由使用者本机提供。模型摘要、点号和位移范围匹配后，在临时导入数据中应用静置坐标和法线，保持原文件不变。侧栏显示「已应用 Classic 静置修形」，`scene` 的骨架记录会带 `rest_fit=true`。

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
python -B $ai --timeout 60 load 'C:\Models\hero.fbx'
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

- `sessions` 与 `scene` 都返回 `blender` 和 `studio` 版本。`scene` 还返回当前视图层的对象、骨架、形态键、动作、`action_slot` 和帧。多角色共用一个动作时，按骨架和槽标识定位。`pose --key` 首次写入会复制原动作并选择对应的槽。临时预览期间若手动切换了槽，先保留或还原，再继续写关键帧。
- `load` 返回新增的对象、骨架及实际使用的 `importer`。FBX 只在首选接口未注册时选用另一接口。导入已开始后失败，先处理错误，避免在同一场景重复添加对象。
- `bones` 返回骨名、父级、世界坐标的首尾位置和局部变换。`--match` 按骨名片段过滤。`view` 支持 `front / back / left / right / three / current`，控制视口。`transform Camera` 才会移动名为 Camera 的真实相机对象。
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
