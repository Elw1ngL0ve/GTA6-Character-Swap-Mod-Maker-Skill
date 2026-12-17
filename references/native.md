# Tifa Classic 怎样进入 Lucia 的原生绘制

本文是早期 Tifa 工程的设计记录。仓库的通用预设采用 SDK 接口，未内置这些专用改动。下述工程目录对应历史开发树，如持有源码包，可按文件名定位。适用于 `arm320` 角色代码。下文的“原生”指沿用 Lucia 的实体、骨架、蒙皮与游戏绘制流程。替换发生在运行时。游戏仍按 Lucia 处理控制、剧情和服装状态，模型包本身不会创建新角色，也不负责改变碰撞体。

## 定位工程

```powershell
$lab = $env:AVATAR_LAB_PARENT
$g = "$lab\NativeLab\launcher070\rpf289\native291"
$a = "$g\arm320"
$plugin = "$a\client\plugin\src"
$crates = "$a\client\viper-main\crates"
$mesh = "$crates\viper\src"
```

以下用文件名指向 `$mesh`，其余位置标明目录。需要追溯原方案时看 `$g\说明.md`、`$lab\NativeLab\launcher070\classic290\说明.md`。早期 RPF9 实验改过部分衣物、网格、配装和贴图库，但头部、主色、裁剪变体和共享资源没有全部解决。单个预览完整也可能在游戏里穿回原衣。维护 Classic 走下面的运行时路径，保留原归档。

## 1. 从源模型到整身包

- 原素材是用户提供的 FFVII Remake Tifa Rig。`$lab\live\tools\convert.py` 从 Blender 求值结果中取 `Tifa_rig` 的 `DEF-` 变形骨、静置位置和贴图，转换到米制 Y-up。`$lab\NativeLab\source.py` 记录早期身体与衣装分组。后续 Classic 将脸、眼、眉睫、头发、身体、衣裙、护臂、手套、长袜和靴子放入每档整身网格。早期导出器不能单独重现最终版。
- 三档 GLB 共用关节语义。高清包含 23 根主体骨和 30 根手指骨，中低档保留前 23 根，手指影响并到对应手掌。GLB 的每顶点四权重与运行时局部八权重是两个阶段。实际 Lucia 骨架还有更多骨骼。
- 游戏目录 `mods\models\Classic290.pack` 由 `$crates\viper-rt\src\classic_reader.rs` 读取。32 字节包头含 `CLASS290` 和六个小端 u32 长度。依序为 `Tifa00_0.glb`、`Tifa00_1.glb`、`Tifa00_2.glb`、`Tifa.tex`、`TifaN.tex`、`TifaS.tex`。磁盘贴图为小端宽高加 RGBA8，颜色 4096²，法线与高光参数各 2048²。读取器给纹理补 120 字节前缀，勿写入磁盘文件。
- `$plugin\lib.rs` 的 `mount / mesh / textures` 优先取整包，挂载失败时有散文件路径。`Tifa.png` 是配套资源，游戏取色看实际 `.tex`。改了散文件但有效包没变，画面可能完全不变。改包时连同固定段长、资源清单和依赖身份一起维护。长度相同也不能证明顶点顺序相同。

## 2. 启动器如何把插件带进游戏

参考记录针对游戏 1.0.2.1。安装器使用 VIper 将原游戏程序、`mods\tifa_native.dll` 与 `mods\tifa_native.toml` 链接成专用 `game_scarlett_master.tifa.viper`。保留原 EXE 和 RPF。`stage` 内的中间文件名、旧安装器的独立目录布局都可能不同。

| 入口 | 配套路径 | 查阅位置 |
| --- | --- | --- |
| VODKA 图形启动器 | 原入口 → `TifaBridge.exe` → 配套 `vodka.exe` → 专用镜像。此版核心 0.7.6，安装器可识别部分 0.7.x 环境 | `$a\Profile.cs`、`Install.cs`、`Bridge.cs`、`core` |
| LarpCity | 原 `series-s.cmd` 或 `series-x.cmd` → `bin\launch.ps1` → `bin\TifaBridge.exe` → `bin\larp-tifa.exe` → 专用镜像。按 BUILD 和原核心身份选 Windows NVIDIA 1.3.1 或 1.4-rc.1 | `$a\city-auto\setup` 中的 `Compatibility.cs`、`Profile.cs`、`Bridge.cs` 与 `$a\city\src13 / src14` |

- `lucia-restore.dll` 负责修复特定不完整穿着，见 `$a\Restore\src\wears.rs`。它与负责网格替换的 `tifa_native.dll` 分工不同。模组列表只出现恢复组件时，还要看实际启动镜像与插件日志。
- `viper.toml` 的 `[mod]` 使用 `enabled=true`、`quality=0`、`qa=true`、`publish=true`。`mods\tifa_native.toml` 管按键。`mods\models\trial.txt` 为 `1 1 2138219`，依次是请求序号、启用 Classic、完整配置值。`read_trial` 接受一次后停止轮询。这里的 `qa` 和 `publish` 分别参与配置读取与运行时绘制，随意关掉会断开加载流程。
- 桥接器给子进程设 `LARP_TIFA_QA_REFRESH=1`。核心与插件要支持相同的 `TIFA_PRIVATE_V1` 私有缓冲和 `TIFA_REFRESH_V1` 更新协议。改插件后要重新链接镜像、按新身份配套宿主和恢复组件、更新安装清单。不要仅替换 DLL 或把旧身份值抄进新版本。VODKA 端从 `core\crates\larp-gpu\src\pieces\qa_private.rs` 和 `larp-hle\src\modules\kernel.rs` 追踪。

## 3. 识别本人，等原生部件到齐

1. `$plugin\lib.rs` 注册会话回调，先预热高清模型与图集。找到玩家后可以先读包，真正替换要等 Lucia 实体存在。`$plugin\companion.rs::choose_lucia` 识别模型 `0x6B13_B6B4_3F95_9856`。主控是 Lucia 时用主控。Jason 主控时先复用仍有效的地址和槽位，否则只接受唯一存活候选，多个副本并存时等待。
2. `lucia_fit.rs::outfit_signature` 按当前绘制处理器和配装表计算签名，避免主线程与渲染表交换顺序导致误判。配装连续稳定、贴图就绪、骨架可读后再绑定。实时过场只跟踪同一已知实体或受控 Lucia，不按距离猜演员。首帧、独立剧情演员和预渲染视频没有覆盖保证。
3. `lucia_hd_ready` 和 `classic_lod.rs` 在当次配装里找一对可用的手、脚绘制组件。它们借给整身模型两套骨骼映射和材质入口。**组件序号随衣服改变**，用下表识别原生模板，同时核对流送记录、独立着色器组和主色槽。

| 原生模板 | HD 识别值（顶点数 / meshlet 字数 / 骨表长度） | 允许承载的关节 |
| --- | --- | --- |
| 脚部模板，`role 2` | `4103 / 6756 / 62` | 骨盆、部分脊柱、大腿、小腿、脚和趾 |
| 手部模板，`role 3` | `10440 / 19688 / 199` | 骨盆、脊柱、头颈、双臂、手指和大腿 |

4. HD 优先。只有 MID 时需同一组件的高清字典提供完整骨表，才可先用中景绘制。LOW 单独出现可以预取，不能直接完成首绑。`classic_stream.rs` 每轮最多临时持有四个缺失资源，约四秒后释放。`resolved` 为 HD/MID/LOW，`entries` 为 LOW/MID/HD。日志 `level` 代表游戏组件层级，`q` 代表实际选中的 Tifa 模型档，可能因回退而不同。

## 4. 把 Tifa 的面交给原生骨骼和材质

1. `native_mesh.rs::NativePedMeshSwap::install_multi_shared` 通过 `native_joint_ids` 找到 Lucia 骨 ID，`GlbToBind::fit` 用静置点求轴序、正负方向和平移。模型比例与初始姿势需在资产阶段解决。`map_to_palette` 再把骨 ID 转为该部件的局部骨表索引。整身关节序号、游戏骨 ID、局部索引不能混用。
2. `lucia_fit.rs::triangle_role` 取一个三角面三个顶点所有非零影响的并集。整面只能交给能覆盖全部关节的一个模板。跨小腿和手臂的面会被拒绝。按权重分面，不能按腰线切身体。共享关节允许腰胯连续，两边都要保留一致的绑定姿势。
3. `native_mesh.rs` 重排局部索引，生成引擎顶点流、切线和 meshlet。`large.rs` 支持扩展私有几何，原生模板顶点数用于识别模板。此版双部件扩展路径中，脚部上限为 45,000 点 / 60,000 面，手部为 65,535 点 / 90,000 面，编码后还有缓冲布局约束。
4. `private_draw.rs` 创建私有绘制副本，拒绝有共享冲突的材质。`hide_ped_components_keep` 备份并调整该实体的可见性，只留两个承载部件。`$plugin\braid.rs` 在允许时临时卸下已识别的原发、眉、睫，记录待恢复项。穿着变化可能被自动存档捕获，不应承诺绝无存档影响。
5. `drw_only.rs / drw_core.rs / pre_wardrobe.rs` 把私有绘制限定到已核对的角色、组件、原绘制和材质。低档绘制请求命中正确组合时同时返回对应几何和材质。核心证据为 `NATIVE_BOUND` 后出现 `GET_COMP published=2` 和 `STREAM bound`。若 `GET_COMP refused, reverting`，前面的绑定已被撤回。

## 5. 保持动作、切场景与退出

- 普通肢体动作随原骨架蒙皮。`flow26.rs` 把脸、发、衣摆与手臂的局部位移叠加到同一姿势，两个部件成对更新。布局匹配时 `pose` 只传位置流，否则走完整 `apply`。提交前核对角色、绘制版本与缓冲归属，提交后恢复暂存基形，防止位移逐帧累积。
- `face_live.rs / face_math.rs` 读取原生面部骨骼相对静置姿势的变化，映射到 Tifa 的下颌、嘴唇、眨眼、眼神和眉颊。`compact301.rs` 分开处理中低档。`contact.rs / curtain.rs / cloth304.rs` 近似身体接触、发束和裙摆。`arms.rs / arm_pose.rs` 处理静态修形、局部权重和姿势修正。详见[故障记录](bugs.md)。
- 切人、变装、过场和流送会使旧组件失效。`Closet::tick / reload / restore` 与 `lucia_drw::check_visible` 在身份或可见性变化时撤销旧发布、按条件恢复并有限重绑。`Delete` 请求恢复原外观，`Insert` 请求重新应用。人物消失时保留剧情有意隐藏的可能，禁止强制全局显示。
