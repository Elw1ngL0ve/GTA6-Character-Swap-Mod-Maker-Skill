# 旧模板构建 · 自备角色的 V31.3.1 离线工具

这条路线需要另备匹配的源码树和构建工具。仅在使用本技能 `scripts/` 制作新模型时阅读。此模板为 VODKA 0.7.5 独立版。维护现有 Tifa 或定位双端启动故障见[实际运行路径](native.md)和[故障记录](bugs.md)。新角色的模型、骨骼和贴图处理见[模型与绑定](models.md)。

## 工具的交付边界

```powershell
$lab = $env:AVATAR_LAB
$g = "$lab\launcher070\rpf289\native291"
$base = "$g\ship313\maintenance\payload"
$tools = (Resolve-Path ./scripts).Path
```

- `avatar.py prepare` 生成 `Models`、`Wardrobe` 和 `report.json`。`scripts/native.py::stage` 对 `native_mesh.rs`、`classic_reader.rs` 和 `lucia_fit.rs` 有固定源码摘要。`source version drift` 表示模板接口不匹配。保留旧模板，在工作副本中按新接口移植，不能直接把 `--base` 指向 `arm320` 或跳过摘要检查。
- `prepare --build` 还会运行 `build_guest.py` 的 Rust 包读取步骤并在 `build\tifa_native.dll` 输出插件。该程序没有链接游戏镜像、编译宿主或完成安装。已有 `prepare` 结果需要编译时，可用 `python -B "$tools\build_guest.py" "$job\v01" --base "$base"` 直接接续，避免重复转换。
- 输出沿用旧文件名和 `1 1 2138219` 读取约定。`native.py` 依据新包更新读取器的固定段长，并在副本中去掉旧肘部修正和 `flow26::Strands::new` 调用，保留原生骨骼蒙皮、身份与绘制保护。基础候选没有 Tifa 专用的动态表情、头发或衣摆，缺少 `FLOW` 日志符合预期。

## 要求可启动版本时

1. 先按目标选择宿主。旧独立版参考 `$base\Source\BUILD.md`、`Source\Installer\Setup.cs`、`$lab\launcher070\classic290\client.py` 的 `compile_mod / link`。新宿主参照 `$g\arm320\guest.py`、`host.py`、`city\build.py` 及对应的 `Profile.cs`、`Install.cs`。历史 Python 脚本常带固定路径、身份或顶层写入，按需提取构建逻辑。
2. 在隔离的构建目录使用匹配的参考游戏来源、启动器和授权素材。需修改的文件用独立实体副本，避免硬链接写穿。旧模板中将 `Wardrobe`、`Models`、`build\tifa_native.dll` 分别放入新副本的 `Source\Wardrobe`、`Files\Models`、`Files\Module\tifa_native.dll`。保留匹配的 `viper.toml` 和 `mods\tifa_native.toml`。
3. 由匹配的 VIper 工具用原程序、插件、配置生成新镜像。按目标版本生成真实镜像身份，含 BLAKE3、SHA-256、PE 时间戳和 `SizeOfImage`。文件长度与内存镜像大小不能互换。旧项目用 `$lab\launcher070\imageid.exe` 和 `$g\sync313\identity.json` 的字段结构。
4. 按镜像身份配套专用核心与 `lucia-restore.dll`。旧模板中定位 `$g\ship313\core.py`、`VODKA\crates\larp-ultrawide\src\patches.rs` 和 `Restore\src\lib.rs`。保留身份不匹配时退出、私有缓冲和成对刷新协议，使用对应版本的 shader-replace 和 LLVM-MinGW 运行库。
5. 仅构建旧独立安装器时，先生成 `Source\Installer\locked.txt` 的组件摘要，再编译 Bridge，随后在 `inputs.txt` 中更新 Bridge、资产、文件长度和生成结果，最后编译 Setup 与卸载入口。区分 `fixed / optional / initial / template / result`。较新原位安装器另有版本适配与迁移规则，不能只改旧清单。
6. 按用户指定目标交付。需要新角色独立安装时把显示名、父目录、数据和卸载范围与旧角色分开。已有入口维护按原入口进行。不要将不同角色、不同宿主的安装清单或回退规则混用。保护存档和缓存，不将归档或参考镜像打进对外包。

## 从旧模板移植到 arm320 的关键差异

- `classic_topology317` 和 `classic_tiles317` 假定 Classic 图集上半区分左右两块、下半区连续。通用图集若跨区，会被 `mesh` 拒绝或出现错色。为新角色设计与其对应的 UV 布局与三图采样方案，把专属布局判断与普通 UV 有效性检查分开。
- `restore319`、`apply319`、`arm_pose.rs`、`face_live.rs`、`flow26.rs` 及 `restore*.bin / arm*.bin / palette.bin / skin*.bin / lip*.bin / hem304.bin` 对应特定拓扑、材质区或体型。逐档重建索引与权重。首次只做基础蒙皮时隔离这些专属调用，保留双部件、材质和归属限制。
- 复用读取格式与骨骼语义，按实际角色生成包长、配套镜像和宿主。授权范围只包含离线候选时不安装。外发另需用户明确要求，并区分程序许可与素材授权。

## 仅在用户要求验证时选用

| 用户要确认的内容 | 对应入口与证明范围 |
| --- | --- |
| 转换后的三档资产 | `python -B "$tools\avatar.py" verify "$job\v01\Models"` 只反映旧模板的文件、权重和包结构 |
| 旧模板读取器 | `build_guest.py <preview> --reader-only` 只测 Rust 读取器。`--build` 已包含这一步 |
| 旧独立安装器 | `TifaSetup.exe --verify` 检查发行目录。`--check` 的三个位置参数依次为游戏来源、干净启动器、全新目标父目录。`--install` 是写入操作，仅在要求安装时使用 |
| 旧独立入口 | `TifaBridge.exe --check` 检查配套路径和文件。启动或游戏内动作验收另按用户要求处理 |
