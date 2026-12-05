# 真实 QQ 环境验收：尚未执行

本清单不构成通过证明。只在明确授权的测试群执行；真实群号、Token、正文、下载 URL、截图和验收输出全部留在私有目录。禁止把它们提交到仓库。每次记录 OS、QQ、NapCat、Codex 和本程序版本、时间、通过/失败和覆盖限制。

准备工作（人工）：在测试群获得成员对索引及模型使用的同意；手工安装可信 QQ/NapCat 并登录；启用回环 HTTP 和令牌；创建只含合成技术讨论的群；填写授权白名单。测试脚本不得创建群、发言、上传附件或登录 QQ。

| 场景 | 操作步骤 | 预期与通过标准 | 失败排查 | 必须人工完成 |
| --- | --- | --- | --- | --- |
| A：单群 | 向导授权测试群；同步近期消息；CLI 有界历史分页；Codex 搜索特定术语并取上下文 | 与 QQ 客户端核对文本、时间、消息 ID 和引用 URI；重复同步不重复；报告页数/游标/停止原因，不声称全历史 | 检查令牌、群授权、NapCat 版本/缓存；重复页应停止；禁止猜测或递减游标 | 登录、授权、手工发布合成讨论、私下核对来源 |
| B：两群异同 | 两个群分别手工放入同术语、不同结论；授权两群同步；跨群及指定群搜索 | 跨群能显示两个来源，指定群不混淆结论；同消息 ID 不覆盖不同群记录；模型明确区分项目条件 | 对照 qq_sources 数量、导入白名单、group_id 与 source_id | 取得两个群授权并手工准备两套合成讨论 |
| C：后续纠正 | 先手工给错误方案，再发超过上下文窗口的无关讨论，最后用 QQ 回复功能纠正原消息；同步并让 Codex分析 | 原记录上下文能返回纠正的直接回复及 URI，模型不把早期错误当最终结论；截断必须说明；再测无回复关联的纠正，必要时扩大关键词/时间搜索 | 核对 reply_to、消息同步范围、20 条直接回复上限；未索引或无关联不能保证召回，记录失败而非隐去 | 人工发言、回复及核对模型实际行为 |
| D：群文件 | 手工上传仅含合成内容的 PDF、DOCX、ZIP、代码/配置；先索引文件名，再明确批准域名与正文下载；搜索正文 | 默认不下载；开启后正文可检索且带文件 ID/群号/时间/URI；表格与代码保留；扫描 PDF/畸形ZIP准确标记不可提取或部分提取 | 检查 HTTPS、CDN精确域名、证书、大小/解压限制与提取状态；不接受 HTTP/跳转就不要绕过；授权后可手工离线导入 | 上传合成附件、确认下载域名与隐私范围 |
| E：撤销 | 向导保留 A、撤销 B 并保存；在原 MCP 会话调用搜索、单条、上下文、来源、刷新 B；再停服务删除重建索引 | 下一次调用均不可访问 B，其他群仍可用；配置环境变量模式需重启；磁盘残留单独记录并按安全策略删除 | 核对运行参数是否 --profile、是否另一个旧 MCP 进程；已在运行的同步先停止；旧模型上下文不会撤回 | 用户决定撤销范围、停止进程、确认是否删除数据及备份 |
| F：故障 | 停 NapCat、设置错误令牌；用私有测试代理模拟不兼容响应；用批准测试域模拟过期/失败下载 | 无 traceback/Token/响应正文泄漏；非空失败状态、停止原因、部分统计准确；不能把接口失败当没有讨论或成功下载 | 对照安全错误类别、服务监听、版本、网络、域名；不要公开上传响应或Token | 控制测试服务、恢复配置、私下查看必要诊断 |

## Codex 与安装人工验收

使用干净 Windows 虚拟机快照：无 Python/Git，普通用户账户，安装 Codex 后仅操作图形向导。
完成安装→离线演示→接入→重启 Codex→六工具发现→中文搜索与纠正引用；确认从未手动编辑 TOML。
安装前保留含其他 MCP 的测试配置；模拟磁盘拒绝或同名冲突，确认原配置不受损。
重新安装相同版本测试修复，再安装下一候选版测试升级，核对索引和授权保留。
卸载默认保留数据且删除注册；另一次安装后明确删除数据，核对已知文件清理及其他配置保留。
在正常登录用户中测试 DPAPI 保存、重启后读取、其他账户不可解密；当前 Codex 沙箱无法替代此项。

Codex app-server 显式工具调用的本地证据见 VALIDATION.md；模型主动选择工具、市场安装和 onboardingSkill 触发仍需人工验收。

## 撤销后的残留与安全删除

按 SECURITY.md 的撤销/删除步骤：先阻止后续访问并停止在途请求，关闭数据库连接，删除整个专用索引及 WAL/SHM/journal，再仅导入仍获授权的数据。不会把 SQL DELETE 或卸载文件删除称为可靠物理擦除。确认外部备份、附件副本和模型历史的保留策略；SSD/备份应依赖加密与密钥生命周期控制。

## Compatibility evidence used for implementation

Reference source snapshot: NapNeko/NapCatQQ commit
`ba0a53dd372dbc4c4bfc83cf7132997459605210` (reviewed 2026-10-29).
These are source contracts, not results against a running QQ account:

- [History action](https://github.com/NapNeko/NapCatQQ/blob/ba0a53dd372dbc4c4bfc83cf7132997459605210/packages/napcat-onebot/action/go-cqhttp/GetGroupMsgHistory.ts):
  `message_seq` resolves a message ID; both ordering parameter spellings are supported.
- [Folder files](https://github.com/NapNeko/NapCatQQ/blob/ba0a53dd372dbc4c4bfc83cf7132997459605210/packages/napcat-onebot/action/go-cqhttp/GetGroupFilesByFolder.ts):
  explicit bounded `file_count`; no exposed cursor in the action response.
- [Root files](https://github.com/NapNeko/NapCatQQ/blob/ba0a53dd372dbc4c4bfc83cf7132997459605210/packages/napcat-onebot/action/go-cqhttp/GetGroupRootFiles.ts).
- [File URL](https://github.com/NapNeko/NapCatQQ/blob/ba0a53dd372dbc4c4bfc83cf7132997459605210/packages/napcat-onebot/action/file/GetGroupFileUrl.ts):
  current payload does not require `busid`; older variants do.
- [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
- [Portable plugin layout](https://developers.openai.com/plugins/build/plugins).

All contract test records are newly constructed synthetic fixtures, not recorded responses.
