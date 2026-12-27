# 魔法少女的魔女审判 GBA 移植

基于 Steam 简体中文版进行移植。不包含 NS 版新增内容。

<img src="output/packaging/final/product-mockup-v2.webp" width="100%">

<img src="docs/screenshots/title.png" width="49%"> <img src="docs/screenshots/adv04-not-evil.png" width="49%">

<img src="docs/screenshots/trial-sleep.png" width="49%"> <img src="docs/screenshots/trial-discussion.png" width="49%">

## 1.3.0

增强了 95 张 CG（含差分）和 57 张场景背景，修订了十余首乐曲，新增原装屏色彩补偿和三页操作说明。[查看花田、图书室等十组画面对比](docs/screenshots/backgrounds-1.3.0.png)

[下载最新版](https://github.com/chiyuki0325/manosaba-gba/releases/latest) · [ROM 选择与存档说明](docs/release.md)

通常下载 `manosaba.gba`。从 1.2.0 更新时请备份电池存档，继续使用同一种存档类型，通过游戏内「载入」读取。

## 操作

| 画面 | 操作 |
| --- | --- |
| 主菜单 | 选择第五项[「操作说明」](docs/screenshots/controls.png)，左右翻页，B 返回 |
| 普通对话 | A 或 B 补全／翻页／推进，L 回顾对话 |
| 故事／审判 | Select 魔女图鉴；Start 打开菜单 |
| 审判讨论 | A 或 B 补全／推进，上／左／右选择异议点 |
| 选项与异议气泡 | 上下选择，A 确认，B 返回（允许取消时） |
| 快进 | 故事、审判对话及讨论中长按 R 即时显示，每 0.8 秒前进一句 |
| 自动播放 | 故事、审判对话中，0.8 秒内按下并松开 R 两次；再次按 R、手动打开菜单或进入讨论时取消 |

自动播放时右上角显示单箭头，每 2.4 秒翻页或推进。同一句对话的第二页如果只有一行，只停留 1.2 秒。

**原装屏色彩补偿**默认关闭。从标题进入「选项」，或在剧情中按 Start 进入「设置」，选择第六项，按 ←、→ 或 A 切换。原装无背光屏可试开，模拟器和改屏机建议先用原色。

## 编译

```sh
make -C gba setup            # 配置 Butano
make -C gba music-tools      # 首次安装本地 mmutil
make -C gba release -j12     # 正式版：gba/manosaba-release.gba
make -C gba -j12             # 开发版：gba/manosaba.gba
make -C gba release SAVE_BACKEND=sram -j12  # SRAM兼容正式版：gba/manosaba-release-sram.gba
```

需要 Python 3、GNU Make、GNU patch、宿主 C/C++ 编译器与 Wonderful GBA Toolchain 或 devkitARM。

开发版可从标题「选项」或暂停「设置」中的第五项「debug入口」进入调试菜单。

仓库中包含转换好的一切资产，如果需要从原作提取资产，见[资产管线](docs/pipeline.md)。

## 使用的 AI

开发：GPT-6.1 Sol（共使用了 ~2200M tokens，订阅成本 ~175 元）

逆向：DeepSeek V4.1 Flash（成本 ~20 元）

扒谱：[MuScriptor](https://muscriptor.kyutai.org)

部分曲目由 GPT 6.3 Astra 重新扒谱/编曲，包括 Sar-gedy、EmA、AccUhEarts、yUki 和《愛の残滓》等。

## 版权声明

一切原作素材权利归 Acacia / Re,AER、CIRCLE LINE GAMES 等权利人所有，请支持正版游戏。

部分音乐基于网上的琴谱制作。来自 bilibili [wzd啊](https://space.bilibili.com/1489276507) 和 MuseScore [AlexChen233](https://musescore.com/user/33942334)。

## 维护文档

- [管线、准备资产与外部音乐输入](docs/pipeline.md)
- [架构、状态和存档](docs/architecture.md)
- [测试入口与精简审计](docs/testing.md)
- [已知问题与最近一次全量验证](docs/known-issues.md)
- [中文剧本格式](story/README.md) · [校字记录](story/typo-corrections.md)
