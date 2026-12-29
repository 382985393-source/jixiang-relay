# Android · 即象随行 / Jixiang Relay 0.6.2

[社区许可 1.0 / Community License 1.0](../LICENSE) · [署名 / Attribution](../NOTICE.md) · 关于与许可 / About & licenses

[中文使用说明](../README.md) · [English user guide](../README.en.md)

与 0.6.2 电脑端配合使用，更新后重新配对。失联后隐藏内容，重新连通时核实权限。模拟验收没有覆盖真机相机、系统后台调度和跨网送达。

Use with desktop 0.6.2 and pair again after updating. The app hides content when it detects a disconnect and rechecks permissions on reconnection. Simulations do not verify physical camera access, real background scheduling or delivery across networks.

## 构建

本地预览用 JDK 17、Python 3、Android SDK Platform 30 和 Build Tools 30.0.3。应用兼容 API 26 起的安卓设备，清单声明目标 API 35。构建脚本用 AAPT2、javac、D8、zipalign 和 apksigner，无需 Gradle。安装包声明联网、扫码相机与可选的通知权限。后台检查使用系统任务调度器。配对恢复和提醒须另行启用。手动安装前核对校验值和签名来源。

从下列官方仓库获取两个构建输入。脚本在使用前检查 SHA-256。准备私有签名密钥库，使用相同的密钥和密钥库口令。通过受保护的环境变量 `JX_STORE_PASS` 提供口令。密钥库、工作目录和输出均放在源码树外。使用全新的工作目录名和 APK 文件名。命令中的大写参数为本机路径或别名占位符。升级时需要相同的签名密钥。

## Build

The preview was built with JDK 17, Python 3, Android SDK Platform 30 and Build Tools 30.0.3. The minimum API is 26. The manifest targets API 35. The script runs AAPT2, javac, D8, zipalign and apksigner. Declared permissions cover networking, camera scanning and optional notifications. Session recovery and scheduled result checks are opt-in. Check the digest and signer before installing.

Obtain the two inputs below. The script verifies both SHA-256 digests. Use a private signing keystore with the same store and key password. Pass it through the protected environment variable `JX_STORE_PASS`. Keep the keystore and outputs outside the source tree. Replace the uppercase placeholders with actual paths and an alias. Both the work directory and the APK must be new. Keep the same signing key for upgrades.

- [ZXing Core 3.5.4](https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar) · `71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13`
- [R8 8.7.18](https://dl.google.com/dl/android/maven2/com/android/tools/r8/8.7.18/r8-8.7.18.jar) · `58366f77067207c39a17d469de7b05701d2877212a9c55201bcb0af43e59e903`

```sh
python -B android/package.py --tools BUILD_TOOLS_DIR --platform ANDROID_PLATFORM_DIR --zxing ZXING_JAR --r8 R8_JAR --work NEW_WORK_DIR --apk OUTPUT_APK --keystore PRIVATE_KEYSTORE --alias KEY_ALIAS
```

签名脚本会验证 v2/v3 签名和对齐。APK 不包含签名私钥。正式商店发行前需单独完成商店要求的兼容性检查和实机验收。
The script verifies APK signing and alignment. Private signing keys stay outside the APK. Check store requirements and test physical devices before distribution.
