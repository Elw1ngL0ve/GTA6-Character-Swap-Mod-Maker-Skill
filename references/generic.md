# Lucia / Jason 单主控工程

适合从自备模型起步，做一个主角的整身替换。需要 Lucia 同伴、原生发束或完整换装时，使用[三档资产](models.md)与[配套运行时](native.md)流程。

## 按输入生成

在技能目录运行。仅生成预设需要 Python 3.11+。转模型先按需安装 `python -m pip install -r requirements.txt`。下列示例按实际目标选一条。输出使用原工程下未占用的路径，已有工程只更新需要的文件。

```powershell
# 没有模型时也能生成预设
python -B scripts/create.py lucia out/lucia-source

# 已有一张颜色图和一个完全绑定的 GLB
python -B scripts/create.py lucia out/lucia --model 'C:\Models\hero.glb' --texture 'C:\Models\color.png'

# BLEND、FBX、glTF、VRM、多网格或需要减面
$blender = 'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
python -B -X utf8 scripts/create.py jason out/jason --model 'C:\Models\hero.fbx' --blender "$blender" --faces 9000
```

- GLB 直读保持原网格和绑定。要求 glTF 2 二进制、一个内嵌缓冲、一个蒙皮网格、一个索引三角图元和一套逆绑定矩阵。需要 `POSITION / NORMAL / TEXCOORD_0 / JOINTS_0 / WEIGHTS_0`，每点最多四项。文件上限 32 MiB。若内嵌单张 UV0 主色且无需额外变换，可省略 `--texture`。外部色图也支持宽高加 RGBA8 的 `.tex`，每边最多 4096。
- Blender 模式按源尺寸生成单张 2048² 主色，最多 23 根主体骨，指节合到手掌。多套衣服或复杂材质先[清点并编辑设置](models.md)，再给 `create.py` 传 `--settings out/settings.json`。只用 `objects / bones / rigid / textures / repeat` 等通用项。`--bpy-python` 可替换 `--blender`。减面时需要 Node 和 meshoptimizer 0.25.0。`--faces` 为目标，实际容量由角色当前配装决定。
- `--sdk` 可指向含 `crates/viper` 和 `crates/viper-rt` 的兼容 VIper 源码根。默认使用 [Cargo.toml](../templates/viper/Cargo.toml) 中的依赖。分享生成工程前把本机绝对依赖换成可移植路径。

## 选择一个加载入口

`project.json` 给出目标和资产名。Lucia 为 `0x6B13B6B43F959856`，Jason 为 `0xFBF1DAE41545B75D`。两种入口共用 `mods/models/avatar_<target>.glb` 和同名 `.tex`。没有传模型时需自行加入这两项。Blender 导出的 `work/mapping.json` 记录当前关节、尺寸和面数。

**使用已有 Model Replacement**　取 `alternative/viper_model_replacement.toml` 的目标和资产规则合并到原配置。留意已有 `rules` 和记忆选择的优先级。其过场与回退行为由已安装插件决定。

**使用生成的源码插件**　进入生成工程的 `plugin` 目录执行下列命令。Cargo 从该目录加载 `.cargo/config.toml`，需要支持 `install_multi`、`is_live` 和 `texture_status` 的 SDK。

```powershell
# 缺少该编译目标时才需添加
rustup target add x86_64-pc-windows-msvc
cargo build --release
```

按对应 VIper 版本的加载方式配套 `target/x86_64-pc-windows-msvc/release/avatar_<target>.dll`、`mods/avatar_<target>.toml` 和两个模型文件。插件通过模型、实体地址、槽位、绘制处理器和骨架识别主控。切人、进入过场、卸载时恢复，`Delete` 恢复，`Insert` 重新应用。`AVATAR geometry installed` 后仍需等待纹理就绪。故障见[按症状定位](bugs.md)。
