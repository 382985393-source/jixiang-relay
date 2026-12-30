# 使用边界与数据 / Security and data

- 在可信的个人电脑上运行。电脑管理端依赖本机回环访问及浏览器来源检查，其他本地进程也可能访问。不要在多人共用或不可信的电脑上使用。不要代理或公开管理端。
- 仅在自己管理的私网内转发手机端。使用可信 HTTPS 域名，保留 Host 和 Origin。不要把二维码、配对码、设备 Cookie 或任务截图交给第三方。断开设备可以阻止后续访问，不能收回已经看过或下载的内容。
- 本地数据默认保存在程序文件夹旁的 `JixiangRelayData`。可用 `JIXIANG_RELAY_HOME` 或 `--home` 指定私有目录。Windows 请选择非 C 盘。数据库保存任务、文件路径、历史版本和回复，未额外加密。请保护本机账号、备份和数据目录。清空历史会移除本应用的任务与撤销记录，不保证磁盘安全擦除。
- 只选择本人控制的普通 UTF-8 文件。拒绝隐藏路径、链接与部分敏感内容。规则无法识别所有秘密。禁止把真实凭据或个人隐私交给助手。选中代码或脚本后，未来执行它可能产生实际影响。检查改动后再运行。
- 应用不执行候选代码。通过固定参数调用外部助手，向标准输入传递任务、所选文件内容及最近的部分对话。调用可能发生联网、计费和命令行程序自己的持久化。外部助手有独立权限边界。只使用可信可执行文件、配置、插件和手机。在不信任助手时关闭 AI 权限。
- 内容写入前检查原件摘要，再使用同目录临时文件替换。请避免多进程同时写入和不可信的共享目录。外部编辑器、同步服务、文件权限或特殊元数据可能影响结果。先另行备份重要文件。撤销只保护内容，不恢复原时间戳或外部程序的动作。异常时可能留有临时文件。
- 配对、授权信息只驻留服务内存。客户端不保存模型密钥。服务只返回固定错误类别，助手的正常文本回复仍须自行检查。请勿公开个人数据、日志或故障截图。

- 多文件配对会向该手机开放选中文件及权限范围内的任务历史。仅提交建议的手机也能下载预览结果。多文件 AI 任务会把勾选的文件一起发给助手。下载包以明文保存，请自行保护。
- 多文件写入逐个替换，无法保证断电或磁盘故障时原子提交。出现「需核对」意味着可能只完成了一部分，请先核对所有原件。已发生外部修改的文件不会被自动恢复。不要把应用的撤销功能作为独立备份。
- 重连核对只在当前浏览器会话内使用随机请求标识。关闭标签、撤销配对或服务重启后，请手动核对任务记录，不要盲目重发。

- 提交凭据由电脑在内存中保留至多 90 秒，与会话、文件和请求绑定。核对结束会关闭尚未使用的凭据。网页草稿只在页面内存中，回执信息只含随机编号和状态。电脑检测到撤销时立即停止该设备的新请求。手机要等到下次联网检查或检测到失联才会隐藏之前显示的内容。
- 多文件任务遇到同名文件时，助手输入和本机检查结果会附加短编号，供用户辨认。文件别名和所在目录不随该标签发送。提交前仍需检查文件正文中是否有敏感内容。

## Security and data

- Use a trusted single-user computer. Other local processes may reach the desktop listener. Never proxy it. Forward only the phone listener within a private network you control. For HTTPS preserve the host and origin.
- Protect pairing codes, QR images, cookies, device sessions and screenshots. Pairing grants access to selected files and related history. Even a phone with suggestion-only access can download the preview. Disconnecting a device blocks future access. Previously downloaded material remains on the device.
- The default data directory is `JixiangRelayData` beside the program folder. Use `--home` or `JIXIANG_RELAY_HOME` for a private alternative. Choose a drive other than C on Windows. File paths, task history, versions, replies and ZIP downloads are in plaintext. Keep backups private. Clearing history cannot ensure secure erasure.
- Use regular UTF-8 files you control. Secret filters are incomplete. Avoid credentials, private information, shared folders and concurrent writers. Review code before running it.
- The app does not run proposed code. CLI tools receive the selected files, prompt and possibly recent conversation excerpts through standard input. They may access the network, charge your account, store history or use plugins. Verify the tool and its settings before allowing AI access. Normal replies may include sensitive content.
- Writes check the current version and replace each file using a temporary file in the same directory. Keep independent backups. A power loss or disk failure can interrupt a group write. If you see **Check files**, inspect all originals. Recovery skips newer external changes. Undo covers content only. Timestamps, permissions, special metadata and external effects may differ. Temporary files can remain after failure.
- Device grants expire on restart. The browser stores a random submission ID in this tab to check for a lost reply. Check history yourself after closing the tab, revocation or restart. Resending may create an additional paid request.

- The service holds one-time submission reservations in memory for up to 90 seconds, bound to a session, file and request. Final lookup cancels unused reservations. Drafts live only in page memory. Tab receipts contain random IDs and state flags. Revocation blocks new device requests on the computer. The Android display changes on the next access check or detected disconnect.
- Duplicate filenames in a group include short IDs in assistant input and local inspection results. These labels omit aliases and directory paths. Review the actual text for sensitive content before submitting.

## 通知与网络 / Notifications and networking

- 「识别私网」仅在电脑端按需读取本机 Tailscale 状态和转发配置，不代为登录、开通 Serve、修改 DNS 或防火墙。手填的地址由你核对。只在信任的私网中使用。SSH 模式仅为已经建立的隧道生成二维码。二维码中的一次性凭据与配对码一样需要保密。
- 通知中心读取授权范围内的历史。已读状态按本次连接保存在电脑服务内存。浏览器本地保留最新提醒标记和偏好。系统通知只显示通用提示。服务工作线程不缓存文件或对话。
- 后台推送需要两端授权。电脑只向支持的浏览器推送地址发送空请求，包含身份签名及有效期，不携带文件名、文件、对话、任务标识或结果。服务提供商仍能看到订阅目标、网络地址和发送时间。电脑端订阅地址及签名密钥仅在服务内存中保留。停用不会撤回已发出的消息。推送服务不可达、订阅过期或浏览器不支持时，请打开页面查看实际任务记录。
- Detection reads local Tailscale status and serving configuration on demand from the desktop. It cannot log in, enable Serve or change DNS or firewall settings. Verify manual origins. SSH pairing assumes a tunnel already exists. Protect QR credentials like pairing codes.
- The bell uses authorized task history. Read state lives in desktop memory per connection. The browser retains the latest notification marker and preferences locally. System notifications have generic text only. The service worker does not cache files or conversations.
- Background push requires approval on both devices. The computer sends empty requests to supported browser push services with an authorization signature and expiry. Filenames, files, prompts, task IDs and results are excluded. Providers can observe subscription endpoints, network addresses and timing. The computer keeps the signing key and endpoint in memory only. Messages already sent cannot be recalled. Check task history directly if notifications are unavailable or delayed.

## Android 直连 / Android direct connection

- 仅双端同意后，手机才使用 Android Keystore 中的密钥和 AES-GCM 加密保存会话、地址、证书、语言、到期时间和待查回执。一次性配对码、文件内容和任务正文不写入该记录。提醒偏好、随机会话标记及最近提醒标记位于应用私有存储。提醒仅向已配对电脑查询授权范围内的最新结果标记。断开或忘记时清除此保存记录。换机、丢失或怀疑设备被他人使用时请立即在电脑撤销。
- Only with both approvals does Android store the session, endpoint, certificate, language, expiry and pending receipt using AES-GCM and an Android Keystore key. The encrypted record excludes the pairing proof, file contents and prompts. App-private preferences hold a random session marker, alert settings and the latest alert marker. Local alerts check only the paired computer for the latest authorized result marker. Disconnecting or forgetting clears the saved copy. Revoke on desktop immediately if a phone is lost or shared.

- 仅在电脑上明确选择私有 IPv4 并生成直连码时开启临时端口。只处理手机 API。不会修改防火墙、建立隧道或登录私网。可以在电脑上作废二维码或撤销设备。失去网络和关闭应用不等于撤销。会话最长 12 小时。
- 二维码包含地址、一次性凭据与临时证书。仅信任自己电脑上的码。相机图像由应用在本机处理。不安装系统证书。默认会话仅在内存中。主动选取的二维码图片、导出的明文和系统文件选择器所用云服务由你管理。
- Only issuing a direct code for a selected private IPv4 address opens the temporary port. It accepts only phone API requests. The app does not change the firewall, create tunnels or connect a private network for you. Revoke the code or device on the desktop. Network loss or closing the app does not revoke the session, which lasts up to 12 hours.
- The QR contains an address, one-time credential and temporary certificate. Trust only your own desktop. Camera frames are processed locally. Sessions stay in memory by default. No system certificate is installed. Protect imported QR images and plaintext exports. Your chosen document provider may use cloud storage.

## 0.8.0 · 审阅与项目 / Review and projects

- 再次提交单块提案需写权限。仅在明确确认后调用助手。不能唯一匹配的块会停止处理。完整文件与旧提案保存在电脑任务历史，删除历史会移除相应记录。旧版提案不可再次写入。
- 项目名称会显示给获准访问所有成员的手机。不要在名称、别名或分支中放敏感信息。Git 查询只在电脑明确确认后执行，限定于已选路径。仅在可信目录内使用，需本机可信 Git。分支名称留在电脑端。
- 任务与审批仍限单机服务。检查点不代替独立备份。应用内补查以当前授权下保留的历史为限。系统通知送达受系统调度、网络和电源管理影响。

- Revising a block requires write access. An assistant runs only after consent. Ambiguous edits stop. Full files and prior proposals remain in desktop task history until cleared. Superseded proposals cannot be saved again.
- Project names are visible to devices authorized for every member. Exclude sensitive information from names, aliases and branches. Git inspection runs only after desktop confirmation, on explicitly selected files in trusted directories using a trusted Git installation. Branch names stay on desktop.
- Use one desktop service per data directory. Keep independent backups. Catch-up covers retained history within the current grant. Notification delivery depends on platform scheduling, power management and network access.

## 0.9.0 · 会话、草稿和双机 / Sessions, drafts and two hosts

- 仅在电脑端明确同意后运行本机 Codex App Server，通过标准输入输出读取指定编号的元数据。不会枚举会话、恢复会话、读取轮次列表或提交新消息。程序可能返回预览等元数据，随行仅提取状态，不记录原始响应、编号或会话路径。仅使用可信的本机程序。其独立的配置、日志和联网行为由该程序管理。
- 显示标题和电脑名称由你填写，避免敏感信息。名称保存在本机并对已配对设备可见。共享状态只存于本次配对的内存。撤回和到期经手机下次同步生效。配对本身授予的文件权限独立，彻底断开需撤销设备。
- 网页使用系统输入法，不申请麦克风权限。听写服务可能由系统或键盘提供方处理。页面不会自动提交草稿。已发送内容沿用原任务处理规则。
- 安卓双机分别验证配对凭据和证书。临时编号只用来区分电脑，不能代替验证证书。文件、已读和审批分开。只向可信设备和主机配对。浏览器按端口区分配对 Cookie 名称，同一主机的端口之间没有 Cookie 安全隔离。
- 通知仅显示通用提示。页面提醒的本地标记随配对和结果版本变化，无法用于登录。无匹配标记时进入任务列表。空推送不包含该标记。

- Desktop consent starts the local Codex App Server for a single metadata read over standard input and output. Relay does not list or resume sessions, request turn history or send messages. The response can include previews. Relay extracts only status and does not log the raw response, thread ID or session paths. Use a trusted executable. Its configuration, logs and networking remain under its own control.
- Keep the chosen title and computer name free of sensitive information. The name is saved locally and shown to paired devices. A shared snapshot is held in pairing memory. Withdrawal and expiry are reflected at the next sync. Existing file grants remain separate. Revoke a device to end access.
- The web page uses the keyboard and requests no microphone access. The device or keyboard provider can process dictation. Relay never submits drafts automatically. Sent content follows the normal task rules.
- Each Android connection verifies its own certificate and pairing. Short codes help identify the computer. They cannot authenticate it. Files, read receipts and approvals stay separate. Pair with trusted devices and hosts only. Browser cookie names vary by port. Cookies on the same host are not isolated across ports.
- Notification text is generic. Local page alerts carry an event marker scoped to a pairing and result revision. The marker cannot sign in. Unmatched alerts open the list. Empty push messages omit the marker.
