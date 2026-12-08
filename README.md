# Sonnets iOS — 未签名 IPA 构建

从上游 [deepinerrrr/sonnets](https://github.com/deepinerrrr/sonnets)（原生 iOS + **MusicFree 插件协议** 的播放器，SwiftUI + AVFoundation + JavaScriptCore，AGPL-3.0）自动构建**未签名 IPA**，自己拿工具签完装。

> 播放器本身不含任何音源。搜索 / 播放 / 歌单 / 歌词全部来自你导入的 **MusicFree 插件（.js）**，跟 Android 版 MusicFree 用的是同一套插件。

## 用法

1. 打开本仓库 **Actions → Build Unsigned IPA → Run workflow**
   - `ref`：上游分支，默认 `main`
   - `min_ios`：最低系统版本，默认 `18.0`
2. 跑完在 **Releases** 里拿 `Sonnets-<版本>-unsigned.ipa`（同时留 30 天的 Actions artifact）
3. 自己签名安装：Sideloadly / AltStore / TrollStore / 爱思助手 等
   - 首次打开若提示「未受信任的开发者」，去 **设置 → 通用 → VPN 与设备管理** 信任你的证书

## 构建参数说明

| 项 | 值 | 原因 |
|---|---|---|
| Runner | `macos-26` | 上游用到 iOS 26 SDK 编译（Liquid Glass），需要 Xcode 26+ |
| 部署目标 | 参数化，最低 `18.0` | 代码里 `Tab(_:systemImage:value:)` 是 iOS 18 API，18 以下编译不过 |
| 签名 | 全关（`CODE_SIGNING_ALLOWED=NO`） | 产出未签名包，签名交给你 |
| Bundle ID | `com.sideload.sonnets` | 换成中性 ID，避免跟上游作者的重名 |
| 产物 | `Payload/Sonnets.app` 压缩成 IPA | 标准 IPA 结构，可直接喂给自签工具 |

## 打了哪些补丁

`patches/patch.py`（幂等，可重复跑）：

1. `IPHONEOS_DEPLOYMENT_TARGET` 26.x → `min_ios`
2. 删除上游作者的 `DEVELOPMENT_TEAM = 4GZ5H8SQ5W`（不去掉 xcodebuild 会去找证书）
3. `CODE_SIGN_STYLE` → `Manual`
4. `PRODUCT_BUNDLE_IDENTIFIER` → `com.sideload.sonnets`
5. `ENABLE_USER_SCRIPT_SANDBOXING` → `NO`
6. 补一个 **shared scheme**（上游没提交 `xcshareddata/xcschemes`，`xcodebuild -scheme` 会找不到目标）
7. 静态检查：把所有「iOS 26 才有的 API 却没写 `if #available`」的地方报出来；`min_ios < 18` 直接报错

## 插件源（拿来搜刮音源）

播放器装好后，**设置 → 插件设置** 里加 JSON 或单个 `.js`：

| 源 | 地址 | 说明 |
|---|---|---|
| 官方示例插件（12 个） | `https://raw.gitcode.com/maotoumao/MusicFreePlugins/raw/master/plugins.json` | 上游作者维护，B站/YouTube/猫耳FM/Navidrome/WebDAV/suno 等，**只走公开接口、过滤 VIP/付费** |
| 社区聚合源 | `https://musicfreepluginshub.2020818.xyz/plugins.json` | 上游 README 里那个测试源，条目比官方多 |

插件协议文档：<https://musicfree.catcat.work/plugin/introduction.html>
自己写插件就是一个满足协议的 CommonJS 模块（`search` / `getMediaSource` / `getAlbumInfo` / `getLyric` …），丢进 `plugins/` 或直接填 URL。

## 本地构建（有 Mac 时）

```bash
git clone --depth 1 https://github.com/deepinerrrr/sonnets.git
bash patches/apply.sh "$PWD/sonnets" 18.0   # 把 patches/ 拷到 sonnets 同级
cd sonnets
xcodebuild -project sonnets.xcodeproj -scheme sonnets -configuration Release \
  -sdk iphoneos -destination 'generic/platform=iOS' \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY="" build
mkdir -p out/Payload && cp -R build/Build/Products/Release-iphoneos/sonnets.app out/Payload/
cd out && zip -qry Sonnets-unsigned.ipa Payload
```

## 许可

上游是 **AGPL-3.0**，本仓库只是构建脚本；分发包时请一并遵守 AGPL（保留 LICENSE、公开改动）。
