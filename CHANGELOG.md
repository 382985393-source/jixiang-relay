## v0.9.0 · 2026-12-30 · 会话状态与双机切换 / Status snapshots and two computers

- 电脑按编号只读预览 Codex 会话状态，选择一台已配对设备共享，最长 15 分钟，可撤回。外部会话不支持接管或续写。
- 手机网页支持系统听写草稿，核对后手动发送。断线隐藏内容。通知按配对和结果版本核对，过期提醒回到列表。
- 安卓可临时配对两台电脑，按需查看另一台的待办数量。切换前核对编号并重新验证权限。修复最新一项已读时漏查较早未读结果的问题。
- Windows、手机网页及安卓中英文同步更新，需重新配对。沿用社区许可 1.0，源码可见。仅模拟验收，未验证真实会话、真机听写、跨网和锁屏送达。

- Preview a selected Codex session status on desktop. Share it with one paired device for up to 15 minutes and withdraw it at any time. Existing sessions cannot be taken over or continued here.
- Draft with the phone keyboard and send manually. Disconnects hide content. Alerts check the pairing and result revision. Stale alerts return to the list.
- Android supports two temporary pairings. View counts for the other computer on demand. Check its service code and revalidate access before switching. Older unread results remain discoverable when the newest result has been read.
- Update the bilingual Windows, web and Android clients together and pair again. Source available under Community License 1.0. Simulations only. Live sessions, physical dictation, remote networks and lock-screen delivery are unverified.

## v0.8.0 · 2026-12-29 · 手机审阅与项目 / Mobile review and projects

- 新增连接检查、服务编号、旧版提示。任务中心按需修复、等你决定、执行中与结果分组，重连后可继续翻看历史。
- 预览与写入绑定当前设备、提案和所选块。支持局部返工、保留其他选择、旧版对照、写入与撤销记录。显示实际检查范围。
- 电脑保存常用文件组，可选只读 Git 摘要。多文件计划确认与写入确认分开。Markdown 可预览有限的内嵌 PNG。
- 中英文 Windows 免安装包和 Android 预览版需配套更新。仍为源码可见的社区许可 1.0。真机跨网、系统后台送达与真实助手返工尚未验证。

- Added connection checks, service codes and version guidance. Tasks groups repairs, decisions, active work and results. Reconnect to review older records.
- Approval is bound to the device, proposal and selected blocks. Revise one block, retain selections, compare earlier versions and inspect checks, saves and undo times.
- Reuse file groups and optionally inspect Git on desktop. Approve multi-file plans separately from writes. Preview limited inline Markdown PNG images.
- Update both bilingual Windows portable and Android preview apps. Source available under Community License 1.0. Physical off-site access, system alert delivery and live assistant revision remain unverified.

## v0.6.2 · 2026-12-29 · 许可与署名 / License and attribution

- 即象随行采用社区许可 1.0，源码可见。原项目署名见「设置」及安卓「关于与许可」。
- 个人及企业内部使用、学习、修改和免费分享均免费。收费转售、收费捆绑、换皮销售及付费 SaaS 需另行书面商业授权。可选官方增值服务可收费。
- 修改版保留署名和许可，须标注非官方。旧版 v0.6.1 和更早版本仍按 MIT 授权，第三方条款不变。仅更新许可、署名及配套发布文件。
- Windows 免安装包与安卓预览 APK 请配套更新。真机与跨网送达未验。

- Jixiang Relay adopts the source-available Community License 1.0. See Settings and Android’s About & licenses for attribution.
- Personal use, internal business use, study, modification and free sharing are free. Paid resale, paid bundles, rebranding for sale and paid SaaS require a separate written commercial license. Optional official services may cost extra.
- Keep notices and credit, and mark modified versions unofficial. Releases through v0.6.1 retain MIT terms. Third-party terms are unchanged. Only licensing, attribution and related release files changed.
- Update the Windows portable app and Android preview APK together. Physical devices and cross-network delivery remain untested.

# 0.6.1 · 即象随行 / Jixiang Relay

## 中文

- 在电脑端清空历史、移除文件和配对前核对原选择。切换会话时等待内容加载。网页分开保存不同文件和对话的草稿，迟到的响应不会覆盖新输入。
- 断线后查询回执，作废未使用的提交凭据。撤销设备后及时释放排队中的独立任务。
- 修复粘贴 UTF-8 签名后不能撤销的问题。替换失败时清理本次临时文件。区分文件已写入、已还原和记录待重存，支持重新登记已有便笺。同名文件在检查结果和助手输入中带短编号。
- 安卓在多文件确认前读取所有文件版本，检测到失联时隐藏旧内容。同步时保留输入焦点和光标。直连拒绝请求时会先读完长度合规的请求体。旧窗口配对失败时保留仍有效的配对码。
- 本次为预发布版。请同步更新电脑和安卓客户端，刷新旧页面并重新配对。已用模拟助手和安卓模拟环境验收，真机、跨网连接及通知送达仍待验证。

## English

- Recheck the selection before clearing history, removing a file or pairing. Wait for a conversation to load before sending. Web drafts stay separate by file and thread. Late replies preserve newer input.
- Check lost receipts and invalidate unused submission reservations. Release independent work when a phone's queued tasks are revoked.
- Restore undo for pasted UTF-8 signatures. Clean up the temporary file after a failed replacement. Distinguish completed file changes from unsaved records. Recover an existing note without overwriting it. Include short IDs for duplicate names in inspection results and assistant input.
- Android reads all versions before confirming group submissions, hides stale content on detected disconnects and keeps the editor focused during background refresh. Direct mode reads bounded requests before returning an origin denial and preserves valid pairing codes when a stale dialog is rejected.
- For this prerelease, update desktop and Android together, refresh open tabs and pair again. Tests used simulated assistants and Android simulation. Physical devices, off-site connections and notification delivery still need verification.

# 0.6.0 · 即象随行 / Jixiang Relay

## 中文

- 单文件按所选消息续聊，发送前列出引用的问答。增加排队、补充下一轮、停止任务和执行前复核。
- 支持同名文件短编号、别名和按编号导出。格式整理保护 JSON 数值、Python 字符串和 Markdown 换行。
- 断线后按回执找回任务。电脑可单独重存结果、导出原稿和逐份处理部分写入。配对提示按实际配对码区分。
- 安卓新增双端同意的限时会话恢复与可选系统提醒。拒绝单项操作后重新核实授权。默认不保存配对。
- Windows、网页和 Android 同版。建议同时更新，重新配对。提醒可能延迟。实机和跨网送达仍待验证。

## English

- Follow the selected message and review included turns. Queue follow-ups, cancel work and recheck versions before execution.
- Distinguish duplicate names with stable IDs, aliases and labeled export folders. Preserve JSON literals, Python strings and Markdown hard breaks.
- Reconnect to the original request. Retry storage without repeating work and reconcile partial writes per file on desktop. Pairing status now tracks each code.
- Android adds optional, time-limited session recovery with approval on both devices and scheduled alerts. A denied action triggers a permission check. Saving sessions stays off by default.
- Update Windows, web and Android together and pair again. Alerts can be delayed. Physical devices and cross-network delivery still need verification.

# 0.4.0 · 即象随行 / Jixiang Relay

## 中文

- 增加 Android 8.0 及以上原生客户端，同一 APK 有中英文入口。相机扫码和本地图片识别均在设备内完成。
- 电脑按需生成两分钟单次直连码，支持可信局域网或已连接的私网。使用二维码内的电脑证书校验 TLS 连接。写入与 AI 分别授权。
- 在手机查看授权文件、派活、逐块核对改动、导出 ZIP、确认写入和撤销。前台重连后核对原任务，避免重复提交。
- 本地预览。已用 Android 11 模拟框架和本机隔离 TLS 验证双语流程。尚未实测实体手机安装、摄像头、跨网、浏览器推送到达或付费助手。安卓应用只在前台刷新。

## English

- Native Android 8.0+ client with two language launchers in one APK. Camera and image QR decoding run locally.
- A two-minute single-use code starts a direct connection over a trusted LAN or an existing private network. The phone verifies TLS with the desktop certificate in the QR. Saving and AI access require separate grants.
- Browse authorized files, submit tasks, review individual changes, export ZIPs, confirm saves and undo. Foreground reconnection checks the original submission without sending it again.
- Local preview. Both languages were tested in an Android 11 simulation with local TLS. Physical installation, camera capture, off-site reachability, push delivery and paid assistants remain unverified. The Android app refreshes in the foreground.

# 0.3.0 · 即象随行 / Jixiang Relay

## 中文

- 私网 HTTPS、已连接的 SSH 转发和本机试用分别提供配对入口。电脑可按需读取本机私网转发状态。扫码令牌只能使用一次。
- 断网后显示倒计时，可手动重连。回到前台补查任务，原请求不会自动重发。
- 通知中心按授权文件范围汇总最近 30 项。支持页面提醒和两端同意后启用的空消息后台推送，默认关闭。
- 本地预览。中英文已用隔离 HTTPS 和模拟推送验证。实体手机、跨网访问、浏览器推送服务实际送达和真实付费助手仍未验证。

## English

- Pair via private HTTPS, an existing SSH tunnel or local trial. Read local forwarding settings on demand. QR credentials are single-use.
- Reconnect with a visible countdown and manual retry. Returning to the foreground checks existing work without resubmitting it.
- Task alerts cover up to 30 recent results in scope. Optional page alerts and content-free Web Push require permission. Background push is off by default and requires both devices to opt in.
- Local preview tested in both languages using isolated HTTPS and simulated delivery. Physical phones, real cross-network access, external push delivery and paid assistants remain unverified.

# 0.2.0 · 即象随行 / Jixiang Relay

## 中文

- 中英文管理端和手机端共用同一任务库。Windows 包提供中文和英文启动入口。配对链接跟随电脑语言。
- 一次可对 2 至 6 个文件提交本机替换、整理、检查或一次 AI 请求。电脑可批量添加文件和新建便笺。
- 配对按文件授权，写入和 AI 权限分开。待确认列表跨文件汇总。提交后断线可核对原任务。
- 手机审阅操作保持可见。按块选择，核对全文，再下载 ZIP 或写回。写入和整组撤销都检查版本。部分恢复时提示逐个核对。
- 数据默认放在程序文件夹旁的 `JixiangRelayData`。升级已有工作区前请先备份并指定原数据目录。Windows 使用非 C 盘。
- 本地预览，助手调用采用模拟数据。未完成真实付费、手机真机和跨网验收。

## English

- English and Chinese desktop and phone views share one task store. Windows includes separate launchers. Pairing links use the desktop language.
- Work across two to six files with local replace, format, inspection or a single AI request. Register multiple files or start a note on the desktop.
- Authorize files per device. Grant saving and AI usage separately. Review proposals across files. Recover a lost submission receipt without automatically resending.
- Keep phone review actions visible. Select changes, preview the result and export a ZIP or save. Group save and undo check file versions. Incomplete recovery requires manual inspection.
- Data defaults to `JixiangRelayData` beside the program folder. Back up any previous workspace before selecting its data folder on upgrade. Use a drive other than C on Windows.
- Local preview with simulated assistant calls. Live billing, physical phones and cross-network operation remain unverified.

# 0.1.0 · 本地候选 / Local preview

- 首版支持单文件手机配对、逐台断开、电脑保存记录、断线查结果以及中断后停止重发。
- 支持本机文本工具、Codex 和 Claude Code，另有实验性电脑端 DeepSeek Harness 适配。按块选取、全文预览、Python 和 JSON 检查、版本匹配时撤销。
- Initial release with single-file pairing, per-device revocation, desktop history and reconnection without replaying interrupted tasks.
- Local text tools, Codex, Claude Code and experimental desktop DeepSeek Harness support. Per-hunk review, full-text preview, Python and JSON checks and version-guarded undo.
