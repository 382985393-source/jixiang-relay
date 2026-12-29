# 第三方组件 / Components

本项目独立开发，界面和图形为原创。免安装包包含用于本地生成二维码的 Segno、提供本地服务的 Waitress 和 Python 运行环境，许可原文随包保存在 `runtime`。源码包列出依赖并附带扫码组件的许可。可选助手、账号、模型和私网服务均需自行提供。相关名称归各自权利人所有。

The interface, artwork and task workflow in this repository are original. No third-party coding assistant, model, login data or remote-access service is bundled.

- [Segno 1.6.6](https://pypi.org/project/segno/1.6.6/) — BSD, local QR encoding.
- [Waitress 3.0.2](https://pypi.org/project/waitress/3.0.2/) — ZPL 2.1, loopback WSGI server.
- Windows portable builds use [CPython 3.14.11](https://www.python.org/downloads/release/python-31411/) with its own license and notices.

The portable build retains component license files in the runtime directory. The source distribution includes the dependency list and QR reader license. Codex, Claude Code, DeepSeek Harness and Tailscale are independently provided optional tools. Their owners retain all rights to their names. This project is independent.

## Web Push

通知使用以下固定版本和标准签名库。免安装版保留各自许可原文。浏览器推送服务单独提供，需用户主动订阅。
The Windows build retains licenses for the following pinned dependencies. Browser push delivery is an optional external service.

- [PyJWT 2.15.1](https://pypi.org/project/PyJWT/2.15.1/) — MIT
- [cryptography 51.0.1](https://pypi.org/project/cryptography/51.0.1/) — Apache-2.0 OR BSD-3-Clause
- [cffi 2.1.1](https://pypi.org/project/cffi/2.1.1/) — MIT-0
- [pycparser 3.12](https://pypi.org/project/pycparser/3.12/) — BSD-3-Clause

## Android

- [ZXing Core 3.5.4](https://github.com/zxing/zxing) · Apache-2.0 · Copyright ZXing authors. 扫码与图片识别在本机完成。[许可原文](android/assets/ZXing-LICENSE.txt)在 APK 的「关于与开源许可」中可查。The app uses ZXing locally for QR recognition. The license is included in the APK under About & licenses.
- R8 8.7.18 仅用于构建。R8 8.7.18 is a build-time tool. Android build tools and SDKs are supplied separately.
