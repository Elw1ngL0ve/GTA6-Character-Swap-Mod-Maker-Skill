# 从源模型到三档资产

在技能目录操作。制作普通单主控插件直接用[通用工程](generic.md)。下文的三档输出用于能改读取器和运行时的 Lucia 工程。Tifa 的 Classic 主模型是已经定型的资产。维护它的服装或发束时直接沿用现有主模型。

## 选定模型

- 保留用户提供的原件。压缩包只取模型、贴图和需要的外部缓冲，保留相对路径，拒绝越界条目和链接。使用可信 Blender 4.5 后台进程或装有 bpy 4.5、NumPy 的独立 Python。导入时关闭自动脚本。
- BLEND、FBX、GLB、glTF 都按静置姿势处理，VRM 先走 glTF 兼容导入。OBJ 可清点，转换前先绑定。没有人形骨架时在工作文件中对齐目标骨架，按区域从最近的同侧表面转移权重。腋下分开胸侧和上臂，手指按指别，左右裤腿分开。未绑定的服饰先随对应身体表面蒙皮。
- 检查现有模型里的形态键名称、活动 UV、材质、贴图、修改器和可见性。选同一骨架的身体与服饰。保留会露出的皮肤和必要的内衬。不同造型、重复身体、舞台和控制器分开处理。

```powershell
# 这些路径换成本机可信工具和素材路径。每个输出目录首次创建
$blender = 'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
$model = 'C:\Models\hero.blend'
$rig = 'C:\Models\Classic\Tifa00_0.glb'
python -B -X utf8 scripts/avatar.py --blender "$blender" inspect "$model" out/scan
```

`inspect` 不依赖 Classic。根据 `out/scan/work/inventory.json` 编辑 `out/scan/settings.example.json`，另存为 `out/settings.json`。能直接选定可见网格的简单模型可跳过清点并省略 `--settings`。使用 bpy 时把整段 `--blender "$blender"` 换成 `--bpy-python "C:\Tools\rig-py\Scripts\python.exe"`。外层 Python 需要 [requirements.txt](../requirements.txt) 中的库。

```json
{
  "objects": ["Body", "Hair", "Jacket", "Earring"],
  "bones": {"Pelvis": "Hips", "Arm_L": "LeftUpperArm"},
  "rigid": {"Earring": "Head_JNT"},
  "textures": {"JacketMaterial": "C:/Models/jacket-color.png"},
  "normals": {"JacketMaterial": "C:/Models/jacket-normal.png"},
  "specular": {"JacketMaterial": "C:/Models/jacket-spec.png"},
  "repeat": [],
  "triangles": [96000, 13500, 7600]
}
```

只填实际需要的条目。`objects` 是源对象名，`bones` 从源骨名指向目标关节名，`rigid` 的值为源骨名，仅用于整件随动的小饰品。贴图以源材质名为键，路径用绝对路径。`normals` 和 `specular` 仅供 `classic`，输入应已按目标着色器打包成 RGBA 数据。`triangles` 为分档目标，实际面数取决于简化结果。

## 对齐与烘焙

1. Blender 世界位置 `(x,y,z)` 转成 `(x,z,-y)`，UV 翻转 V。脚本已做坐标变换。统一单位到米，冻结静置姿势。减面前保留未简化网格和表情基形。
2. 用肩线和骨盆到颈部的方向确定基准，按躯干长度设整体比例，再分别对齐上臂、前臂、大腿、小腿的首尾。保留角色原有轮廓。静置肩、腕或脚底偏离时先改源姿势。`classic` 会做分段近似对齐，通用 Blender 导出保留源尺寸。
3. 复杂节点、图层、独立透明度和多 UV 先烘焙。颜色保留透明度。法线与高光按数据通道处理。`repeat` 只列确认平铺的材质，每轴最多四格。先铺满跨格区域，避免对三角形各顶点单独取余。
4. 同位置可拆 UV 或法线，接缝两侧保留相同蒙皮。每点取最大四项并归一。HD 保留 23 根主体骨和 30 根手指骨，MID、LOW 将指节影响归入各自手掌。按面保留所属材质区与左右肢体边界。细长发束、眼睑、嘴唇、领口和裙摆需要单独留面时，先在素材阶段分区安排预算。

## 导出 Classic

需要一份有权使用的 Classic 高清 `Tifa00_0.glb`。工具读取其固定 53 关节顺序、父子关系和纯平移逆绑定矩阵，取前 23 根构建中低档。不带入参考网格、贴图或表情。缺少参考时仍可用 [create.py](../scripts/create.py) 交付通用工程。

```powershell
# 仅在依赖缺失时准备。已有模块可用全局参数 --meshopt 指向其 index.js
python -m pip install -r requirements.txt
npm install --ignore-scripts --no-save --package-lock=false meshoptimizer@0.25.0
python -B -X utf8 scripts/avatar.py --blender "$blender" classic "$model" out/hero --rig "$rig" --settings out/settings.json
```

| 相对 `out/hero` 的结果 | 后续用途 |
| --- | --- |
| `Models/Tifa00_0.glb`、`_1.glb`、`_2.glb` | HD、MID、LOW。文件名沿用加载约定。新角色由目标工程和清单区分 |
| `Models/Tifa.png`、`Tifa.tex`、`TifaN.tex`、`TifaS.tex` | 预览色图、4096² 主色、2048² 法线和高光。缺少参数图时 `report.json → tiles[].defaults` 指出使用默认值的材质 |
| `Models/Classic290.pack`、`trial.txt` | 六段整包和配置。挂载成功时优先读包。换图时同步打包和更新清单 |
| `report.json` | `mapping.anchors`、`objects`、`tiles`、`assets.lods`、`assets.lengths`。每档记录点面数、两部件面数、边界及文件摘要 |
| `work/surface-map.npz` | `lod0/1/2` 的第 i 行对应这一档 GLB 顶点 i。四列依次是对象序号、求值后的顶点号、面角号、材质序号。对象和材质分别查 `objects`、`tiles` |

```python
import json, numpy as np
from pathlib import Path

root = Path("out/hero")
report = json.loads((root / "report.json").read_text("utf8"))
with np.load(root / "work/surface-map.npz", allow_pickle=False) as mapping:
    for q in range(3):
        obj, vertex, loop, material = mapping[f"lod{q}"].T
        hair_ids = np.flatnonzero(obj == report["objects"].index("Hair"))  # 换成实际对象名
        # hair_ids 是该档发片索引，vertex[hair_ids] 用于取同一求值网格上的静置坐标
```

表只对同一求值拓扑有效。改变会增删点的修改器、焊接、简化、UV 拆点或顶点顺序时，连同依赖表一起重建。多个材质合并在同一个对象里时继续按材质和连通区域分组。

## 交给运行时

`classic` 输出带基础蒙皮的离线资产。单档支持 1,500–90,000 点、1–120,000 面，坐标分量在 ±2 米内，UV 在 0–1，每顶点权重和误差不超过 0.002。三角形需能由[同一部件的骨表](native.md)完整覆盖。处理报错时定位到对应档位、三角形和源网格。

新包必须用自身段长、拓扑和表情、发片、视角分区接入目标源码。原版 Tifa 的 HD 点面数及专属表是固定的。直接覆盖原安装目录会导致加载被拒或错位。进入[原生接入](native.md)或按用户要求交付资产。
