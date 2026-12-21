# 一套身体，多套服装

目标是换装时保留同一个头脸、表情、发型、骨架和当前动作。以 Tifa 2.1.6 为例，0 为 Classic，1–11 共用颈部以下的绑定身体。套装数量、材质空区和顶点限额取自本角色的工程。新人物按自己的资产重新划分。

## 先固定不能变的区域

1. 以定稿的高清网格和逆绑定矩阵为准，从头脸、眼、睫毛、耳饰和发片生成保留索引。Tifa 用 `wardrobe.bin` 保留原编号，其他可用位置交给身体和服装。保留颈口环的坐标、法线和权重，领口与颈带从这一圈向外取样。
2. 对齐替换身体的两侧髋关节、脊柱和膝部，按腰、臀、大腿截面连续过渡。Tifa 的髋腿取自提供的 Shining Spirit 网格，经典上身、膝和小腿沿用原素材。参照网格只用于实际需要的区域。按相同的裤口环焊接左右腿，贴身衣片、腰带和滚边沿身体实际截面生成。
3. 皮肤和贴身衣料可复用身体顶点，只保存可见引用、材质 UV 和微小偏移。离体的夹克、裙摆和饰品另存面片，按相邻身体表面插值权重。共用身体被遮住的部分不加入该套索引。留出开衩、领口和袖口能看到的内侧。
4. 裙摆先简化外层，再按相同边界生成内衬，翻转面序和法线，取较暗的布料区。西装从腰环和袖窿向外延伸，翻领、口袋、纽扣和领带沿衣面放样。裤线通过网格折痕表现，细条纹放在颜色图，织纹用法线，布料反光按材质分区。
5. 先固定脸、发、身体边缘和成对的裙摆，再分手脚部件给其他衣料分配简化预算。绑定时把[原生表面权重](animation.md)从身体传到匹配的衣袖和手套。各套使用相同的头部编号、颈缝和材质页。

## 在已有 Tifa 工程中生成

工作目录为另备的角色源码根。`tifa/outfits/` 包含这套生成器。需提供以下素材。通用工程和 Skill 下载包不含它们。

| 输入 | 放置与用途 |
| --- | --- |
| `Tifa_Rig.blend` | `build/looks/source/` 下，读取静置的 `Tifa_rig`、双臂及身体 |
| 身体及服饰纹理 | `build/looks/source/textures/`，BodyB 的 C、N、O 三张 PNG 和 BodyC 的 C、N、O 三张 TGA |
| 髋腿参照 | `build/looks/source/original_mesh/PC0002_09.gltf` 和同名 `.bin`。保留缓冲相对路径 |
| 已定稿 Classic | `$models` 目录内的 `Tifa00_0.glb` 提供绑定基准 |

复用工程的 bpy 4.5、NumPy、SciPy、Pillow 和 Node 环境。服装生成器使用 `toolchain/rig-py/node_modules/meshoptimizer` 的配套版本 0.23.0。`TIFA_BPY_PYTHON` 指向能导入 bpy 的解释器。

```powershell
# 已设置 $models 为实际 Classic 素材目录。仅当源模型变化或提取结果缺失时执行第一步
$env:TIFA_BPY_PYTHON = (Resolve-Path 'toolchain/rig-py/Scripts/python.exe').Path
& $env:TIFA_BPY_PYTHON -B -X utf8 tifa/outfits/extract.py
# 需要重建共用身体和换装时执行
python -B -X utf8 tifa/outfits/pack.py "$models"
```

| 改动 | 处理入口 | 需要同步的结果 |
| --- | --- | --- |
| 改体型、颈环或身体顺序 | `convert.py / fit.py / shining.py / neck.py` | `build/looks/models/TifaBase.glb` 和所有引用变化的 `.wear` |
| 改面料或排图 | `fabric.py` 和 `plugin/src/layers.rs::paint` | `TifaBase.tiles`，区块位置改变时同步相关服装 UV |
| 改版型或新增套装 | `wardrobe.py / tailoring.py / blender_sew.py / racer.py / pack.py` | 对应 `TifaNN.wear`。新增编号同时改 `looks.json`、`layers.rs::NAMES`、`locale.rs`、打包和升级清单 |

`pack.py` 默认生成整套文件。单件改动可复用 `layers()` 的公共输入，只调用目标编号的 `layer(...)`，留意 `layers()` 自身也会写公共输出。使用构建目录作为输出，只将此次需要的文件交给下游。换装素材部署到 `mods/models`，保留 Classic 主包。 [构建脚本](runtime.md)默认从 `GTA_GAME/mods/models` 取材，未要求安装时将打包输入指向本次构建结果，避免写入游戏目录。

## 格式与切换

- `TifaBase.glb` 为 53 关节身体。`TFTILE01` 图块复用三档共同的空白区。Tifa 的主色矩形为 `(3072,3072,1024,1024)` 和 `(1344,3600,1152,480)`，法线、高光坐标与宽高各减半。新图集按自己的占用区取位置。
- `TFWEAR01` 后跟五个小端 uint32，分别为套装号、素体点数、引用数 R、新增点数 V 和面数 F。每个引用 16 字节，含 uint16 点号、两个 float32 UV 和三个 int16 微米偏移。新增点 40 字节，含位置、法线、UV、四个 uint8 关节和四个量化权重。末尾三角形索引为 uint16，先排引用再排新增点。总大小为 `28 + 16R + 40V + 6F`。该读取器限制 `R+V ≤ 39164`、`F ≤ 52550`，另有分部件限制。
- `PageUp / PageDown` 首尾循环。`Closet::replace_outfit` 要求非过场、同一实体和骨架、配装稳定、高清网格 `q=0`、材质就绪。准备好新衣服两个部件，`outfit_pair.rs` 在同一绘制版本一起替换。保留原发遮挡和原版恢复数据。任一条件失效时保留旧装。`LAYER_SWITCH` 记录切换结果。
