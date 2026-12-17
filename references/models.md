# 自备人物模型的输入和适配

用于将新人物适配到 Lucia。现有 Tifa 的运行时路径见[原生加载](native.md)，接入新版宿主前看[旧模板与新版差异](runtime.md)。下列步骤按任务选用，不在用户只问原理或反馈问题时转换模型。

## 环境

通用路线先读 [SKILL.md](../SKILL.md)。本页的三档与固定数值只针对 Classic 模板。仅当已有 V31.3.1 的 payload 时，才使用 avatar.py prepare。设置 AVATAR_BASE 指向含 Files/Models 和 Source/Wardrobe 的目录。技能不含游戏、原模型、运行时或第三方工具。

- 使用 Python 3.11+、NumPy、Pillow、Blender 4.5、Node 和参考 MeshoptSimplifier。换目录时用 `python -B avatar.py --base <payload> --blender <blender.exe> --meshopt <package/index.js> prepare <model> <new-dir>`。全局路径参数放在子命令前。按实际路径替换尖括号。只使用可信工具目录。
- 仅检查模型时用 `inspect`。仅准备资产和源码时省略 `--build`。自定义编译位置用 `python -B build_guest.py <new-dir> --base <payload> --rust <工具链目录> --sysroot <MSVC标准库根> --cargo-home <离线依赖目录> --llvm-bin <LLVM-MinGW的bin>`。`--reader-only` 仅验证真实 Rust 包读取器。脚本使用新建目录，已存在时保留以前结果。
- 仅要求脚本回归时用 `python -B test_offline.py --base <payload>`。覆盖三档原包重建、拒绝覆盖、坏索引、非有限值、零法线、越界 UV、错误关节、错误权重与跨部件冲突。

## 决定输入路径

- BLEND 用工厂配置和禁用自动脚本的后台 Blender 读取。查 `blender.log` 是否有驱动失效。默认仅提取同时可见且允许渲染的网格，使用静置骨架和求值后的修改器。检查 `empty_after_modifiers`，尤其是遮罩、隐藏身体和替换服装。保留一套连续的身体与衣服，剔除控制器、舞台和重复皮肤。
- GLB、glTF、FBX 先检查单位、上下轴、正面、左右侧和静置姿势。VRM 先试 glTF 兼容导入，扩展材质和特殊骨架另行烘焙。OBJ 只能做网格清点，先补绑定。MMD 等其他格式先经用户已有的可信工具转成 GLB 或 BLEND，再进入相同流程。不要仅改后缀。
- 无骨骼、骨骼残缺或四肢不符合人形时，先做贴合。在隔离 Blender 工程导入参考 GLB，只保留目标骨架用于对齐。按新人物肩胯、手肘、膝踝调姿，给网格绑定骨架，用相近表面转权重或自动权重起步，分区修腋下、指缝、裙摆和长发。检查肩、肘、髋、膝弯曲，清理零权重和相邻肢体错误串权。导出新文件，原件不覆盖。非人形和其他角色需要独立方案。

## 逐模型设置

`settings.json` 所有字段可省略。只填实际存在的名字。Windows JSON 路径可使用正斜杠。示意文件如下。

```json
{
  "objects": ["Body", "Hair", "Jacket", "Earring"],
  "bones": {"Pelvis_CTRL": "Hips", "SpineTop": "Spine4"},
  "fold": {"HairRoot": "Head", "SkirtRoot": "Hips"},
  "rigid": {"Earring": "Head_JNT"},
  "textures": {"JacketMaterial": "C:/AvatarInput/jacket-basecolor.png"},
  "repeat": ["HairMaterial"],
  "triangles": [96000, 13500, 7600]
}
```

- `objects` 是精确网格对象名。主体共享一个骨架。`rigid` 将整个小配件绑到**源骨名**，只用于没有柔性变形的小件。先确认静置世界坐标正确。
- `bones` 将**源骨名**映射到**目标关节名**，决定静置定位点，每根目标骨只选一个锚点。自动识别标准名，以及部分 DEF、Mixamo、J_Bip 等变体。核对 `anchors`，特别留意控制骨、脊椎顺序、指节编号与左右。`fold` 将辅助骨归并到已定位的目标关节，保留原锚点。没有专门映射的子骨尝试归入最近已映射的父骨。检查 `folded`，未找到归属时停止。
- `review.py` 依据蒙皮重心列出最近三根骨和原继承关系，输出 `weights.review.json` 和 `settings.review.json`。躯干旁的手、垂到腰间的发梢、胸前吊带和过膝裙最易误判，按骨链和动作方向改草稿。贴图空项需要填绝对路径。确认后用新目录重试。主骨缺失时先改 `bones`。
- 脚本在米制 Y-up 空间用双肩、髋、颈估算方向和比例，再按四肢轴向近似校正静置姿势。HD 关节顺序取自已校验的 53 骨模板，中远景按同一顺序取前 23 骨，手指权重合并到相应手掌。每顶点保留四个最大影响再归一。不要将坐标再次旋转。手腕扭转、脚底高度、异常头身比需要实际复查。
- `textures` 用**材质名**指定已烘焙的基础色 RGBA 贴图。只自动读取简单颜色或 Principled BSDF 直连输入。独立透明度、程序节点、分层材质、眼睛和发片需要将颜色与遮罩合成，再按 UV 烘焙。检查 UV 活动层、贴图颜色空间、毛边和背面。`repeat` 仅列确认可重复采样的材质，支持每轴最多四格。UDIM、镜像平铺和复杂节点须先烘焙。不要对每顶点直接取余，跨接缝三角形会被拉花。
- 默认图集为 4096²，格间留边 4 像素。预览法线和高光仅用统一占位值。精修时按同一分区和 UV 烘焙两张 2048² 参数图，检查法线 Y 方向和通道语义，并重建整包。原项目 `live\tools\convert.py` 和 `NativeLab\launcher063\coords25.py` 只供理解通道与分区，含角色专用数据。
- `triangles` 是三档目标面数，实际结果受网格边界影响。过密先拆掉隐藏重复面、优化发片、降低目标面数。过稀时提高下两档预算。接缝拆点后仍需满足各档 1500–90000 顶点、1–120000 三角面、位置各分量在 ±2 米内、UV 在 0–1 内、权重和与 1 相差不超过 0.002。检查简化是否产生跨部件长三角形。

## 读懂输出和继续精修

`report.json` 记录三档尺寸、两个承载部件的面数、锚点和归并骨等信息。手脚消失时从 `role2_role3` 和权重入手。反向重叠的双面三角形可能被 Blender 合并，发片、睫毛或裙摆缺面时查朝向和原网格。新角色保留 313 的内部文件名和日志标识，以免破坏读取接口。临时法线、高光和静态预览无法反映游戏中材质与动作的最终效果。

人物精修需要按新拓扑重建。原版表情通道为 `JawOpen`、`BlinkL`、`BlinkR`、`LookRight`、`LookUp`、`LipWide`。先保存未简化源和逐档索引对应，再重新投射形变和眼部、嘴唇、发丝、肘部、裙摆遮罩。校验每档三角面顺序和位置摘要，防止顶点数恰好相同却误用旧表。新增形变须扩展读取和测试逻辑。模板只用于绑定与接口，不要混入旧角色的脸、材质或动画位移。
