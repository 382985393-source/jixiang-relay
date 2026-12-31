# Jixiang Relay · Send coding tasks and review changes from your phone

**0.9.0 · Prerelease** · [中文说明](README.md) · [Security and data](SECURITY.md) · [Release notes](CHANGELOG.md)

## How do I send a task to Codex or Claude Code on my computer from a phone?

Jixiang Relay pairs the mobile web app or Android client with a computer. Register files on the computer, authorize the device, select up to six files on the phone and review the proposed changes one block at a time.

See [v0.9.0 prerelease downloads](https://github.com/382985393-source/jixiang-relay/releases/tag/v0.9.0) for Windows x64 or Android. Check the package against `SHA256SUMS.txt` before installing. Physical devices, off-site access and notification delivery are unverified.

### Can I review a result without overwriting the originals?

In Jixiang Relay, preview the selected changes and download the proposed files as a ZIP. Confirm a write only when you want to update the files on the computer. You can undo a group of writes together.

### Can I rely on access from another network?

Physical device use, off-site access and notification delivery remain unverified in the v0.9.0 prerelease. Try pairing, previews and undo with test files on a trusted network first.

### How can I check a Codex session on my computer from my phone?

In Jixiang Relay on the computer, open Computer → Read a session and preview the status. Match the device code and approve the phone within 90 seconds. The phone shows your chosen title, status at the time of the check and timestamps for up to 15 minutes. Read again for an update.

### Can I pair one Android phone with two computers?

The Jixiang Relay Android client supports two computers. Name each computer, open Computers from Tasks or Files, then scan or select the second pairing QR code. Check the computer name before assigning a task. Physical device testing is still pending.

Jixiang Relay also supports offline text tools. Desktop support for DeepSeek Harness is experimental.

**Upgrading**　Check outstanding tasks and save any results still in memory. Stop the old desktop service, keep the same data directory, launch the new version and refresh open tabs. Update Android to 0.9.0 and pair again. Older clients need an update before they can submit.

## Use the phone and desktop together

- **Check a Codex session.** On the desktop home screen open **Computer → Read a session**. Enter its thread ID and a short display title. Allow a single check and preview the status. Within 90 seconds, match the device code on the phone, select one device and confirm. Open **Status** in the phone browser or **Tasks** or **Files** on Android. Only the chosen title, status at reading and timestamps appear for up to 15 minutes. Withdraw on desktop or read again for a new snapshot. “Not loaded” describes the reader’s view. It does not establish whether another process is running.
- **Dictate a draft.** Choose **Dictation draft** in the phone browser. Dictate with your keyboard or type, review, then choose **Insert draft**. Edit and send manually. Losing the connection hides content. Resume on the same page if the pairing, file and task are still valid. Reloading, switching pages, disconnecting or closing the page can discard a draft.
- **Pair two computers on Android.** Name each on its home screen. In **Tasks** or **Files**, choose **Computers** and scan a second QR code or select its image. If needed, choose **Forget saved session** in the menu first. Open Computers to check the other host’s unread, review, repair and active counts. Compare service codes before confirming a switch. Access is rechecked. Finish drafts and resolve unconfirmed submissions first. Both connections stay in memory with no background alerts.

## Review a task in 0.9.0

1. **Check the connection.** On the computer, open **Connection** and use **Inspect file** with a sample note. Compare the service code, expiry and last sync in Android **Files**. Inspection uses local tools without an AI account. Test remote access separately on cellular using your existing private network.
2. **Open Tasks.** Use the bell or Android Tasks. Repair unsaved records before deciding on proposals. Marking items read leaves decisions open. Load older results in groups of 30. Pairing again resets read state.
3. **Revise a block.** With write access, open the active proposal from Tasks. Choose **Revise block**, enter feedback and edit locally by default. Optional AI revision requires separate consent and may incur charges. It sends the file name, original block, proposed block and feedback. Selections carry forward. Previous proposals remain available for comparison. A conflict leaves the prior proposal intact. Format tasks retain their original safeguards.
4. **Check the result.** Preview the selected changes before approving a save. Result cards show text, JSON or Python syntax checks and save or undo times. Verify builds and behavior separately. Newer edits prevent group undo.
5. **Reuse a project.** Save one to six registered files on desktop. Pin the group, reopen its latest task or remove the group while keeping history and files. Phones need access to every member. Multi-file plans are assembled locally and expire after two minutes. Permissions and versions are checked again.
6. **Optional Git view.** Choose **View Git** only in a trusted project. Desktop shows the branch and selected file states. The comparison uses raw bytes, so line ending normalization can appear as a change. No filters, commits or branch changes run. Empty repositories, linked worktrees and timeouts can return an unverified status.

Markdown previews support up to four standalone inline PNG data images per document. Each side is limited to 1024 pixels within the 32 KiB file limit. External links and neighboring files are never loaded. Sending a full document to an assistant includes any embedded image data.

## License and attribution

**v0.9.0 · Source available** · [Community License 1.0](LICENSE) · [Attribution and prior MIT notice](NOTICE.md)

Personal use, learning, modification, internal business use and free sharing are free of charge. Paid resale, rebranding for sale, bundling with a paid product and paid SaaS require a separate written commercial license. Optional official services may cost extra. Use this repository’s Issues to request a private contact channel. Do not post sensitive information.

See Settings and Android’s About & licenses for attribution. Modified versions must retain the original name, visible copyright credit, license and notices, describe changes and be labeled unofficial. Do not impersonate the project or misuse its name or logo. Prior MIT grants and third-party terms remain unchanged.

## Quick start

Extract the Windows x64 portable build to a drive other than C. Open `start-en.cmd` for English or `start-zh.cmd` for Chinese. The default `start.cmd` opens Chinese. EN / ZH switches the interface while keeping files and assistant replies intact. Both interfaces use the same service and task history.

The wheel hashes cover Windows x64 Python 3.13 and 3.14. To run from source, use a Python 3.14 virtual environment.

```sh
python -m pip install --require-hashes -r requirements.txt
python -B server.py --open --lang en
```

Open the [English desktop](http://127.0.0.1:18764/en/) or [中文](http://127.0.0.1:18764/). Starting again opens the existing service. Closing a tab leaves the service running. Choose **Stop local service** in the lower-left menu to stop it. Data defaults to `JixiangRelayData` beside the program folder. To choose a private directory, pass `--home` or set `JIXIANG_RELAY_HOME` before launching.

1. In **Daily notes**, select **Format**. Deselect a change, choose **Preview & save**, read the result and confirm. **Undo** restores the previous content if the file still matches. The built-in tools work offline without an AI account.
2. Select the filename to add trusted files. Add up to six at once and keep up to 20 registered. Each file supports up to 32 KiB of UTF-8 text with or without BOM, 1,600 lines and 160 tasks. Avoid sensitive files and shared or replaceable paths.
3. Choose an assistant. **Chat** asks a question and **Edit** requests proposed file contents. Check the consent prompt before sending. Follow-ups use at most four AI turns from the last twelve records on the selected branch. Each turn includes up to 600 prompt characters and 1,200 reply characters. New tasks omit past messages. Multi-file tasks start independently.
4. Choose **Multiple files** or the layers icon, then select two to six files. Local actions include exact replacement, formatting and inspection. An AI request includes all selected files in one call, with a combined limit of 100,000 serialized bytes.
5. Open **Review** to see proposals for authorized files. In a phone browser, open the top-left menu first. Select changes individually. Review the resulting files before saving. **Download ZIP** exports only the selected results without changing the computer originals. Duplicate filenames show stable short IDs. ZIP exports use the same IDs for folders. Use **Settings → File alias** on desktop to assign a label.
6. Restarting retains history. Interrupted calls stay stopped. Each page keeps up to 24 drafts in memory, separated by file and conversation. Refreshing or closing the page or removing a file can discard drafts.

## Native Android client

1. Check `JixiangRelay-0.9.0-android.apk` against `SHA256SUMS.txt`. Install this preview on Android 8.0 or later. Use the Jixiang Relay launcher for English or 即象随行 for Chinese. Use matching app and desktop versions.
2. Keep the computer awake. Join a shared trusted LAN or connect both devices to the same existing Tailscale network. Open **Pair phone → Android** and select an address the phone can reach. When away, select the connected private network. No Serve, domain or manual port entry is required.
3. Select files. Save, undo and AI access are off by default. Choose **Start & show QR**. Within two minutes use **Scan QR code** on the phone. Only scan your own computer’s code. If you decline camera access, choose a locally stored image. Avoid cloud photo sync.
4. Try **New task → Inspect**. Select multiple files to format them together. In **Tasks**, select changes, preview, export and, when authorized, save and undo. **Files** lists only approved content. AI requests require confirmation and may incur charges.
5. Sessions stay in memory by default. To resume after the app closes, allow Android to remember this session before issuing the code. On your own phone, choose **Remember session** after scanning. Access ends on revocation, desktop service restart or after 12 hours. Use the menu to forget the saved copy or disconnect. After an offline disconnect, also revoke on the desktop.
6. For a remembered session, select **Enable alerts** in the top-right menu. On Android 13 and later, grant notification permission. Android schedules a local check roughly every 15 minutes or later. Alerts omit task content. Battery restrictions, connectivity, force stop or phone reboot may interrupt reminders. Reopen **Tasks** to check current results.

Direct mode temporarily opens one TLS port for the phone on the selected private IPv4 address. It closes when no direct QR or authorized Android session remains. If the connection fails, verify network isolation, firewall rules, access policy and both clocks. Keep the firewall on and the service off the public internet. See the [build instructions](android/README.md).

When Android detects a lost connection it hides files, tasks and confirmation dialogs until it can verify access again. It checks all selected file versions before showing the send confirmation. Review any changes before submitting again.

## Pair a phone browser

Both ports listen on loopback. Keep the desktop port 18764 private. Forward only the phone port 18765. The app supplies no public relay and makes no firewall or network changes.

Choose **Pair phone**, select a connection method, then select files and permissions before issuing the code.

- **Local trial** opens the phone view on this computer. Enter the code there. The loopback URL alone cannot connect a separate phone.
- **Private HTTPS** supports [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve). Check both devices are connected to the same restricted network, its administrator has enabled Serve and HTTPS, and its access rules allow only intended devices. Run `tailscale serve 18765` on the computer. Select **Detect**, confirm the origin and scan on the phone. Press Ctrl+C to stop temporary forwarding. Detection reads local configuration only. It cannot verify phone reachability or certificates. For another private HTTPS reverse proxy, preserve Host and Origin and enter your HTTPS origin without a path. Never expose a public route.
- **SSH tunnel** requires an active SSH connection. In the phone SSH client forward local port 18765 to the computer's loopback port 18765. Confirm the tunnel, then scan the QR or enter the code at http://127.0.0.1:18765/en/ on the phone. The QR targets the phone loopback port. Keep the tunnel active. This app does not set up SSH.
- A single-use code expires after two minutes or five attempts. Authorize one to six files per device. A task stays hidden unless all its files are authorized. The default allows local suggestions. Enable AI use and saving separately. Device grants last up to 12 hours or until restart. Revoke individual devices on the desktop.

## Task alerts and reconnection

- The bell shows authorized work and retained results. A matching alert can open a single unread result. Check Tasks for multiple items, stale or unmarked alerts, or while editing a draft. Expand **Notification settings** for delivery preferences.
- Enable **Page notifications** to receive alerts while the page runs in the background. Browsers may suspend tabs when a phone is locked.
- For **Background push** with the page closed, allow it during pairing on the computer. On the phone select **Subscribe** under the bell and grant permission. An initial empty message tests the subscription. On iPhone and iPad, add the private HTTPS site to the Home Screen first and pair within that web app.
- Push is off by default. It requires connectivity to the browser push provider and support from the browser and operating system. Acceptance by the provider does not confirm device delivery. Unsubscribe from the bell menu. Revoking a device or restarting the host stops further sends. Subscribe again after pairing.
- On connection loss, a countdown shows the next retry. The interval grows from about one second to 30 seconds. Returning to the foreground or going online triggers an immediate check. You can also choose **Retry now**. Wait for the submission receipt before closing the page.

## Queues and follow-ups

- Continue from a single-file answer or queue a follow-up while a task runs. Check the included turns before sending. Each call may incur charges.
- Up to four tasks can run and 24 more can wait. Tasks sharing a file run in order. Check the queue in Settings, the mobile web history menu or Android **Tasks**. The submitter or desktop can stop a task. Charges already incurred may remain.
- The scheduler checks versions and permissions again. If a file changes or a dependency fails, review the current state before considering another request. Restarting never replays requests. Older conversations without explicit links continue from the selected record alone.

## Submission and recovery

Each submission uses a single-use reservation valid for 90 seconds. If the response is lost, the tab checks the request ID without resending. After repeated misses, the computer checks once more and cancels any unused reservation. Check history before sending again.

 Saving checks all selected versions first. On partial failure, the service attempts to restore completed writes that still match its output. If files were saved or restored but the task record failed, check disk space and permissions and use **Retry save only** on desktop. This saves only the record without another write or assistant call. Keep the service running while results are in memory. For **Check files**, export originals and restore only unchanged outputs. Reconcile external edits manually. **Finish review** keeps files as they are. Undo checks all files saved together. Removing a file or clearing its history also removes related group tasks and undo records.

If registering a new note fails, enter the same name on desktop and choose **Register existing note**. This preserves the disk copy and ignores new input. Review the selection again if it changes during pairing, history clearing or file removal.

## Tools and limits

| Tool | Current scope |
| --- | --- |
| Local tools | Inspect, append or replace. Formatting is limited to JSON, Python, Markdown and plain text. Preserve JSON number and string tokens, check Python syntax trees and trim only unambiguous Markdown headings. |
| Codex | A compatible, authenticated Codex CLI. Uses a temporary read-only session with command, search and subagent features disabled. Supports the native executable and standard Windows npm layout. |
| Claude Code | An authenticated native CLI with print mode, safe mode and an empty tool list. |
| DeepSeek Harness | Experimental, desktop only. Requires a compatible native dsh command with headless and read-only options. Review plugin permissions first. |
| Checks | Version, file type, size and UTF-8 checks. JSON syntax and duplicate-key checks. Python syntax uses the current interpreter. Other files receive text checks only. Test separately. |

Detection checks executable availability. Account status and CLI compatibility require separate verification. External assistants can use the network and incur charges. The app does not install assistants, sign in for you or retry paid requests. Use the Android app or the responsive web client. Other phones use the web client. Remote desktop, unrestricted terminals and automated repository-wide changes are outside this release.

## Development

```sh
python -B -m unittest discover -s tests -v
```

Tests use isolated temporary files and mock assistants. The two listeners are in `server.py`. Tasks and grants live in `relay.py`, group proposals in `groups.py`, text checks in `workspace.py` and CLI adapters in `assistants.py`. The static interface in `web` uses local assets. `languages.py` renders the English interface from bundled translations.

[Community License 1.0](LICENSE) · [Components](THIRD_PARTY.md)
