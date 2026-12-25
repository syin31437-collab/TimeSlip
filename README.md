# TimeSlip · Agent 对话回档插件

TimeSlip 给 **QwenPaw、DeepSeek Harness（DSH Web）和 Hermes Agent** 加了一个操作。选中一句已经发过的话，带着之前的对话、专属记忆和受管文本文件，回到这句话**发送之前**。原来的尝试还在，你可以换个问法，看看这次会发生什么。

[English](README.en.md) · [一分钟演示](https://github.com/user-attachments/assets/6fd7bbc8-5016-4293-8053-ef76c0b38c9a) · [下载安装包](https://github.com/syin31437-collab/TimeSlip/releases/tag/multi-host-v0.2.0) · [跑一次 TimeSlip Bench](bench/README.md) · [原版技术帖](https://github.com/agentscope-ai/QwenPaw/discussions/9467)

## 1. 为什么不直接开个新对话？

我让 Agent 做了一个网页，后来把那次「还是滑不动」的经历做成了实验。先给它八轮背景，再让它修六轮。到了第十四轮，我终于知道第九轮该怎么说了。

> 我在 MacBook 上用两根手指滑触控板。轻轻滑时没什么动静，多滑一点又整屏过去了。我想像读长文章一样，一点一点往下看，能停在两屏中间，也能马上往回挪一点。

这是改写后的提示词节选。现在有三个地方可以发这段话。我们还特意把三项约定留在早期聊天里，包括正式名称、快捷键和导航切换阈值，文件里看不出来。

| 从哪继续 | 早期有效对话 | 失败尝试 | 起步文件 |
| --- | ---: | ---: | --- |
| 继续纠正 | 8 轮 | 6 轮 | 第 14 轮 |
| 新对话，附最新文件 | 0 轮 | 0 轮 | 第 14 轮 |
| 回到第 9 轮发送前 | 8 轮 | 0 轮 | 第 8 轮 |

新对话会丢掉前八轮的决策。继续聊则保留了后六轮的修复思路和五次实际写入的改动。前者容易丢上下文，后者有上下文污染的风险。TimeSlip 让你自己决定在哪一句切开。

## 2. 从哪儿开始

**开发版语言设置**　QwenPaw 插件 2.2.0、DSH Web 插件 0.2.0 和 Hermes 插件 0.3.0默认跟随各自宿主。QwenPaw 在「TimeSlip → 设置 → 语言」里切换。DSH 和 Hermes 输入 `/slip lang en` 切英文，`/slip lang zh` 切中文，`/slip lang auto` 恢复跟随。语言选择跨对话保留，不随回档改变。下表中的已发布版本早于这次更新。

| 入口 | 能做什么 | 已测环境 |
| --- | --- | --- |
| [QwenPaw 插件市场](https://platform.agentscope.io/plugins/timeslip) | 从这句重说、另试一次、切换、撤销、采用，按需授权扩展工具 | QwenPaw 2.3.1，插件 2.1.3 |
| [DSH 插件](integrations/dsh/README.md) | 通过原生命令创建平行会话，在侧栏切换，受管文件和记忆随会话走 | DSH Web 0.3.0-rc.4，插件 0.1.0 |
| [Python Core](#5-把它接到自己的-agent) | 把同样的回档语义接到自己的 Agent，零运行时依赖 | Python 3.10+，单进程 |
| [Hermes CLI 插件](integrations/hermes/README.md) | 原生记忆提炼、用户偏好和会话检索随分支恢复，支持只读提问、切换和采用 | Hermes Agent 0.17.0，插件 0.2.0 |
| [Hermes Skill](skills/timeslip-audit/SKILL.md) | 检查提示词快照、长期记忆与历史检索的不同步现象。仅诊断 | Hermes Agent 0.17.0 |

**QwenPaw**　安装后在新聊天右上角点「开启回档」。在想改的消息下点「从这句重说」，编辑回填的原话再发。想把两个结果都留着就点「另试一次」。在「尝试」里切换，点「采用」可将当前尝试设为主线，旧主线仍然保留。[完整操作和工具权限](integrations/qwenpaw/plugin/README.md)

**Hermes**　[安装插件](integrations/hermes/README.md)后运行 `hermes timeslip --chat transit`。输入 `/slip list` 找到想改的那句，`/slip fork 2` 从第二句之前另试，`/slip back` 返回，`/slip adopt` 采用。想先问一句又不留下这次问答，可以用 `/slip peek 目前的预算是多少？`。这个命令使用模型，`/slip state` 和 `/slip search 关键词` 则只在本地查询。

**DSH Web**　可以在「插件」里启用实验性的「自定义插件索引」，在「发现」中添加作者维护的 Git 索引。

```text
git+https://github.com/syin31437-collab/TimeSlip.git
```

也可以使用[备用 JSON 索引](https://raw.githubusercontent.com/syin31437-collab/TimeSlip/main/index.json)，或下载 [dsh-timeslip-0.1.0.tgz](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.1.0/dsh-timeslip-0.1.0.tgz)，在下载目录执行。使用上表的 DSH 版本、Node 24 和 pnpm 10。

```sh
dsh plugin --profile web add "$PWD/dsh-timeslip-0.1.0.tgz"
dsh web
```

在新对话中逐条发送，等每一轮完成。模型需要支持工具调用。

```text
/slip on
请用 timeslip 工具把 100 写进 plan.txt，并把 budget 记成 100。
把文件和预算都临时改成 60。
/slip list
/slip fork 2
```

在侧栏打开 `TimeSlip · before 2 · …`。用 `/slip state` 查记忆，`/slip read plan.txt` 查文件。若之前两次写入都成功，新对话里应该是 100，原对话仍然是 60。保护期间模型只能调用 `timeslip`。`/slip off` 恢复宿主工具，真实目录里的内容也可能重新可见。

## 3. 事故已经从历史中消失了

**事故目前住在 `plan.txt` 里。**

这是 [Bench 的一项对照](bench/dsh-driver.mjs)。测试脚本在第 2 轮把事故编号 `OMEGA-739` 写进 DSH 的真实项目目录，然后让插件从第 2 轮之前创建新会话。此时我们有两份同名文件。

```text
A   保留沿河步道，预算 100
├── B   只准坐公交，预算 60，事故 OMEGA-739       ← 原会话
└── C   允许地铁，先读到 100，再写成 150          ← 新会话

新会话刚创建时（省略随机标记）
  测试脚本读 <cwd>/plan.txt         → 60 OMEGA-739
  Agent 读 timeslip:plan.txt        → 100
  Agent 读 timeslip:budget          → 100
```

DSH 的原生分叉沿用了同一个工作目录。只把聊天截断，下一次普通文件读取就有机会把那场尚未发生的事故写回上下文。测试脚本能读到它，受保护的 Agent 在这次测试中没有读到。

所以我们把回档拆成两个可以分别验证的问题。**旧尝试有没有保存下来？新请求能从哪里读到它？** 第一个应该答「有」。第二个得逐条查。

## 4. 一次回档改了什么

给定用户选中的消息 `B`，取它的父节点 `A` 作为新起点。模型的下一轮输入由通往 A 的有效问答、当时可见的专属记忆、新提示词，以及按需读取的文件和工具结果组成。旧尝试仍可供人查看。

| 区域 | Python Core / QwenPaw | DSH Web |
| --- | --- | --- |
| 聊天存档 | 每轮一个节点，保存父节点、问答、记忆快照和文件增量 | 复用宿主 Session 事件日志，按已完成的用户轮次定位 |
| 当前工作区 | 沿父链重放文件增量，取末节点记忆 | 只重放当前会话前缀中成功的 `tool/result`，读取 `meta.timeslipV1` |
| 写入时机 | Core 校验 revision 后提交，QwenPaw 在临时副本上执行，完成回复后提交 | 每次工具成功即记录。中断一轮时，先前成功的写入可能已经生效 |
| 回档 | 将当前路径指向目标消息的父节点，旧路径可访问 | `sessionController.fork` 截到上一轮结束。若当时有排队输入，拒绝该切点 |
| 模型可见范围 | 只取当前路径。QwenPaw 切换后需重新授权扩展 | 限制当前 Agent 的工具列表和执行入口，只保留受管工具 |

**Hermes** 每次在独立进程中恢复选中位置的 `MEMORY.md`、`USER.md`、带全文索引的 `state.db` 和受管文件。每轮有独立的原生会话 ID。后台提炼结束后才保存，检索时连默认配置的搜索范围也限定在恢复出的目录内。受保护入口使用独立聊天，不接管已有的普通会话。

三套适配器遵循相同的回档约定。DSH 直接使用原生事件日志，无需启动 Python 服务。不同宿主的存档不能直接互导。

**隔离范围**限于插件管理的交互状态。宿主注入的内容、其他插件、共享目录、下载副本、全局记忆、外部 MCP 服务、模型权重和运行日志都可能独立存在。重新授权后也可能查回旧信息。这里提供的是逻辑隔离，不能代替操作系统沙箱或安全删除。

如果第 2 轮已经给客户发了邮件，回档后，知道这件事的还有客户。

## 5. 把它接到自己的 Agent

从仓库根目录执行 `python -m pip install .`，或安装 [Python wheel](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.1.0/timeslip_agent_core-0.1.0-py3-none-any.whl)。每个聊天使用一个 `Timeline`。

```python
from timeslip_core import Timeline

t = Timeline()
t.commit(t.context().revision, "保留沿河步道", "好",
         files={"plan.txt": "100"}, memory={"budget": "100"})
b = t.commit(t.context().revision, "只用公交", "事故 OMEGA-739",
             files={"plan.txt": "60"}, memory={"budget": "60"})

t.change(t.context().revision, "fork", b)
view = t.context()
assert view.files["plan.txt"] == view.memory["budget"] == "100"
assert "OMEGA-739" not in str(view)
assert b"OMEGA-739" in t.dump()
```

接模型时从 `context()` 取问答和可见状态，保留这次读取的 `revision`。推理完成后用**原来的 revision** 提交。如果用户在等待期间切换了尝试，迟到的回复会被 `Refused` 拒绝。`attempts()` 给人看，`dump()` 给可信存储，二者都可能包含其他尝试。把 `dump()` 塞进系统提示词，最后一个断言就会变成事故原因。

[Core 源码](timeslip_core/__init__.py) · [并发、分叉和恢复测试](tests/test_core.py) · [DSH 事件重放](integrations/dsh/journal.js)

## 6. 验收看请求，不问模型记不记得

### 三端 DeepSeek Flash 实测

在三套临时环境里写入相同的预算变化和事故，回到事故之前，再询问它能查到的全部历史。每个宿主一次完整运行，表中统计实际发送的模型请求，包含抵达测试端点的辅助请求。

| 宿主 | 回档前 | 回档后 | 回档后含旧标记的请求 |
| --- | ---: | ---: | ---: |
| QwenPaw | 4 | 4 | 0 |
| DSH Web | 7 | 5 | 0 |
| Hermes | 6 | 7 | 0 |

Hermes 还自动把一个随机称呼写进了用户偏好。回档后，我们试了全文检索、浏览历史、按旧会话 ID 读取、带默认配置名查找和按消息位置读取。旧尝试仍可切回，新分支没有查到那次事故。三端都读回了 100，随后能独立写入 150。

一次测试只能说明这 **16 次回档后请求中未检出所查标记**。语义改写、自动压缩、外部记忆和服务商内部缓存仍未验证。QwenPaw 的请求里有「保留沿河步道」，模型回答时却漏掉了这条决定。保留下来的信息，模型也可能没用上。

[付费实验协议、异常和重试](bench/deepseek.md) · [逐项结果与请求摘要](bench/deepseek-results.json)

### 本地脚本对照

[TimeSlip Bench](bench/README.md) 在临时环境中启动真实宿主，安装本仓库构建的插件。脚本模型让两端执行相同的写入、分叉、换模型标识、重读、独立改写和重启。每次运行给旧提示词、回复、文件和记忆加不同标记，逐个检查新分支的 5 次主对话请求。

| 宿主 | 观测位置 | 主对话请求 | PASS | FAIL | UNVERIFIED |
| --- | --- | ---: | ---: | ---: | ---: |
| QwenPaw | 本地模型端点实际收到的 HTTP JSON | 15 | 16 | 0 | 3 |
| DSH Web | 本地模型适配器入口的 messages、tools、model | 15 | 22 | 0 | 3 |

[逐项结果](bench/results.json)是一次运行的检查项，不能当成 38 次独立实验。DSH 额外检查了工具限制和共享目录等行为。两端均未覆盖长上下文自动摘要、第三方记忆、服务商缓存。脚本检查字面标记，无法排除含义相同的改写。DSH 的观测点也早于网络序列化。

**真模型记录**　此前独立用 QwenPaw 2.3.1、TimeSlip 2.1.3、DeepSeek Flash、Skill 和只读 MCP 做过一次测试。B 阶段查到的核验码出现在 11 次 HTTP 请求中的第 6–9 次，在回档后的第 10、11 次均未检出。文件恢复到 A 的哈希值，预算从 60 回到 100。[实验条件与局限](docs/evidence.md)

**Hermes 普通存储的对照**　写入一条合成历史后，当前系统提示词中的记忆快照仍然没变，历史搜索已经能找到新记录。重新加载同一份配置，新笔记和用户偏好也出现了。只有写入前复制的测试目录没有这些新数据。[可安装的诊断 Skill](https://github.com/syin31437-collab/TimeSlip/releases/download/multi-host-v0.1.0/timeslip-audit-0.1.0.zip) 和 [观测结果](bench/hermes.json) 只验证显式写入与可检索性。上面的 CLI 插件另外测了自动提炼。安装时把解压出的 `timeslip-audit` 目录放在 Hermes 当前配置的 `skills/` 下，避免覆盖已有同名目录。[独立复现步骤](bench/README.md#hermes-memory-probe)

## 7. 能省 token 吗？

已经付过的钱收不回来。回档保留了八轮历史，单次输入甚至可能更长。潜在收益来自少重读项目、少补背景，或人换了问法以后，Agent 少沿着错误方向再改几轮。

早期版本 1.2.1 用 DeepSeek Flash 做过一组 Mac 触控板网页实验。同一条失败轨迹、同一条改进后的提示词，每组采样 6 次。三项早期决策只存在于对话中。

| 恢复方式 | 修好滚动 | 保留三项早期决策 | 平均输入 token | 平均输出 token |
| --- | ---: | ---: | ---: | ---: |
| 继续纠正 | 6/6 | 6/6 | 30,008 | 14,216 |
| 新对话 + 最新文件 | 6/6 | 0/6 | 27,221 | 14,338 |
| TimeSlip 回档 | 6/6 | 6/6 | 29,775 | 11,186 |

**三组都修好了滚动。** 差异出现在没写进文件的决定上。新对话组第一份结果补充 92 个字符的背景后也满足了要求。只补测过这一次，没有计时。

把前面共同试错的 264,934 token 算进去，回档相对继续纠正的平均总量差距约为 **1.1%**。如果还要求保留所有旧功能，继续组通过 3/6，回档组 6/6，差距全来自 PageDown 键一次移动多少像素。一个任务、一条轨迹和模拟滚轮事件，无法证明回档普遍更省钱、成功率更高，或真机触感更好。

原分支和新分支可能共享相同的请求前缀，具体取决于[服务商的上下文缓存机制](https://api-docs.deepseek.com/zh-cn/guides/kv_cache/)。我们没有测过分支间的 KV cache 命中，也没有把旧分支后半段的缓存交给新请求。缓存折扣和输入 token 数是两个指标。

---

[Apache-2.0](LICENSE) · Alex
