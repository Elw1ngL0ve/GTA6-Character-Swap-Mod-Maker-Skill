# 构建、安装和交付

从用户要的产物决定执行到哪一步。已有目标原位更新，共享兼容的工具、模型、构建缓存和着色器。只保留本次需要的差异文件。安装、启动、发布和站点编辑分别按用户的指示执行。

## 通用 VIper 插件

`scripts/create.py` 的输出按[通用工程说明](generic.md)编译。已安装兼容 Model Replacement 时也可单独用其 TOML。两种入口只启用一种。`avatar.py classic` 只产出资产，需按[原生接入](native.md)适配读取器、拓扑和角色数据后才能接入完整宿主。

## 已有完整角色源码时

以下命令在另备的角色源码根运行。Tifa 2.1.6 的 Windows x64 安装器同时支持 VODKA 0.8.1 和 0.9.0-rc.4。下列路径、构建标签和兼容矩阵以该工程为例。换宿主或新角色时先在原工程定义对应构建目标，使用自己的资产、插件、独立安装标识、更新源和卸载范围。

| 输入 | 工程怎么使用 |
| --- | --- |
| `toolchain.json`、`GTA_TOOLS`、`GTA_RUST`、`GTA_CARGO_HOME` | 复用 Python 3.12、blake3、Rust GNU 及同版 MSVC 标准库、LLVM-MinGW、锁定的 Cargo 依赖和 .NET Framework 4.8 的 C# 编译器 |
| `GTA_GAME` | 游戏根，链接阶段读取原版 `game_scarlett_master.exe`，打包阶段读取 `mods/models` 的有效模型、贴图和换装 |
| `GTA_ENGINE`、`GTA_VODKA_SHADERS` | 对应运行库和 RC 的 `shader-replace` 根。稳定版从工程共用文件和 `tifa/Installer/stable-shaders.txt` 取差异 |
| `config/tifa` | `viper.toml` 控制启用、质量、配置读取和运行时发布，`tifa_native.toml` 控制按键。该工程 `trial.txt` 使用 `1 1 2138219` |

按输入变化选步骤。插件、链接配置、原程序或发束编译数据改变时从链接所依赖的最早变化处开始。只改宿主代码时更新对应配套源码和核心，复用没变的插件与镜像。仅更换一件服装且读取格式、衣服编号、主体与运行时均未变化时，只更新该件及受影响的打包清单。安装器自身的构建依赖以脚本为准。

```powershell
# 在角色源码根逐行执行所需步骤。任何一步返回非零就停在该步，避免沿用旧产物
if (-not (Test-Path -LiteralPath 'out/tool/viper-patch.exe')) {
    python -B build.py tool
    if ($LASTEXITCODE) { throw 'build/tool.log' }
}
python -B build.py tifa-plugin
if ($LASTEXITCODE) { throw 'build/tifa-plugin.log' }
python -B -c "from pair import pair; pair('tifa')"
if ($LASTEXITCODE) { throw 'Tifa 配套镜像生成失败' }
python -B build.py tifa-restore tifa
if ($LASTEXITCODE) { throw '查看 build/tifa-restore.log 或 build/tifa.log' }
python -B package_local.py tifa
```

1. `build.py` 为角色生成静置导向和发片映射。插件与核心使用配套的 `TIFA_GUIDE348`、`TIFA_MAP348`，核心启用对应的发束求解和显示策略。插件输出 `out/tifa-plugin/tifa_native.dll`。
2. `pair('tifa')` 使用原程序、插件和配置生成 `out/tifa/game_scarlett_master.tifa.viper`。从本次镜像取 BLAKE3 和 PE `SizeOfImage`，准备 `build/paired/tifa` 下的核心与 Restore。安装清单另使用 SHA-256 和磁盘文件长度。保持所有身份匹配逻辑。不要编辑由硬链接组成的构建目录。修改其拥有源码后重新配套。
3. `tifa/core` 为共享基线。RC 合入 `optimized-current/layout.json` 的共享项和 `tifa/current`。恢复组件由 `tifa/Restore` 生成 `protagonist_swap.dll`，安装时映射为 `lucia-restore.dll`。它负责穿着恢复，角色网格仍由插件处理。
4. `package_local.py tifa` 为同一镜像从共享基线编译稳定版核心，保留稳定版与 RC 的着色器差异。收集插件、工具、恢复组件、配置、Classic、共用身体及 11 件衣服，生成 `out/tifa/TifaBridge.exe` 和 `out/tifa/TifaSetup.exe`。一套安装器根据原启动器和核心匹配运行时。
5. `package_local.py` 默认读游戏目录内的模型。若本次只要求打包离线改动，用构建侧的素材路径覆盖对应输入，其他文件仍取原素材。同步 `Installer/inputs.txt`、`Profile.cs`、`Compatibility.cs` 和打包时生成的清单。新宿主需要一起适配核心、着色器、运行库和选择逻辑。

## 安装、更新和恢复

- 定位用户实际使用的启动器。Tifa 的链路为原入口 → `TifaBridge.exe` → 匹配的 `vodka.exe` → 专用镜像。`Bridge.cs` 在游戏运行时设置 `LARP_TIFA_QA_REFRESH=1`，宿主与插件使用配套私有缓冲和刷新协议。保留原程序、归档与启动参数。
- 安装前识别占用中的游戏和启动器，避免写入仍被使用的文件。按 `Update.cs`、`Profile.cs` 和已有安装记录区分首次安装、已知旧版和修复。保持用户配置、其他 Mod、存档及可恢复原入口的数据。语言由安装界面和游戏内提示各自选择。卸载时只恢复本次管理且仍匹配的文件。
- 版本更新时同步插件 READY、核心构建标识、安装器和更新器版本、兼容迁移表、桥接器与成品清单。替换成功后清理本次产生的过期安装包、构建暂存和临时回滚副本。源码历史留在 Git，移除链接保留共享目标。

## 用户要求发布成品时

将技能仓库、角色工作树和公开成品仓库分开。技能仓库只提交通用脚本、预设、模板和说明。角色发布只提供允许分发的内容，排除游戏文件、专用游戏镜像、私人源码、用户原始素材、机器路径和日志。给新角色配置独立的更新项目，避免指向 Tifa。

Tifa 更新器按如下顺序识别发布物。以下名称只用于原 Tifa 成品仓库。

1. 以最终安装器生成 `GTA6-Tifa-Setup.exe` 的字节长度和小写 SHA-256。标签格式为 `vX.Y.Z-pc`。`Installer/Update.cs` 要求同名安装器唯一，大小大于 0 且小于 256 MiB。
2. 同版本附带 `GTA6-Tifa.json`。包含 `schema_version=1`、`platform=windows-x64`、`version`、`tag` 和 `setup`。其中 `setup.url` 为该标签下安装器的 GitHub 下载地址，`setup.size_bytes` 为字节数，`setup.sha256` 为 64 位小写十六进制。先确定安装器，再生成清单。更新器在公开发行信息不完整时读取清单。
3. 按用户指定发布范围同步对应 Release、主页、下载链接、按键、支持版本、升级和卸载方法。区分已构建、已安装、已观察到的游戏表现。以服务返回为准，上传成功后不重新下载。
