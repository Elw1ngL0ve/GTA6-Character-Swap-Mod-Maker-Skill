# 通用工程与排障

## 两条独立入口

`scripts/create.py` 只写新工程，不自动安装。输入 `--sdk` 时应指向含 `crates/viper` 与 `crates/viper-rt` 的可信源码根目录。否则生成的 Cargo 清单使用开发时参考的 VIper 依赖版本。SDK 版本变化可能需要适配。

| 路径 | 用途 |
| --- | --- |
| `project.json` | 目标模型 ID、应保留的另一位角色、预期文件名 |
| `mods/models/avatar_<target>.glb`、`.tex` | 两种入口共用的网格和主色。`.tex` 前八字节是两个小端 u32 宽高，随后是 RGBA8 |
| `plugin/src/lib.rs`、`plugin/src/target.rs` | 通用逻辑和选中目标的源码，只跟踪主控。默认进入实时过场时恢复 |
| `mods/avatar_<target>.toml` | 源码插件的按键配置，Insert 重试，Delete 恢复 |
| `alternative/viper_model_replacement.toml` | 已安装兼容 Model Replacement 的用户可选用的独立配置。该插件的作用范围与回退行为由其版本决定 |
| `work/` | Blender 路线的清单、中间网格和日志。可能包含本机路径，不随成品发布 |

### 使用已安装的 Model Replacement

仅需对应的 GLB、TEX 和配置。已有配置时先保存原文件，合并 `[mod]` 中的目标与模型字段，避免重复节。旧的 `rules` 可能优先于 `from/to`，记忆规则也会干扰本次选择。预设只匹配 `lucia` 或 `jason`，关闭 `remember`。通用插件可能回退到其他绘制路径，不能将其画面直接当作 Classic 原生双部件的结果。

### 使用生成的 Rust 工程

在有 Rust 和兼容 VIper SDK 的环境中，从生成的 `plugin` 目录执行，Cargo 从当前目录读取 `.cargo/config.toml`。首次构建需要本地依赖或联网取得依赖。

```powershell
rustup target add x86_64-pc-windows-msvc
cargo build --release
```

产物预期为 `target/x86_64-pc-windows-msvc/release/avatar_lucia.dll` 或 `avatar_jason.dll`。以匹配版本的 VIper 模组加载方式配套 DLL、同名 TOML、`mods/models`。保留现有入口与其他模组。`--sdk` 使用本机绝对路径，分享前改为可移植依赖。

通用模板调用 `NativePedMeshSwap::install_multi`。它依赖目标主控当时的服装部件和原始容量，不包含 Classic 专用的扩容、同伴选择、脸部表情、头发与裙摆模拟。对同一角色只启用一种替换实现。重绑前先恢复，避免在共享部件上保留上一份贴图。若 SDK 缺少 `is_live` 或 `texture_status` 等接口，选择提供相应生命周期接口的兼容版本。

## 快速排障

| 症状 | 优先处理 |
| --- | --- |
| 没有 `AVATAR ready` | 核对是否使用源码插件、VIper 版本和入口。使用备选 TOML 时应看 Model Replacement 自己的日志 |
| 有 `ready` 没有 `owner` | 确认当前可控制的人物和目标相同，且未处于过场。切换后换回原外观符合主控预设设计 |
| `AVATAR refused` | 确认 `mods/models` 下文件名与 `target.rs` 一致，再看实际 `native_mesh` 报错。检查网格容量、蒙皮、纹理和骨架。减面后重试，不要取消身份保护 |
| 身体比例偏离、腕部扭转 | 当前路线保留源模型的静置点。先在 Blender 校正单位、静置姿势和关节中心，复查左右与源骨别名。静置对齐不保证动作自然 |
| 白模、色块错位 | 必须配套同一轮 GLB 和 TEX。直读路线需要单材质 UV0。多层材质先烘焙。Blender 路线只生成 2048² 主色 |
| `stale or texture refused` | 当前部件已失效或纹理被拒，插件停止对同一对象重试。待穿着稳定后用 Insert 请求重试 |
| 只想解决某个姿势穿模 | 将静态外形与单一动作分开，局部处理权重和接触。不要全局抬鞋、撑大手臂或改人物属性 |

## 自定义 Blender 设置

```json
{
  "objects": ["Body", "Hair", "Coat", "Pendant"],
  "bones": {"Pelvis_CTRL": "Hips", "Arm_L": "LeftUpperArm"},
  "fold": {"HairBase": "Head", "CoatRoot": "Hips"},
  "rigid": {"Pendant": "Chest"},
  "textures": {"CoatMaterial": "C:/Models/coat.png"},
  "repeat": []
}
```

所有名称都要换成模型里实际存在的值。通用目标名为 Hips、Spine1–4、Neck、Head，以及 Left/Right 加 Clavicle、UpperArm、Forearm、Hand、Thigh、Calf、Foot、Toe。`rigid` 右侧填源骨名。额外材质、遮罩和多 UV 需自行烘焙。
