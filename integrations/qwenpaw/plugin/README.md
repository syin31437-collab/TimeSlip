# TimeSlip 2.2.0 · 回到那句话之前

## English quick start

Install the 2.2.0 ZIP in QwenPaw 2.3.1 and enable the plugin. Open a new chat, select a tool-capable model and choose **Enable rewind** before your first message. The plugin follows QwenPaw by default. Choose **Settings → Language** to switch to English or Simplified Chinese. Before protection starts, the language selector is on the opening panel. The choice is saved in this browser.

- **Edit and retry** rewinds to just before a message and puts your prompt back in the composer. **Undo rewind** takes you back before you continue.
- **Try another way** keeps both attempts. Open **Attempts** to switch or **Make main** to keep the selected one as your main chat. The former main stays available.
- **Files** lists managed UTF-8 text files and private memory. Download files separately. The shared workspace is not updated automatically.
- **Tools** controls MCP and web search. Page access lasts up to eight hours. Next-turn access lasts up to ten minutes. Rewinding, refreshing or switching attempts ends access. Browser and screenshot access can expose private content to your model. Review individual approvals carefully. Rewinding cannot undo external actions, network requests or downloads.
- Existing chats import text from up to 100 recent messages on first activation. Local archives persist across restarts. Export anything you need before clearing an archive or uninstalling.

## 中文

默认跟随 QwenPaw。可在「设置 → 语言」中切换简体中文或 English。未开启保护时直接打开右上角面板即可切换。偏好保存在当前浏览器，切换语言不会改动历史消息、文件或记忆。

在 QwenPaw 的原生聊天里换一种说法，保留之前做对的决定。你知道上次发生了什么，当前尝试的模型只接收沿途的对话、专属记忆和本轮可用的工具资料。

## 开始使用

1. 在配置好支持工具调用的模型的 QwenPaw 2.3.1 中，通过插件管理上传 TimeSlip-2.2.0.zip 并启用。无需解压、另开服务或在插件里填密钥。插件市场的旧版 2.1.3 尚无语言选项。旧实验启动器用户请使用独立的 QwenPaw 环境，两版的插件 ID 相同，无法直接迁移实验存档。
2. 打开新聊天，点右上角「开启回档」。看到绿色「主线」后，在原来的输入框里说「记住预算 100，把方案写进 方案.txt」。新聊天默认手动开启，可以在「设置」中为当前浏览器改成「默认开启」。
3. 接着说「预算改为 60，同时更新记忆和文件」。在这句话下点「从这句重说」，或在「回档」里找原话。打开「文件」核对预算恢复为 100，再把原话换成「预算增加到 150，保留先前约定」。
4. 想保留两个结果时点「另试一次」。从那句话发送前继续聊，点「← 主线」回去。用「尝试」切换，点「采用」将当前尝试整体设为主线，原主线仍保留。回档后也可以撤销。
5. 「文件」支持导入、查看和下载 UTF-8 文本，HTML 可生成离线预览。「设置 → 导出当前对话」导出当前路径的文字和专属记忆。文件需单独下载。「暂停保护」后可以继续用普通聊天，恢复时不会自动带入暂停期间的消息。

## 在主线和分支里用工具

**想用 MCP，在右上角点「工具 → 本页使用」即可。** 在同一页的同一次尝试里，后续追问和换模型都可以继续用，最长 8 小时。也可以选「仅下一轮」，请在 10 分钟内发送。刷新页面、换聊天、回档、切换尝试、采用、导入或暂停后请重新选择。没有开启时，模型拿不到这些扩展工具。

先在 QwenPaw 里启用需要的 MCP 服务并选好工具。发送一条消息后，可在「工具」里展开「上轮可用的扩展工具」，看上次实际提供给模型的工具名。对话中的「使用工具」可展开查看调用是否完成。宿主要求确认时，在聊天内检查名称和参数，再选「允许这一次」或「拒绝」。授权时长和单项操作审批是两件事。

| 能力 | 可使用的范围 |
| --- | --- |
| 文件和记忆 | 在当前尝试中读写、查找、编辑和记住内容。文件无需采用即可查看。不会自动写回共享项目目录。 |
| Skills | 读取当前工作区已为此渠道启用的技能说明和符合条件的文本资料。脚本可以作为资料阅读，不会直接在主机上运行。技能所需的其他工具和环境仍需具备。 |
| 浏览器和页面操作 | 通过临时 Chromium 查看当前尝试的本地 HTML 和相对路径资源，支持点击、滚动、按键与检测页面错误。每次重建页面，不使用已有登录会话，外链资源可能无法呈现。需要本机有 Chrome 或 Playwright Chromium。 |
| Shell | 使用本地 Docker，在无网络、无主机目录挂载的一次性 Linux 容器中运行。需要已启动的 Docker 和本地 python:3.13-alpine 或兼容的 Node 20+ 镜像。不会自动下载镜像。每条命令最长 12 秒，只有成功且通过校验的文本改动才会进入本轮结果。 |
| 公开网页 | 按环境提供公开文本网址读取，不带浏览器登录信息。真实请求会访问外站。联网搜索随 MCP 扩展授权使用。 |
| MCP 与设备 | 使用当前工作区通过 QwenPaw 开放的 MCP 工具及原生审批。宿主浏览器和屏幕截图另需勾选，会接触真实浏览器、设备或账户，结果可能送给所选模型。没有开放任意桌面控制和主机终端。 |

## 回档的边界

- 回档恢复插件内的有效问答、专属记忆和文本文件。外部服务、真实设备、网络请求、下载副本和工具造成的现实改动不随回档撤销。重新授权后，外部服务可能再次返回旧信息。请勿将私密内容交给不信任的服务。停止或超时后先核对外部操作再重试。
- 保护期间，普通聊天记录只保留回执，标题服务可能处理回执。当前问答、专属记忆、文件名、可用技能简介和本轮实际工具结果会按需交给所选模型。插件不主动把全局记忆、其他尝试或过去工具的原始返回值塞入新请求。若工具结果已被写入当前路径的答复、文件或记忆，它会按该路径保留。
- 扩展使用临时工具会话，正常结束时由控制台删除临时会话及其记录。强制关闭页面、断网或中断清理时，宿主可能保留工具记录。QwenPaw 和外部系统可能保留运行日志等记录。模型列表中若出现「TimeSlip 工具通道」，请保持选择普通的对话模型。
- 已有聊天首次开启时最多带入最近 100 条普通文字消息，不能恢复开启前的节点。保护模式使用文字输入和专属文本文件，不接管原生附件。过长的历史可能超过模型上限。
- 存档位于本地插件存储，按聊天分开，跨重启保留，不承诺加密。每个聊天最多 32 MiB，每次尝试最多 128 个文本文件、单文件 1 MiB、总计 4 MiB。请先导出需要的内容，再清理存档、删除聊天或卸载插件。若入口消失，先检查插件是否启用，再继续发送。
- 验证环境为 macOS 和原生 QwenPaw 2.3.1 控制台，SDK 1.2.0。其他系统与宿主版本未验收。
