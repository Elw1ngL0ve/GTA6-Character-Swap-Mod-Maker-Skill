# 按症状定位

用当前启动入口的同一段日志，按实体、槽位和时间关联。切人或换装后从新绑定重新看。`AVATAR` 属于通用源码插件，`TIFA` 属于专用实现。使用备选 TOML 时看 Model Replacement 日志。

## 模型未出现

| 最后看到的事件 | 下一步处理 |
| --- | --- |
| 没有 `AVATAR ready` 或 `TIFA READY` | 先找启动器实际启动的核心、镜像、游戏目录和插件。只有恢复组件时，继续找角色插件和桥接器 |
| `AVATAR ready` 后无 `owner` | 对照 `project.json` 确认当前主控匹配，退出过场后才会绑定 |
| `AVATAR refused` 或 `stale or texture refused` | 按目标名配对 GLB、TEX。按日志处理蒙皮、部件容量或纹理拒绝。配装稳定后可用 Insert 重新应用 |
| `TIFA READY` 后无模型 | 查 `viper.toml`、`trial.txt`、`CLASSIC mount` 和 `SKIP invalid GLB`。包不匹配先对照 `assets.lengths` 与 `classic_reader.rs`，再查散文件、HD 点面数和角色专属表 |
| `ATLAS issue` | 按 `file / root / attempt` 区分挂载路径、格式、布局和队列暂拒。某通道成功后只处理其余通道 |
| 有资产无 `OWNER` | 查该场景是否有可识别的 Lucia。多个候选时等待明确身份 |
| `STREAM waiting for body pair` | 查原生手、脚是否同时存在，是否有同部件 HD 字典、两组可用材质。按[部件选择](native.md)处理 |
| `UNSUPPORTED joint mask`、`MISSING role`、`LARGE limit` | 按档位定位冲突面及源对象，处理跨部件串权或该部件的点面和 meshlet 预算 |
| `NATIVE_BOUND` 后有 `GET_COMP refused` | 这次发布已撤回。看 `armed / covered`、穿戴、原发显示策略、实体和绘制版本变化 |
| `GET_COMP published=2` 且 `STREAM bound` | 该时刻两部件已发布。再按后续场景、可见性、重绑和恢复事件定位，区分剧情隐藏和流送变化 |

## 模型出现但表现异常

| 现象 | 先找什么 | 对应处理 |
| --- | --- | --- |
| 改图没变化、脸有固定色块 | 实际挂载的包、`ATLAS` 通道、UV 分区 | 包与散件一起更新，三张图和查色 UV 同步换区，原 UV 留给切线和动画 |
| 胳膊扭细、袖子脱离 | 静置姿势、`ARM365` 两侧分区覆盖、`source` | 从对应肩肘腕区域取原生权重，袖片和 UV 缝复用同一结果 |
| 眨眼睫毛分离、讲话嘴角错位 | `FACE / LIPS / EYES / COMPACT` 和该档形变序号 | 核对源点到局部编号，眼睑带睫毛，上下唇与嘴角分别投射 |
| 原马尾、头饰或发圈露出 | `HAIR370` 独立槽、`HAIR372` 主控调色板、切装时的遮挡 | 查整个同属发组和各档缓存，原生求解保留，恢复时解除遮挡 |
| 发片不动 | `HAIR359` 的 `preskin → submitted → solved`，以及 `moving / stationary / age_ms / last_skip` | 对照插件实际应用、输入编号和成功提交。`suppressed` 只说明原发被遮挡，静止样本也可计入 `solved` |
| 后发穿肩臂、发圈跳动 | `HAIR366` 的 `arm_volumes / window_card_contacts / swept` | 用当前衣袖截面处理接触，按独立样本统一发圈和穿圈发束。导向已避开的接触不计入最后的发片统计 |
| 衣服缺前片、内衬或领口裂开 | `.wear` 的引用顺序、面序、颈口环 | 保留固定面预算，先简化外壳再生成同边界内衬，领口复制头模接缝 |
| 换装闪回原人或选装失败 | `LAYER_SWITCH` 的 `kept_body / kept_layer` | 要求同一实例、`q=0` 和贴图就绪。准备完两部件再一起替换 |
| 第一人称身体或手臂消失 | `VIEW362 hide_head` 与 `committed` | 只遮挡头部、头发和头饰，检查新图集是否仍用旧头部区域判断，身体和手臂保持可见 |
| 同伴远处破碎、拖影 | `LOD373` 的 `req / native_hd_mid_low / tifa_hd_mid_low`，`SKIN381 matrices` | 请求 2 仍可能取到 MID。按[同伴排查](companion.md)核对实际上传的骨骼数量、前后帧次序和两块模型的权重 |
| 乘车回原皮或周期性卡顿 | `player_vehicle / vehicle / camera_m / distance`，`SOURCE / RELOAD / STREAM / FAR386` | 分清源表缺失、姿势刷新、几何重建和等待资源。绘制计数全零时结合画面判断，不能单凭计数认定回原皮 |
| 动作停顿或更新后抖动 | `POSE` 中的采样、身份检查、变形、上传与重置耗时，`RIDE342` 的拒绝计数 | 只对变化的数据提交，布局允许时走姿势流。拒绝时保留已成功的历史 |

用户要求实机确认时，按改动只观察相关场景。例如镜头切换看身体和手臂是否保留，换装看头脸与发丝是否连续，远景看实际同伴的距离变化。离线数据能说明包结构和蒙皮映射，画面结论以实机观察为准。
