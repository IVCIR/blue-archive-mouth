# Blue Archive Mouth

从《蔚蓝档案》的 SD 角色 GLB 中提取动画自带的嘴型时序，并从本地 Unity AssetBundle 导出角色材质实际引用的嘴型图集。可作为 Codex 技能使用，也可独立运行 Python 脚本。

| 输入 | 能获得的结果 |
| --- | --- |
| GLB | 分析报告，以及 GLB 保留的嘴型事件 |
| GLB + 对应版本的本地 AssetBundle | 补查原始动画事件，按材质引用导出图集，并为支持的 8×8 图集生成查看器配置 |

## 在 Codex 中使用

将仓库克隆到个人技能目录。以下命令适用于 PowerShell。

```powershell
$skillsDir = Join-Path $HOME '.agents/skills'
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
git clone https://github.com/IVCIR/blue-archive-mouth.git (Join-Path $skillsDir 'blue-archive-mouth')
```

附上 GLB 文件，在 Codex 中输入：

> 用 $blue-archive-mouth 提取这个 GLB 的嘴型图集和动作时序。

如果希望同时提取图集，请一并提供对应版本的本地 AssetBundle 目录。更多用法见 [技能说明](SKILL.md) 和 [Codex 技能文档](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)。

## 命令行用法

在仓库根目录运行。仅分析 GLB 使用 Python 标准库。

```bash
python scripts/extract_mouth.py path/to/character.glb --out out/glb-only
```

读取 AssetBundle 需要 UnityPy 和 Pillow。将 `--bundle-dir` 指向包含 `.bundle` 文件的目录。

```bash
python -m pip install -r requirements.txt
python scripts/extract_mouth.py path/to/character.glb --bundle-dir path/to/AssetBundles --out out/with-bundles
```

每次提取使用新的输出目录。模型中有多个角色或嘴部材质时，可用 `--character CH0339` 或 `--material CH0339_EyeMouth` 指定。若几个资源包的材质记录冲突，可用 `--material-bundle path/to/materials.bundle` 选定来源。

## 输出

| 文件 | 内容 |
| --- | --- |
| `mouth-analysis.json` | 匹配到的动作、原始事件、图集引用和未解析的依赖 |
| `textures/mouth-atlas-*.png` | 成功解析材质引用时导出的图集 |
| `mouth-events.json` | 图集已解析且符合 8×8 格式时生成的 BAAD 查看器配置 |

查看器事件由 `[动作内秒数, 图集格号, 是否水平翻转]` 表示。格号从 PNG 左上角按行从 0 起算，`null` 表示恢复默认嘴型。将 `mouth-events.json` 与 `textures/` 一同放在模型所在目录，可保留配置中的相对贴图路径。提取过程保留输入 GLB。

## 排查

- **能读时序，无法导出图集**。查看报告中的 CAB 和 PathID，确认本地资源包包含该贴图引用及其数据。
- **GLB 有动作，报告找不到嘴型事件**。动画骨骼轨道与嘴型事件彼此独立。检查 GLB 导出时是否保留了 BAAD 事件元数据，或提供对应版本的原始动画包。
- **语音与嘴型不同步**。工具读取动画本身的嘴型事件，语音逐音素口型属于另一类数据。

事件编码和贴图定位的细节见 [资产分析参考](references/asset-evidence.md)。欢迎通过 [GitHub Issues](https://github.com/IVCIR/blue-archive-mouth/issues) 反馈，可附上客户端版本、动作名称和报告中的相关条目。

## 许可证

本仓库的脚本和文档采用 [MIT License](LICENSE)。游戏模型、贴图、音频和从客户端提取的资源仍受各自权利约束。
