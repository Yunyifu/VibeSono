# VibeSono 设计说明

写于 2026-12-07。起点是 Vibe-motion 工作区里已有的三个音频 skill（`procedural-audio`、`sfx-sources`、`audio-mixing`），以及两条成片（`ai-course-tonight`、`ai-course-translator`）里实际写的 `script/make_audio.py`。

## 1. 现状：实际怎么做的音乐

| 观察 | 证据 |
| --- | --- |
| `procedural-audio` 的核心是 Surge XT 与 sfizz 两个 VST3 插件，用 Pedalboard 改插件的二进制状态来加载音色。版本锁在 Surge 1.3.4、sfizz 1.2.3、Pedalboard 0.9.26。 | `scripts/audio_backend.py` |
| 用户的 Mac 上一个插件和采样库都没装，所以两条成片都是纯 numpy 合成，skill 的主体能力没派上用场。 | `~/Library/Audio/Plug-Ins/VST3` 不存在；`make_audio.py` 注释写着 "no plugins, samples or downloads" |
| 纯合成部分，skill 只提供 `noise_sweep` 和 `sub_drop` 两个函数，其余每条视频都要重写。 | 两份 `make_audio.py` 共 1332 行，各自重新实现了约 40 个音效、10 种乐器、DSP 小工具和 ffmpeg 混音链，大部分重复 |
| 最有价值的技巧没有沉淀进 skill，散落在视频脚本里：按配音字级时间拟合速度（`fit_beat`）、包袱前留半拍空、倒带停（tape stop）、「慌」字落在小节强拍上。 | `ai-course-translator/script/make_audio.py` 中的 `fit_beat`、`part_pitch` |
| 混音链复制粘贴。sidechain 有起音延迟，开口第一个字会被 BGM 盖住。用 `alimiter` 加 loudnorm 两遍控制 LRA。 | 两份 `cmd_mix` 几乎相同 |
| `audio-mixing` 只有一份通用清单，没有脚本，也没有可复用的参数。 | `SKILL.md` 16 行 |
| 不能听，只能靠 `check` 的逐拍响度和频谱图核对，但没有「这个点到底有没有落上」的检查。 | — |
| 跨智能体用不了：路径写死成 `.claude/skills/...`，`allowed-tools` 是 Claude 专用写法，Python 环境靠使用者手动配。 | `SKILL.md` frontmatter |
| 许可：这三个 skill 是付费购买的第三方内容，依赖的 Pedalboard 是 GPL-3.0，都不适合直接进开源项目。 | `Sound-Skills-完整版/先读我.txt` |

## 2. VibeSono 的对应改进

| 问题 | 做法 |
| --- | --- |
| 插件和采样库没装就用不了 | 只用 numpy 和 scipy：PolyBLEP 振荡器、Karplus–Strong 拨弦、FM 电钢、加法钢琴、模态马林巴和钟琴；混响用生成的脉冲响应做卷积；压缩器在控制率上运行；限幅器带前瞻，保证不过线 |
| 每条视频重写一遍 | 乐器库、58 个音效、8 种风格编曲、混音、验收全部做成可复用模块；每条视频只写一份 JSON 乐谱和一份音效表 |
| 对点技巧散落 | 乐谱的 `markers` 直接引用配音字（`s23:慌`）、帧或字幕条；每段自动拟合速度，让段尾落在小节线上；`end: cut/riser/tape-stop/final`、`start: hit/swell` 把常用手法做成参数 |
| 旋律和人声抢 | 旋律层在说话时自动压 8 dB（或改为只在停顿里出现，`melody: gaps`） |
| sidechain 吃掉第一个字 | 闪避曲线按已知的字级时间*提前* 0.2 秒开始下压；短于 0.6 秒的停顿保持压低，避免抽吸 |
| LRA 难控 | 母带迭代同时达到响度和真峰值目标；LRA 超标时启用基于 3 秒短时响度的增益骑乘，而不是快速压缩 |
| 无法确认点是否落上 | `check` 在每个同步点附近找频谱通量起音和电平跳变，误差在一帧以内才判 OK；另有静音段、单声道兼容、各段响度的检查，以及频谱和响度曲线图 |
| 音效响度不一致 | 每个音效统一归一到「最响 400 ms = −18 LUFS、峰值 ≤ −1 dBFS」；同一音效重复出现时自动轮换变体（换噪声种子，音高 ±3 %） |
| 跨智能体安装 | 遵循 Agent Skills 规范（`name`、`description`，路径一律相对 skill 目录）；`install.sh`/`install.ps1` 覆盖 Claude Code、Codex、WorkBuddy、CodeBuddy 和自定义目录；附 Codex 的 `agents/openai.yaml`、Claude 的插件和 marketplace 清单；`tools/package.py` 打出通用 zip |
| 环境难配 | 启动器检测不到 numpy/scipy 时自动建私有 venv |
| 许可 | 全部代码重新编写，MIT 许可；不包含付费包代码，也不依赖 GPL 库 |

## 3. 实测（2026-12-07，M1 Pro）

- 单元测试 23 个全部通过。BS.1770 参考正弦读数为 −20.0 LUFS，与 ffmpeg `ebur128` 的差小于 0.2 LU。
- `demo`（一分钟，7 种风格）渲染加混音加验收共 13 秒；所有段落强拍和打击点的起音误差都在 5 ms 以内。
- 用 `ai-course-translator` 的真实配音（98 秒、37 段）重新配乐：
  - 乐谱渲染 9 秒，混音 10 秒。
  - 成片 −15.06 LUFS、真峰值 −1.55 dBTP、LRA 3.22 LU（骑乘量 0.65）。
  - 说话时 BGM 比人声低 13.1 LU，停顿时低 10.2 LU。
  - 纯音乐文件上，「慌」字的切点和接入、第二章的打击点、「有的是」上的终止和弦，起音误差都在 ±1 ms 以内。

## 4. 已知限制与后续

- 合成音色比不上真实采样，适合讲解类视频的「背景床」，不适合做主角音乐。后续可以加一个可选的 SFZ 采样后端（自己实现，不依赖 GPL）。
- 风格目前只有 4/4 拍，也没有转调段落。
- 乐谱的 `energy` 只支持线性渐变，后续可以支持多点曲线。
- 不做 TTS，不下载素材。这两件分别交给配音 skill 和素材检索 skill。
