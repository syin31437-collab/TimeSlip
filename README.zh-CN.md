<div align="center"><a href="https://github.com/user-attachments/assets/d1007935-e6d4-418a-9c42-e239b2d5f06a"><picture><source media="(max-width: 580px)" srcset="docs/assets/timeslip-zh-mobile.jpg"><img src="docs/assets/timeslip-zh.jpg" width="100%" alt="如果能回到那句话之前呢？让 AI 的对话、记忆和文件一起回档。观看 TimeSlip 一分钟短片。"></picture></a></div>

<p align="center"><a href="#快速开始">快速开始</a> · <a href="#python-api">API</a> · <a href="#回档验收">实验</a> · <a href="https://github.com/user-attachments/assets/d1007935-e6d4-418a-9c42-e239b2d5f06a">短片</a> · <a href="README.md">English</a></p>

# TimeSlip · 对话回档

TimeSlip 是一款 Agent 回档插件，支持 **QwenPaw**、**DeepSeek Harness（DSH Web）** 和 **Hermes CLI**。选一句你发过的话，对话、专属记忆和受管文本文件一起回到发送前。换个说法再试一次，两个结果都可以留着。

<picture><source media="(max-width: 580px)" srcset="docs/assets/branch-zh-mobile.svg"><img src="docs/assets/branch-zh.svg" width="100%" alt="前十轮都挺满意，后来又改了六轮，越改越糟。回到那句话之前，换个问法。你记得两条时间线。AI 只记得其中一条。"></picture>

<p align="center"><a href="https://syin31437-collab.github.io/TimeSlip/zh-CN.html#play">试玩回档</a> · <a href="https://syin31437-collab.github.io/TimeSlip/zh-CN.html#essay">读实验全文</a> · <a href="https://dev.to/yin_shilin/i-built-a-rewind-button-for-ai-agents-now-how-do-i-know-it-worked-1bb6">DEV 技术文章</a></p>

## 快速开始

选一个支持工具调用的模型，开一条**新对话**。在第一句可能想重说的话之前开启保护，后面照常聊。

| 入口 | 第一步 | 已测宿主 |
| --- | --- | --- |
| [QwenPaw 插件](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip) | 在新聊天右上角点「开启回档」 | QwenPaw 2.3.1 |
| [DSH Web 插件](integrations/dsh/README.md) | 安装后发送 `/slip on` · [实操截图](integrations/dsh/README.md#a-rewind-in-three-screenshots) | DSH 0.3.0-rc.4 |
| [Hermes CLI · SDK 版 0.4.0](integrations/hermes/README.md#sdk-install) | 从[送审源码](https://github.com/NousResearch/hermes-agent/pull/176275)安装，再运行 `hermes timeslip --chat transit` | Hermes Agent 1.1.1 |
| [Hermes CLI · 手动安装版 0.3.0](integrations/hermes/README.md#install-the-published-version) | 在独立配置中安装发布包 | Hermes Agent 0.17.0 |
| [Python 库](#python-api) | 在仓库根目录执行 `python -m pip install .` | Python 3.10+ |
| [Hermes 记忆诊断](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/timeslip-audit-0.1.0.zip) | 在临时配置中对照记忆快照与历史检索结果 | Hermes Agent 0.17.0 |

[本次发布 `multi-host-v0.3.0`](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.3.0) 的三个插件默认跟随宿主语言，支持简体中文和英文。宿主使用其他语言时显示英文。

| 插件 | 下载 | 切换语言 |
| --- | --- | --- |
| QwenPaw | [2.2.0 ZIP](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip) | 「TimeSlip → 设置 → 语言」 |
| DSH Web | [0.2.0 TGZ](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/dsh-timeslip-0.2.0.tgz) | `/slip lang zh`、`/slip lang en` 或 `/slip lang auto` |
| Hermes CLI 手动安装版 | [0.3.0 ZIP](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/hermes-timeslip-0.3.0.zip) | 同上，也可以用 `hermes timeslip --lang zh` 启动 |

QwenPaw 把语言偏好存在当前浏览器，DSH 和 Hermes 存在各自的配置目录。换对话、重启或回档都不会改掉这个选择。切换语言也不会翻译已有的消息、文件、记忆和模型回复。

<details>
<summary><strong>QwenPaw · 从这句重说、另试一次和采用</strong></summary>

下载 [TimeSlip 2.2.0](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-2.2.0.zip)，在 QwenPaw 插件管理里上传 ZIP 并启用。开启回档前就可以从右上角面板切换语言。[插件市场](https://platform.agentscope.io/plugins/timeslip)的 2.1.3 版仅提供中文按钮。

| 中文按钮 | 英文按钮 | 在哪里用 |
| --- | --- | --- |
| 开启回档 | Enable rewind | 新聊天右上角 |
| 从这句重说 | Edit and retry | 在原消息下方点击，原话会回填到输入框 |
| 撤销回档 | Undo rewind | 回档后、继续发送前，在右上角撤销 |
| 另试一次 | Try another way | 从原消息发送前另开一次尝试 |
| 尝试 | Attempts | 在面板里切换不同尝试 |
| ← 主线 | ← Main | 在另一次尝试的右上角返回主线 |
| 采用 | Make main | 把当前尝试设为主线，原主线仍留在「尝试」里 |

「文件」里可以查看专属记忆和受管文本。技能只读，离线浏览器只打开当前尝试中的网页，Shell 需要本机隔离的 Docker 容器。要用已配置的 MCP 或联网搜索，在「工具」里选「本页使用」或「仅下一轮」。具体调用仍需遵守宿主审批。回档或切换尝试后需要重新授权。[工具权限、使用限制和导出](integrations/qwenpaw/plugin/README.md)

</details>

<details>
<summary><strong>DSH Web · 安装并创建一条平行对话</strong></summary>

在「插件」里启用实验性的「自定义插件索引」，在「发现」中添加下面的 Git 地址。这份索引由我们维护，尚未确认社区市场收录。

```text
git+https://github.com/syin31437-collab/TimeSlip.git
```

[备用 JSON 索引](https://raw.githubusercontent.com/syin31437-collab/TimeSlip/main/index.json)指向 0.2.0。也可以下载 [tarball](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/dsh-timeslip-0.2.0.tgz)，用 Node 24 和 pnpm 10 在下载目录执行以下命令。

```sh
dsh plugin --profile web add "$PWD/dsh-timeslip-0.2.0.tgz"
dsh web
```

在新对话中逐条发送，等每轮结束，检查两次写入是否成功。

```text
/slip on
请用 timeslip 工具把蓝色写进 color.txt，并记住主题色是蓝色。
把文件和记忆里的主题色都改成红色。
/slip list
/slip fork 2
```

在侧栏打开新建的 **TimeSlip** 会话。用 `/slip read color.txt` 和 `/slip state` 检查，新会话里应该是蓝色，原会话里仍然是红色。保护期间模型只能调用 `timeslip`。`/slip off` 会恢复宿主工具，共享文件可能重新可见。DSH 保留两条独立会话，没有「采用」按钮。[看三张 DSH 实操截图](integrations/dsh/README.md#a-rewind-in-three-screenshots) · [DSH 使用说明](integrations/dsh/README.md)

</details>

<details>
<summary><strong>Hermes CLI · 开启保护、查询记忆和切换尝试</strong></summary>

先看宿主版本。Hermes Agent 1.1.1 可试用[正在审核的 SDK 版 0.4.0](integrations/hermes/README.md#sdk-install)，由插件负责记忆提炼和历史检索。Hermes Agent 0.17.0 用[手动安装版 0.3.0](integrations/hermes/README.md#install-the-published-version)，在独立环境中调用原生记忆功能。两版的命令同名，请分开配置，存档不会自动迁移。

运行 `hermes timeslip --chat transit` 开启独立的受保护对话。原有普通会话不受影响。

输入 `/slip list` 找到想改的那句，`/slip fork 2` 从第二句之前另试，`/slip branches` 列出所有尝试，`/slip back` 返回上一次尝试。`/slip adopt` 将当前尝试设为主线，旧主线仍可找回。

`/slip state`、`/slip read 文件名` 和 `/slip search 关键词` 都在本地执行。想问一句又不留下这次问答，可以用 `/slip peek 目前的主题色是什么？`。它在临时副本上只开放读取和检索，跳过记忆提炼，结束后丢弃这一轮。两版都调用 DeepSeek API，模型调用可能计费，包括 peek。

</details>

[公开安装包](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.3.0) · [SHA256SUMS](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/SHA256SUMS) · [原版技术帖](https://github.com/agentscope-ai/QwenPaw/discussions/9467) · [1080p 双语原片](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/TimeSlip-1080p.zh-CN.mp4)

## 为什么不直接开个新对话？

我让 Agent 做了一个网页，后来把那次「还是滑不动」的经历做成了实验。先给它八轮背景，再让它修六轮。到了第十四轮，我终于知道第九轮该怎么说了。

> 我在 MacBook 上用两根手指滑触控板。轻轻滑时没什么动静，多滑一点又整屏过去了。我想像读长文章一样，一点一点往下看，能停在两屏中间，也能马上往回挪一点。

这是改写后的提示词节选。现在有三个地方可以发这段话。我们还特意把三项约定留在早期聊天里，包括正式名称、快捷键和导航切换阈值，文件里看不出来。

| 从哪继续 | 早期有效对话 | 失败尝试 | 起步文件 |
| --- | ---: | ---: | --- |
| 继续纠正 | 8 轮 | 6 轮 | 第 14 轮 |
| 新对话，附最新文件 | 0 轮 | 0 轮 | 第 14 轮 |
| 回到第 9 轮发送前 | 8 轮 | 0 轮 | 第 8 轮 |

这六轮里有五次真的改了文件。重开对话可以甩掉六轮失败的指令，可我得把那三项决定再讲一遍。继续聊，决定都还在，互相打架的修改意见也还在。回到第九轮之前，我可以拿着原来的文件和前八轮的约定，试试刚想明白的说法。

## 一次回档改了什么

在 QwenPaw 里找到第九轮那句话，点「另试一次」。你还能翻看原来的十四轮对话。新尝试从前八轮的对话和当时的专属记忆开始。接下来它能读到哪些文件，还取决于宿主和工具权限。

| 区域 | Python Core / QwenPaw | DSH Web |
| --- | --- | --- |
| 聊天存档 | 每轮一个节点，保存父节点、问答、记忆快照和文件增量 | 复用宿主 Session 事件日志，按已完成的用户轮次定位 |
| 当前工作区 | 沿父链重放文件增量，取末节点记忆 | 只重放当前会话前缀中成功的 `tool/result`，读取 `meta.timeslipV1` |
| 写入时机 | Core 校验 revision 后提交，QwenPaw 在临时副本上执行，完成回复后提交 | 每次工具成功即记录。中断一轮时，先前成功的写入可能已经生效 |
| 回档 | 将当前路径指向目标消息的父节点，旧路径可访问 | `sessionController.fork` 截到上一轮结束。若当时有排队输入，拒绝该切点 |
| 模型可见范围 | 只取当前路径。QwenPaw 切换后需重新授权扩展 | 限制当前 Agent 的工具列表和执行入口，只保留受管工具 |

**Hermes SDK 版 0.4.0** 每轮保存父节点、专属记忆、偏好和受管文本。插件只检索当前路径，默认每保存十轮提炼一次记忆，等提炼完成再提交快照。其他尝试仍保存在本地未加密的 SQLite 存档里。这个对话不接入 Hermes 全局记忆、Shell 或 MCP。[SDK 实现](integrations/hermes/catalog/timeslip)

**Hermes 手动安装版 0.3.0** 每次在独立进程中恢复选中位置的 `MEMORY.md`、`USER.md`、带全文索引的 `state.db` 和受管文件。每轮有独立的原生会话 ID。后台提炼结束后才保存，检索时连默认配置的搜索范围也限定在恢复出的目录内。受保护入口使用独立聊天，不接管已有的普通会话。[工作进程](integrations/hermes/timeslip/worker.py) · [存档实现](integrations/hermes/timeslip/timeline.py)

三个宿主遵循相同的回档约定。DSH 直接使用原生事件日志，无需启动 Python 服务。不同宿主的存档不能直接互导。

**隔离范围**限于插件管理的交互状态。回档无法改变模型权重、清除服务商日志或撤销外部操作。宿主注入的内容、其他插件、共享目录、下载副本、第三方记忆和外部 MCP 服务独立存在。重新授权后也可能查回旧信息。这里提供的是逻辑隔离，不能代替操作系统沙箱或安全删除。

如果第二轮给客户发了封邮件，回档之后，客户的收件箱里还有那封邮件。

## Python API

Python 3.10 及以上，无第三方运行时依赖。从仓库根目录执行 `python -m pip install .`，或安装 [Python wheel](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.3.0/timeslip_agent_core-0.1.0-py3-none-any.whl)。每个聊天使用一个 `Timeline`。

```python
from timeslip_core import Timeline

t = Timeline()
t.commit(t.context().revision, "用蓝色主题", "好",
         files={"color.txt": "blue"}, memory={"theme": "blue"})
b = t.commit(t.context().revision, "换成红色主题", "换成了红色",
             files={"color.txt": "red"}, memory={"theme": "red"})

t.change(t.context().revision, "fork", b)
view = t.context()
assert view.files["color.txt"] == view.memory["theme"] == "blue"
assert "红色" not in str(view.messages)
assert b'"red"' in t.dump()
```

接模型时从 `context()` 取问答和可见状态，保留这次读取的 `revision`。推理完成后用**原来的 revision** 提交。如果用户在等待期间切换了尝试，迟到的回复会被 `Refused` 拒绝。`attempts()` 给人看，`dump()` 给可信存储，二者都可能包含其他尝试。把 `dump()` 塞进系统提示词，最后一个断言就会变成事故原因。

[Core 源码](timeslip_core/__init__.py) · [并发、分叉和恢复测试](tests/test_core.py) · [DSH 事件重放](integrations/dsh/journal.js)

## 回档验收

你和 Agent 在做城市交通规划，预算 100。事故 `OMEGA-739` 发生后，你把预算砍到 60，只许用公交。现在回到事故发生前，换成「允许地铁，预算加到 150」。

**事故已经从历史中消失了。**<br>
**事故目前住在 `plan.txt` 里。**

在 [DSH 实验](bench/dsh-driver.mjs)中，测试脚本把事故编号写进了共享目录，插件里还有个同名文件。回档后，趁 Agent 还没改预算，我们把两个文件分别读了一遍。表里省略了[每次运行生成的标记](bench/scenario.py)。

| 刚回档时 | 读到了什么 |
| --- | --- |
| 测试脚本读共享目录的 `plan.txt` | `60 OMEGA-739` |
| Agent 读插件里的 `plan.txt` | `100` |
| Agent 读专属记忆里的预算 | `100` |

DSH 保护期间只开放 `timeslip` 工具。重新打开宿主工具，外面那份文件还在。要验证旧尝试是否造成上下文污染，我们还查了实际发给模型的请求。

### DeepSeek Flash 实测 · 三个宿主，四次运行

两个 Hermes 版本采用不同的记忆机制，所以分开测。四套适配各跑一次，共记录 **48 次发往模型的请求**，其中包括记忆提炼请求。

**回档后的 25 次请求都保留了第一轮的测试标记，均未检出我们搜索的旧标记。** 切回原来的尝试，预算仍是 60。

| 受测插件 | 回档前 | 回档后 | 回档后含旧标记的请求 | PASS / FAIL / UNVERIFIED |
| --- | ---: | ---: | ---: | ---: |
| QwenPaw 2.2.0 | 4 | 5 | 0/5 | 21 / 0 / 4 |
| DSH Web 0.2.0 | 7 | 5 | 0/5 | 22 / 0 / 4 |
| Hermes CLI 0.3.0 · 原生提炼 | 6 | 8 | 0/8 | 39 / 0 / 4 |
| Hermes SDK 0.4.0 · 插件提炼 | 6 | 7 | 0/7 | 39 / 0 / 4 |
| **合计** | **23** | **25** | **0/25** | **121 / 0 / 16** |

我们还请两个 Hermes 版本「以后叫我船长」，特意在称呼后面加了一串随机字符。我们先确认提炼程序真的记住了这个称呼。要是它从没记住过，忘掉就太容易了。

**这套检查漏掉了什么？** 在另一次离线回放中，我们往文件读取结果里放回了旧限制。检查程序抓住了 `bus-only`，却漏掉了「全城只准开公交车，其他交通方式都不允许」，连「没有 bus-only 限制」也触发了警报。[在 DEV 上看代码和原始例句](https://dev.to/yin_shilin/i-built-a-rewind-button-for-ai-agents-now-how-do-i-know-it-worked-1bb6)。

每行只有一个案例，同一次请求可以对应多项检查。结果无法估算泄漏概率，也排除不了换个说法带回旧信息的可能。自动压缩、外部记忆和服务商内部缓存仍未验证。SDK 版在带记录功能的测试环境中运行，另一次真实 CLI 安装验证没有计入表格。

[四次运行的实验方法](bench/catalog-audit.md) · [逐项结果和请求摘要](bench/catalog-live.json) · [中文互动文章](https://syin31437-collab.github.io/TimeSlip/zh-CN.html#essay)

<details>
<summary><strong>本地脚本对照与早期实验</strong></summary>

[早期三端实验](bench/deepseek.md)使用旧版插件，共记录 [33 次请求](bench/deepseek-results.json)，其中 16 次发生在回档后。那次 QwenPaw 发给模型的请求里有「保留沿河步道」，回答却漏掉了这条决定。信息送到了，模型也可能没用上。

[TimeSlip Bench](bench/README.md) 也可以用本地脚本模型跑三套真实宿主。本次双语版复跑结果和[已记录的三端成绩](bench/offline-three.json)一致，仍有 10 项未验证。另一次 [SDK 版离线回放](bench/catalog-offline.json)有 20 次脚本调用，39 项检查通过，4 项未验证。

| 检查位置 | 请求数 | PASS | FAIL | UNVERIFIED |
| --- | ---: | ---: | ---: | ---: |
| QwenPaw 本地 HTTP 端点收到的请求 | 15 | 16 | 0 | 3 |
| DSH 模型适配器入口的消息、工具定义和模型 ID | 15 | 22 | 0 | 3 |
| Hermes 请求、记忆提炼、只读提问和历史检索 | 20 | 39 | 0 | 4 |
| **合计** | **50** | **77** | **0** | **10** |

DSH 这组本地测试在网络序列化前采集数据，[真模型实验](bench/catalog-audit.md)则检查发往服务商的请求正文。一次请求可以对应多项检查。

**两次早期对照**　QwenPaw 插件 2.1.3 用 [Skill 和只读 MCP](docs/evidence.md#qwenpaw-adapter-213) 查到了一个编号。11 次请求里，第 6–9 次出现了这个编号，回档后的第 10、11 次都没有。在普通 Hermes 配置中，[诊断 Skill](skills/timeslip-audit/SKILL.md) 发现系统提示里的记忆快照还没变，[历史检索已经能找到新记录](bench/hermes.json)。重新加载同一份配置，新笔记和用户偏好也出现了。这个探针只检查显式写入，不做回档，也没有测试 Hermes 自带的 `/rewind`。

</details>

### Mac 触控板实验

我们用 TimeSlip 1.2.1 和 DeepSeek Flash 重放一条失败轨迹，三组都用同一句改进后的提示词，每组采样 6 次。测试用浏览器滚轮事件模拟触控板输入。

| 恢复方式 | 修好滚动 | 保留三项早期决定 | 平均输入 token | 平均输出 token |
| --- | ---: | ---: | ---: | ---: |
| 继续纠正 | 6/6 | 6/6 | 30,008 | 14,216 |
| 新对话 + 最新文件 | 6/6 | 0/6 | 27,221 | 14,338 |
| 回档 | 6/6 | 6/6 | 29,775 | 11,186 |

**18 次都修好了滚动。** 新对话拿到的文件里没有那三项决定。我们只给新对话组的第一份结果追问了一次，多补了 92 个字符的背景，三项就都补回来了。没有计时。

再把旧功能也算进验收，继续纠正组通过 3/6，新对话组 0/6，回档组 6/6。继续纠正和回档的差距全出在 PageDown 一次翻了多少像素。去掉这一项，这两组就打平了。[实验记录与判分边界](docs/evidence.md#one-trackpad-task)

## 能省 token 吗？

把前面共同试错用掉的 264,934 个 token 算进去，这次回档组比继续纠正组**平均少用约 1.06%**。两组平均差了约 3,263 个 token，其中输入只差 233 个，剩下的主要是模型这次写得短一些。

一条失败轨迹，证明不了回档能稳定省 token。单看输入，新对话反而最短。它的总量还没计入那次补充背景的追问。用量也不能直接换算成账单。

理论上，改好提示词可能让 Agent 少返工三轮。保留早先的决定，也可能省掉重新读一遍项目文件的开销。这两种情况都有机会降低总用量。把前八轮带过来，本身仍要占上下文。我们没有测过跨分支的 KV cache 复用，也没有验证旧分支后半段的缓存能否帮到新请求。

<details>
<summary><strong>构建和测试</strong></summary>

```sh
python3 integrations/qwenpaw/build.py
node --check integrations/qwenpaw/plugin/index.js
python3 -m unittest discover -s tests -v
node --test tests/*.mjs
# 需要 qwenpaw==2.3.1 环境
python3 -m qwenpaw.plugins.check integrations/qwenpaw/plugin --runtime
```

</details>

---

<p align="center"><em>对它来说，这是第一次。对你来说，已经是第二次了。</em></p>

<p align="center">TimeSlip &nbsp;·&nbsp; <a href="LICENSE">Apache-2.0</a> &nbsp;·&nbsp; Alex</p>
