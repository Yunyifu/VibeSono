<div align="center">

<img src="docs/assets/hero.svg" alt="VibeSono：给用代码做的视频配乐、配音效、混音" width="100%">

<h3>给「用代码做的视频」配乐、配音效、混音的 Agent Skill</h3>

写一份 JSON 乐谱，标出哪个字、哪一帧是重点。<br>
VibeSono 会自动调速让重拍落在这些点上，生成音效，按配音闪避混音，<br>
最后交一份可以逐项核对的响度和对点报告。

<p>
<img alt="version" src="https://img.shields.io/badge/version-0.2.0_preview-7C5CFF?style=flat-square">
<img alt="license" src="https://img.shields.io/badge/license-MIT-2DD4BF?style=flat-square">
<img alt="python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
<img alt="deps" src="https://img.shields.io/badge/deps-numpy_%2B_scipy-013243?style=flat-square&logo=numpy&logoColor=white">
<img alt="offline" src="https://img.shields.io/badge/offline-deterministic-FFD84D?style=flat-square">
</p>
<p>
<img alt="agents" src="https://img.shields.io/badge/Agent_Skills-Claude_Code_%C2%B7_Codex_%C2%B7_WorkBuddy_%C2%B7_CodeBuddy-B9A6FF?style=flat-square">
</p>

**简体中文** · [English](README.en.md) · [官方介绍](https://vibesono.com)

</div>

---

> **智能体听不见声音。** 所以 VibeSono 把每个音乐决定都变成可以**规划、渲染、测量**的东西：
> 同步点写在乐谱里，速度靠计算，响度靠测量，重拍有没有落上，报告里写着误差是几毫秒。

## ✨ 亮点

<table>
<tr>
<td width="33%" valign="top">

**🎯 按字对点**<br>
同步点可以写秒、帧（`f:375`）、配音段落（`s03`）、某个字（`s23:慌`）或字幕条（`cue:5`）。时间对齐到帧，和画面用同一套帧号。

</td>
<td width="33%" valign="top">

**🥁 自动调速**<br>
每段在风格允许的速度范围里挑整数小节，让下一个同步点正好落在强拍上。改了配音？重跑一遍，乐谱一个字都不用改。

</td>
<td width="33%" valign="top">

**🎹 8 种编曲风格**<br>
warm、lofi、bounce、uplift、hype、ambient、tension、rest。声部按 `energy` 逐层进入，旋律在人声下自动让位。

</td>
</tr>
<tr>
<td valign="top">

**🔊 58 个程序化音效**<br>
UI、转场、冲击、乐音、拟音五类。每个音效都知道自己的「对点时刻」：嗖声的峰值、上升音的顶点。响度统一归一。

</td>
<td valign="top">

**🎚️ 懂配音的混音**<br>
BGM 相对人声定位，在每句话开口**之前** 0.2 秒就压下去，不吃第一个字。母带同时满足响度、真峰值和 LRA。

</td>
<td valign="top">

**📏 自带验收**<br>
BS.1770 响度、LRA、真峰值、静音段、单声道兼容。对点检查在每个同步点找真实起音，误差在一帧以内才算 OK。

</td>
</tr>
</table>

**离线、可复现、零插件**：只依赖 numpy 和 scipy，不需要 DAW、VST、采样库或 API key。同一份乐谱每次渲染的结果逐位相同。

## 🎯 核心：让重点落在强拍上

<img src="docs/assets/tempo-fit.svg" alt="速度拟合：「慌」字从 112 BPM 下的半小节处，挪到 110.53 BPM 下第 29 小节的第一拍" width="100%">

乐谱里写一行 `"punch": "s23:慌"`，意思是「慌」这个字要砸在拍子上。

- 按 bounce 风格默认的 112 BPM，「慌」会落在第 28.37 小节，比强拍晚 0.8 秒，听起来就是没对上。
- VibeSono 在 bounce 允许的 100–124 BPM 里找整数小节，算出 **28 小节、110.53 BPM**。这样「慌」正好落在第 29 小节第一拍，也就是第 1824 帧。
- 第一段用 `riser` 推上去，在最后半拍 `cut` 留出空白；第二段从这一帧开始，用 `hit` 砸下去。

图里的配音时间来自一条真实讲解视频。最下面一行是 `vibesono plan` 的原样输出。

## 🎧 一分钟风格巡礼

<!-- 演示视频：在 GitHub 网页上编辑本文件，把 vibesono-demo.mp4 拖到这一行，GitHub 会生成可播放的视频链接。 -->

<img src="docs/assets/qa-demo.png" alt="vibesono demo 的验收图：波形、频谱、响度曲线和对点标记" width="100%">

`vibesono demo --png` 用 7 种风格各写 8 秒，每段都被调到整数小节，再配上音效、混音、验收。上图是这次渲染的实测数据：

| 积分响度 | 响度范围 | 真峰值 | 静音段 | 两个 `hit` 的起音误差 | 渲染 + 混音 + 验收 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **−15.01 LUFS** | **2.69 LU** | **−1.55 dBTP** | 无 | **−4.3 ms**（一帧 = 33 ms） | 16 秒（M1 Pro） |

## 🧭 工作流

<img src="docs/assets/workflow.svg" alt="工作流：对点、配乐、音效、混音、验收" width="100%">

```bash
vibesono plan  script/score.json                     # 先看调出来的速度、每个点落在哪一帧（不出音频）
vibesono score script/score.json -o public/audio/music/bgm.wav --stems out/stems
vibesono cues  script/cues.json  -o public/audio/sfx-stem.wav
vibesono mix   --voice public/audio/voice/voice.wav --music public/audio/music/bgm.wav \
               --sfx public/audio/sfx-stem.wav --voice-json public/audio/voice/voice.json \
               -o public/audio/mix.wav --report out/mix.json
vibesono check public/audio/music/bgm.wav --score script/score.json --all-markers --png out/qa.png
```

`vibesono` 是 `python3 <skill 目录>/scripts/vibesono.py` 的简写。平时不用自己敲，对智能体说一句就行（见[快速开始](#-快速开始)）。

## 📦 安装

```bash
git clone https://github.com/Yunyifu/VibeSono.git
cd VibeSono
./install.sh          # 自动识别本机装了哪些智能体，逐个装到用户目录
```

| 智能体 | 命令 | 装到 |
| --- | --- | --- |
| Claude Code | `./install.sh --agent claude` | `~/.claude/skills/vibesono` |
| Codex | `./install.sh --agent codex` | `~/.agents/skills/vibesono` |
| WorkBuddy | `./install.sh --agent workbuddy` | `~/.workbuddy/skills/vibesono` |
| CodeBuddy | `./install.sh --agent codebuddy` | `~/.codebuddy/skills/vibesono` |
| 其他支持 `SKILL.md` 的工具 | `./install.sh --dest <skills 目录>` | 你指定的目录 |

<details>
<summary><b>更多安装方式：项目级安装、Windows、Claude Code 插件、压缩包</b></summary>

```bash
./install.sh --agent all --project /path/to/repo   # 装进某个项目（.claude/skills、.agents/skills……）
./install.sh --link --agent claude                 # 用软链接代替复制，适合开发 VibeSono 本身
./install.sh --deps ...                            # 装完顺便准备 Python 依赖（运行 doctor）
./install.sh --dry-run ...                         # 只打印要做什么
./install.sh --uninstall ...                       # 卸载
```

- **Windows**（PowerShell）：`.\install.ps1 -Agent claude,codex`，参数同上：`-Project`、`-Dest`、`-Link`、`-Uninstall`、`-Deps`。WorkBuddy 在 Windows 上默认装到 `%APPDATA%\WorkBuddy\skills`。
- **Claude Code 插件**：仓库自带 `.claude-plugin/marketplace.json`，可以用 `/plugin marketplace add <owner>/VibeSono` 添加，再 `/plugin install vibesono@vibesono`。
- **压缩包**：`python3 tools/package.py` 生成 `dist/vibesono-<版本>.zip`，里面只有一个 `vibesono/` 文件夹，解压到任意 skills 目录即可，也可以在 WorkBuddy 或 Claude.ai 的技能管理里导入。
- **手动**：把 `skills/vibesono/` 整个复制到智能体的 skills 目录。

</details>

**Python 依赖**：首次运行时，如果当前 Python 没有 numpy 和 scipy，启动器会自己建一个私有虚拟环境（`~/.cache/vibesono/venv`）装好，不碰系统环境。也可以手动 `pip install -r skills/vibesono/requirements.txt`。matplotlib（画验收图）和 ffmpeg（读 mp3/m4a）是可选的。

```bash
python3 skills/vibesono/scripts/vibesono.py doctor         # 检查环境，并做一次合成自检
python3 skills/vibesono/scripts/vibesono.py demo --png     # 渲染上面那段一分钟风格巡礼
```

## 🚀 快速开始

**交给智能体。** 在视频项目里说：

> 用 vibesono 给这个视频配乐、配音效并混音，报一下响度和重点落在哪一帧。

它会按 `SKILL.md` 的流程走：从配音里挑同步点，写乐谱，先 `plan` 再渲染，写音效表，混音，验收，最后把实测数值报给你，比如「终止和弦落在『有的是』上，95.600 s，第 2868 帧」。

**自己写乐谱。** 最小的一份长这样：

```json
{
  "voice": "../public/audio/voice/voice.json",
  "fps": 30,
  "markers": {"punch": "s23:慌", "ch2": "s25", "last": "s37:有的是"},
  "sections": [
    {"style": "bounce",  "to": "punch", "energy": [0.45, 0.85], "end": ["riser", "cut"]},
    {"style": "ambient", "to": "ch2",   "energy": 0.45, "start": "hit"},
    {"style": "warm",    "to": "last",  "energy": [0.35, 0.8], "end": "final"}
  ]
}
```

```console
$ vibesono plan script/score.json
§1 bounce     0.000 (f0) ->  60.800 (f1824)  110.53 BPM (hint 112), 28 bars, fitted 112 beats, lands on a bar line
```

<details>
<summary><b>时间写法和段落参数速查</b></summary>

凡是要填时间的地方（`from`、`to`、`markers`、`hits[].at`、`cues[].at`）都可以写：

| 写法 | 含义 |
| --- | --- |
| `12.5`、`"12.5s"` | 秒 |
| `"f:375"`、`"375f"` | 第几帧（需要 `fps`） |
| `"s03"`、`"s03.end"`、`"s03.speech"` | 配音段落的开始 / 结束 / 第一个字 |
| `"s23:慌"`、`"s23:慌.end"` | s23 段里第一个包含「慌」的字（开始 / 结束） |
| `"cue:5"` | SRT 第 5 条字幕 |
| `"punch"` | `markers` 里起的名字（可以互相引用） |
| `{"marker": "punch", "offset": 0.5}` | 带偏移的对象写法 |

每段的开头和结尾：

| `start` | 效果 | `end` | 效果 |
| --- | --- | --- | --- |
| `hit` | 第一拍上底鼓 + 镲 + 和弦 | `ring` | 余音延到下一段（默认） |
| `swell` | 反向镲涌进来 | `cut` | 结尾前留半拍空白，给包袱让路 |
| `soft` | 一拍淡入 | `riser` | 最后 4 拍上升音 |
| | | `tape-stop` | 磁带停转 |
| | | `fade` | 最后一小节淡出 |
| | | `final` | 主和弦落在结束点上 |

完整字段见 [`references/score-format.md`](skills/vibesono/references/score-format.md)。

</details>

## 🎹 8 种风格

| 风格 | 听起来像 | BPM | 适合 |
| --- | --- | :---: | --- |
| ![warm](https://img.shields.io/badge/-warm-FFA94D?style=flat-square) | 温暖的电钢律动 | 96（84–108） | 讲解默认：教程、「原理是这样的」 |
| ![lofi](https://img.shields.io/badge/-lofi-A3E635?style=flat-square) | 摇摆节拍、爵士七九和弦、黑胶底噪 | 82（70–92） | 放松、个人向、工具和学习 |
| ![bounce](https://img.shields.io/badge/-bounce-F472B6?style=flat-square) | 拨弦、马林巴加响指 | 112（100–124） | 俏皮、搞笑、「你看这个」 |
| ![uplift](https://img.shields.io/badge/-uplift-2DD4BF?style=flat-square) | 明亮的钢琴琶音、拍手和铺底 | 110（96–124） | 科技和产品的乐观、成就、号召 |
| ![hype](https://img.shields.io/badge/-hype-FB7185?style=flat-square) | 四四拍底鼓、反拍贝斯、超锯齿和弦 | 126（118–132） | 成品展示、钩子蒙太奇 |
| ![ambient](https://img.shields.io/badge/-ambient-60A5FA?style=flat-square) | 慢铺底、钟声和空气声，没有鼓 | 70（50–90） | 沉思、揭秘之前、片尾 |
| ![tension](https://img.shields.io/badge/-tension-A78BFA?style=flat-square) | 脉冲贝斯、时钟滴答、暗色铺底 | 100（84–120） | 好奇、抛出问题，但不用警报声 |
| ![rest](https://img.shields.io/badge/-rest-64748B?style=flat-square) | 故意留白，只有打击点和余音 | — | 让一句话单独被听见 |

`energy` 决定有几层声部：0.3 左右只有铺底和键盘，适合密集讲解；0.5–0.65 加入轻鼓；0.7 以上是转场和蒙太奇；没有人声时可以推到 0.8–1.0。写成 `[0.3, 0.9]` 这样的渐变，一段之内编曲就会自己长起来。每段的边界都是强拍，所以章节之间换风格是安全的。详见 [`references/styles.md`](skills/vibesono/references/styles.md)。

## 🔊 58 个音效

| 类别 | 音效 |
| --- | --- |
| **UI**（21） | `click` `tap` `tick` `toggle` `pop` `pop_hi` `bubble` `blip` `type` `typing` `counter` `ding` `success` `error` `notify` `send` `coin` `cash` `shutter` `scan` `swap` |
| **转场**（14） | `whoosh` `whoosh_up` `whoosh_big` `whip` `swipe` `slide` `riser` `downer` `reverse_swell` `rewind` `glitch` `flash` `card` `page` |
| **冲击**（9） | `thud` `impact_soft` `impact` `boom` `stamp` `slam` `sub_drop` `shatter` `clank` |
| **乐音**（6） | `chime` `shimmer` `sparkle` `reveal` `tada` `fail` |
| **拟音**（8） | `scribble` `pencil` `paper` `clock` `power_up` `power_down` `plug` `rattle` |

所有音效都归一到同一响度（最响的 400 ms 为 −18 LUFS，峰值 ≤ −1 dBFS），所以 `gain_db` 对一声点击和一声嗖是同一个意思。音效表里的 `at` 是**对点时刻**：`whoosh` 在这一刻最响，`riser` 在这一刻到顶，VibeSono 会替你把文件往前挪。同一个音效重复出现时，会自动轮换几个变体，听起来不机械。

```json
{
  "voice": "../public/audio/voice/voice.json",
  "fps": 30,
  "defaults": {"gain_db": -10},
  "cues": [
    {"at": "f:0",     "sfx": "whoosh_up", "gain_db": -14},
    {"at": "s03",     "sfx": "pop"},
    {"at": "s07:人话", "sfx": "whoosh", "pan": -0.3},
    {"at": 20.0,      "sfx": "ding"}
  ]
}
```

画面事件怎么配音效，以及每个音效的情绪标签，见 [`references/sfx.md`](skills/vibesono/references/sfx.md)。默认偏轻快：`vibesono sfx list --mood light` 只列友好的那一类。

## 🎚️ 混音与验收

| 预设 | 积分响度 | 真峰值 | LRA 上限 | 用途 |
| --- | :---: | :---: | :---: | --- |
| `video`（默认） | −15 LUFS | −1.5 dBTP | 3.5 LU | 竖屏短视频、手机外放 |
| `streaming` | −14 LUFS | −1.0 dBTP | — | YouTube 等平台 |
| `podcast` | −16 LUFS | −1.5 dBTP | — | 播客、纯人声 |
| `broadcast` | −23 LUFS | −1.0 dBTP | — | EBU R128 广播 |

`vibesono mix` 做的事：

1. **人声链**：高通、去浑、提清晰度，再加一个 3:1 的压缩器。人声已经处理过的话用 `--no-chain` 跳过。
2. **给人声让出频段**：BGM 在 450 Hz 和 2.6 kHz 各挖一点。
3. **提前闪避**：按字级时间，BGM 在每句话开口前 0.2 秒开始下压，第一个字之前 50 ms 压到位。短于 0.6 秒的停顿保持压低，避免抽吸。
4. **母带**：增益加前瞻真峰值限幅，迭代到响度误差在 0.1 LU 以内。LRA 超标时，用基于 3 秒短时响度的慢速增益骑乘来收，而不是快速压缩。
5. **报告**：任何一项检查 FAIL，命令就以非零退出，智能体没法假装通过。

`vibesono check` 报告响度、LRA、真峰值和采样峰值、削波、直流偏移、左右相关和单声道折叠损失、静音段、各段响度，以及每个同步点的对点结果。加 `--png` 会画出上面那种波形、频谱和响度图。

**一条真实视频的实测。** 一条 98 秒、37 段配音的讲解视频，用 VibeSono 重新配乐：

| 成片响度 | 真峰值 | LRA | 说话时 BGM 比人声低 | 停顿时 BGM 比人声低 | 关键点起音误差 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| −15.06 LUFS | −1.55 dBTP | 3.22 LU | 13.1 LU | 10.2 LU | ±1 ms |

## 🎞️ 接入 Remotion

在乐谱和音效表里写上和合成（composition）一样的 `fps`，每个时间都会对齐到帧，和画面代码里 `Math.round(t * fps)` 算出来的是同一帧。主合成里只播放混好的成片：

```tsx
import {Audio, staticFile} from 'remotion';

<Audio src={staticFile('audio/mix.wav')} />
```

换了配音、调了语速，重跑 `score`、`cues`、`mix` 三条命令就行，没有任何地方写死秒数。音效也可以交给 Remotion 逐帧摆放，做法见 [`references/remotion.md`](skills/vibesono/references/remotion.md)。

## 🐍 Python API

JSON 乐谱表达不了的声音，可以直接用 CLI 背后的同一套函数：

```python
import sys; sys.path.insert(0, "skills/vibesono")   # 含 SKILL.md 的文件夹
import numpy as np
import vibesono as vs
from vibesono import dsp, instruments as ins, sfx, theory, loudness

buf = np.zeros((2, vs.n_of(4.0)), np.float32)        # 4 秒立体声，48 kHz
vs.place(buf, ins.kick(), 0.0, gain_db=-4)
for i, m in enumerate(theory.voice(theory.chord("vi7", theory.key("D major")))):
    vs.place(buf, ins.epiano(vs.audio.midi_hz(m), 2.0, 0.6), 0.5, gain_db=-12, pan=(i - 1.5) * 0.25)
w = sfx.make("whoosh")
vs.place(buf, w, 1.8 - sfx.anchor_offset("whoosh", w), gain_db=-10)   # 嗖声的峰值落在 1.8 s

out, meas = loudness.master(dsp.reverb(buf, decay=1.6, mix=0.2, tail=False), lufs=-16, true_peak=-1)
vs.write_wav("sketch.wav", out)
```

乐器有 PolyBLEP 振荡器、Karplus–Strong 拨弦、FM 电钢、加法钢琴、模态马林巴和钟琴等，还可以用 `@sfx.register` 注册自己的音效。见 [`references/python-api.md`](skills/vibesono/references/python-api.md)。

## 🗂️ 目录

```
skills/vibesono/            ← skill 本体，安装的就是这个文件夹
├── SKILL.md                  智能体入口：工作流和经验法则
├── scripts/vibesono.py       命令行启动器（自动准备依赖）
├── vibesono/                 Python 包：合成、乐器、音效、编曲、对点、混音、响度与验收
├── references/               按需加载的详细文档
├── examples/                 风格巡礼的乐谱和音效表
└── agents/openai.yaml        Codex 界面元数据
.claude-plugin/             Claude Code 插件和 marketplace 清单
install.sh · install.ps1    多智能体安装器
tools/package.py            校验 skill 并打 zip
tests/                      单元测试
docs/assets/                README 配图（由真实渲染数据生成）
```

## 🛠️ 开发

```bash
python3 -m unittest discover -s tests       # 26 个测试；装了 ffmpeg 时还会和 ffmpeg ebur128 对照响度
python3 tools/package.py --check            # 校验 SKILL.md 规范和四处版本号是否一致
./install.sh --link --agent claude --project <你的视频仓库>   # 改代码即时生效
```

规矩不多，但都很重要（详见 [`AGENTS.md`](AGENTS.md)）：

- 运行时只依赖 numpy 和 scipy；matplotlib 和 ffmpeg 可选，缺了也不能报错。不引入 GPL 等传染性许可的依赖。
- 确定性：不读时钟，不用未设种子的随机数，每个生成器都接收 `seed`。
- 改了声音之后跑 `vibesono demo --png`，看频谱图有没有空洞、低频是否消失、`cut` 和 `hit` 是否压在标记线上。

## 💎 Pro / 高级版

本仓库是免费版（MIT），8 种风格、58 个音效，功能完整，可以商用。

**VibeSono Pro** 是付费的单用户版，在免费版之上多 5 种风格、20 个音效，共 **13 种风格、78 个音效**：

- 新风格：`chiptune`（8-bit 芯片音乐）、`funk`（迪斯科放克）、`acoustic`（木吉他民谣）、`synthwave`（80 年代合成器浪潮）、`kawaii`（可爱系未来贝斯）。
- 新音效：解锁、AI 思考中、打勾、3-2-1 倒数、8-bit 跳跃和升级、唱片急刹、传送、竖琴刮奏、卡通弹簧、弹球、敲门、「咚哒-嚓」、军鼓滚奏、号角、滑哨、拉链、针式打印机、粉笔板书、掌声。
- 同一个 `vibesono/` skill 文件夹，装上后替换免费版；乐谱、音效表和命令都不变。渲染出的音频可以商用。

试听和购买：**[vibesono.com](https://vibesono.com)**

## 🧭 局限

- 合成音色比不上真实采样。VibeSono 适合做讲解类视频的背景床，不适合做主角音乐。
- 风格目前只有 4/4 拍，也没有转调段落；`energy` 只支持线性渐变。
- 不做配音（TTS），也不下载素材。这两件事交给配音 skill 和素材检索 skill。
- 它不能替你「听」。数值能证明响度达标、重拍落点准确，但好不好听，最后还得你自己听一遍。

## 📄 许可

[MIT](LICENSE)。所有代码都是为本项目编写的，不包含第三方代码、采样或预设。版本记录见 [CHANGELOG](CHANGELOG.md)。

VibeSono Pro 的附加内容不在本仓库里，也不适用 MIT 许可，见 [vibesono.com](https://vibesono.com)。
