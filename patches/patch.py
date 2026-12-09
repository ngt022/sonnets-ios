#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch upstream `deepinerrrr/sonnets` for an unsigned CI build.

Idempotent: re-running does not stack changes.

1.  IPHONEOS_DEPLOYMENT_TARGET   -> MIN_IOS (default 18.0)
2.  remove DEVELOPMENT_TEAM       (upstream ships the author's team id)
3.  CODE_SIGN_STYLE               -> Manual
4.  PRODUCT_BUNDLE_IDENTIFIER     -> com.sideload.sonnets
5.  ENABLE_USER_SCRIPT_SANDBOXING -> NO
6.  ENABLE_ON_DEMAND_RESOURCES    -> NO  (stops actool "thinned" variant, which
    needs an iphonesimulator runtime that CI runners do not have)
7.  write a shared xcscheme       (upstream has none, so -scheme fails)
8.  trim AppIcon to a single default 1024 asset (dark/tinted variants trip actool)
9.  raise iOS 26.0 availability guards to 26.1 where the API actually needs it
10. replace the flaky default plugin source with a self-hosted mirror chain
"""
import json
import os
import re
import shutil
import sys

MIN_SUPPORTED = 18.0
BUNDLE_ID = "com.sideload.sonnets"
APP_DISPLAY_NAME = "MJ"

PLUGIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "..", "plugins", "dist")

# 插件源优先级：自己的服务器 → CDN → GitHub raw → 官方镜像 → 社区聚合
PLUGIN_SOURCES = [
    "http://38.92.9.209/mj/plugins.json",
    "https://cdn.jsdelivr.net/gh/ngt022/sonnets-ios@main/plugins/plugins.json",
    "https://raw.githubusercontent.com/ngt022/sonnets-ios/main/plugins/plugins.json",
    "https://raw.gitcode.com/maotoumao/MusicFreePlugins/raw/master/plugins.json",
    "https://musicfreepluginshub.2020818.xyz/plugins.json",
]


def die(msg):
    sys.stderr.write("[patch] ERROR: %s\n" % msg)
    sys.exit(1)


def info(msg):
    print("[patch] %s" % msg)


def patch_pbxproj(path, min_ios):
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    original = text

    # 1) deployment target
    if re.search(r"IPHONEOS_DEPLOYMENT_TARGET\s*=", text) is None:
        die("IPHONEOS_DEPLOYMENT_TARGET not found in %s" % path)
    text = re.sub(
        r"IPHONEOS_DEPLOYMENT_TARGET\s*=\s*[0-9.]+\s*;",
        "IPHONEOS_DEPLOYMENT_TARGET = %s;" % min_ios,
        text,
    )

    # 2) drop DEVELOPMENT_TEAM
    text = re.sub(r"\n[ \t]*DEVELOPMENT_TEAM\s*=\s*[A-Za-z0-9]+\s*;", "", text)

    # 3) manual signing
    text = re.sub(
        r"CODE_SIGN_STYLE\s*=\s*Automatic\s*;", "CODE_SIGN_STYLE = Manual;", text
    )

    # 4) neutral bundle id
    text = re.sub(
        r"PRODUCT_BUNDLE_IDENTIFIER\s*=\s*[A-Za-z0-9_.\-]+\s*;",
        "PRODUCT_BUNDLE_IDENTIFIER = %s;" % BUNDLE_ID,
        text,
    )

    # 5) script sandbox off
    text = re.sub(
        r"ENABLE_USER_SCRIPT_SANDBOXING\s*=\s*YES\s*;",
        "ENABLE_USER_SCRIPT_SANDBOXING = NO;",
        text,
    )

    # 6) on-demand resources off
    if "ENABLE_ON_DEMAND_RESOURCES" in text:
        text = re.sub(
            r"ENABLE_ON_DEMAND_RESOURCES\s*=\s*YES\s*;",
            "ENABLE_ON_DEMAND_RESOURCES = NO;",
            text,
        )
    else:
        text = text.replace(
            "ENABLE_USER_SCRIPT_SANDBOXING = NO;",
            "ENABLE_USER_SCRIPT_SANDBOXING = NO;\n\t\t\t\tENABLE_ON_DEMAND_RESOURCES = NO;",
        )

    if text == original:
        sys.stderr.write("[patch] pbxproj unchanged (already patched?)\n")

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    info("patched %s -> iOS %s, bundle %s" % (path, min_ios, BUNDLE_ID))


SCHEME_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<Scheme
   LastUpgradeVersion = "2600"
   version = "1.7">
   <BuildAction
      parallelizeBuildables = "YES"
      buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry
            buildForTesting = "YES"
            buildForRunning = "YES"
            buildForProfiling = "YES"
            buildForArchiving = "YES"
            buildForAnalyzing = "YES">
            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{blueprint}"
               BuildableName = "{name}.app"
               BlueprintName = "{name}"
               ReferencedContainer = "container:{project}">
            </BuildableReference>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      shouldUseLaunchSchemeArgsEnv = "YES">
      <Testables>
      </Testables>
   </TestAction>
   <LaunchAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      launchStyle = "0"
      useCustomWorkingDirectory = "NO"
      ignoresPersistentStateOnLaunch = "NO"
      debugDocumentVersioning = "YES"
      debugServiceExtension = "internal"
      allowLocationSimulation = "YES">
      <BuildableProductRunnable runnableDebuggingMode = "0">
         <BuildableReference
            BuildableIdentifier = "primary"
            BlueprintIdentifier = "{blueprint}"
            BuildableName = "{name}.app"
            BlueprintName = "{name}"
            ReferencedContainer = "container:{project}">
         </BuildableReference>
      </BuildableProductRunnable>
   </LaunchAction>
   <ProfileAction
      buildConfiguration = "Release"
      shouldUseLaunchSchemeArgsEnv = "YES"
      savedToolIdentifier = ""
      useCustomWorkingDirectory = "NO"
      debugDocumentVersioning = "YES">
      <BuildableProductRunnable runnableDebuggingMode = "0">
         <BuildableReference
            BuildableIdentifier = "primary"
            BlueprintIdentifier = "{blueprint}"
            BuildableName = "{name}.app"
            BlueprintName = "{name}"
            ReferencedContainer = "container:{project}">
         </BuildableReference>
      </BuildableProductRunnable>
   </ProfileAction>
   <AnalyzeAction buildConfiguration = "Debug">
   </AnalyzeAction>
   <ArchiveAction
      buildConfiguration = "Release"
      revealArchiveInOrganizer = "YES">
   </ArchiveAction>
</Scheme>
"""


def ensure_shared_scheme(src):
    proj_name = "sonnets.xcodeproj"
    pbx = os.path.join(src, proj_name, "project.pbxproj")
    with open(pbx, "r", encoding="utf-8") as fh:
        text = fh.read()

    m = re.search(
        r"([0-9A-Fa-f]{24})\s*/\*\s*(\w+)\s*\*/\s*=\s*\{\s*isa = PBXNativeTarget;", text
    )
    if not m:
        die("cannot locate PBXNativeTarget in pbxproj")
    blueprint, target_name = m.group(1), m.group(2)
    info("native target %s = %s" % (target_name, blueprint))

    scheme = SCHEME_TEMPLATE.format(
        blueprint=blueprint, name=target_name, project=proj_name
    )
    scheme_dir = os.path.join(src, proj_name, "xcshareddata", "xcschemes")
    os.makedirs(scheme_dir, exist_ok=True)
    scheme_path = os.path.join(scheme_dir, target_name + ".xcscheme")
    with open(scheme_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(scheme)
    info("wrote shared scheme %s" % scheme_path)


def strip_icon_appearances(src):
    appicon = os.path.join(src, "sonnets", "Assets.xcassets", "AppIcon.appiconset")
    contents = os.path.join(appicon, "Contents.json")
    if not os.path.isfile(contents):
        info("no AppIcon Contents.json, skip icon patch")
        return

    payload = {
        "images": [
            {
                "filename": "AppIcon-Default.png",
                "idiom": "universal",
                "platform": "ios",
                "size": "1024x1024",
            }
        ],
        "info": {"author": "xcode", "version": 1},
    }
    with open(contents, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    for name in ("AppIcon-Dark.png", "AppIcon-Tinted.png"):
        p = os.path.join(appicon, name)
        if os.path.isfile(p):
            os.remove(p)
            info("removed %s" % name)
    info("AppIcon trimmed to a single default 1024 asset")


def upgrade_availability_guards(src):
    """tabViewBottomAccessory / tabBarMinimizeBehavior 实际是 iOS 26.1 才有的，
    上游写在 `if #available(iOS 26.0, *)` 里，Xcode 26.6 会直接编译失败。"""
    needles = (
        "tabViewBottomAccessory",
        "tabViewBottomAccessoryPlacement",
        "tabBarMinimizeBehavior",
    )
    changed = []
    for root, _dirs, files in os.walk(os.path.join(src, "sonnets")):
        for name in files:
            if not name.endswith(".swift"):
                continue
            path = os.path.join(root, name)
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.read().split("\n")
            touched = False
            for idx, line in enumerate(lines):
                if not any(n in line for n in needles):
                    continue
                for back in range(idx, max(-1, idx - 40), -1):
                    if "#available(iOS 26.0" in lines[back]:
                        lines[back] = lines[back].replace(
                            "#available(iOS 26.0", "#available(iOS 26.1"
                        )
                        touched = True
                        break
            if touched:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write("\n".join(lines))
                changed.append(os.path.relpath(path, src))
    if changed:
        info("raised iOS 26.0 -> 26.1 guard in: %s" % ", ".join(changed))
    else:
        info("no availability guard needed raising")


def patch_plugin_source(src):
    """默认插件源换成本仓库的自托管索引，并加镜像回落链。"""
    path = os.path.join(src, "sonnets", "Services", "PluginManager.swift")
    if not os.path.isfile(path):
        info("PluginManager.swift not found, skip plugin source patch")
        return

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    primary = PLUGIN_SOURCES[0]
    mirrors = ",\n        ".join('"%s"' % u for u in PLUGIN_SOURCES[1:])

    new_block = (
        'static let defaultSourceURL = "%s"\n'
        "    /// 默认源不可达时按顺序回落（第一个源挂了自动换下一个）\n"
        "    static let defaultSourceMirrors: [String] = [\n        %s\n    ]"
    ) % (primary, mirrors)

    text = re.sub(
        r'static let defaultSourceURL\s*=\s*"[^"]*"',
        new_block,
        text,
        count=1,
    )

    # bootstrap：主源 + 镜像逐个尝试，全部失败才报错
    bootstrap_new = """    func bootstrap() async {
        guard plugins.isEmpty, !isWorking else { return }
        let chain = [Self.defaultSourceURL] + Self.defaultSourceMirrors
        var failures: [String] = []
        for source in chain {
            do {
                try await importSource(source, title: String(localized: "MusicFree 插件中心"))
                return
            } catch {
                failures.append(source)
                continue
            }
        }
        lastError = String(
            format: String(localized: "插件源全部不可达（已尝试 %d 个地址），可在设置里手动填入"),
            failures.count
        )
    }"""

    text = re.sub(
        r"    func bootstrap\(\) async \{.*?\n    \}",
        bootstrap_new,
        text,
        count=1,
        flags=re.S,
    )

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    info("plugin source -> %s (+%d mirrors)" % (primary, len(PLUGIN_SOURCES) - 1))


BUILTIN_INSTALL_SRC = '''    /// 随包发布的内置插件文件名（不含扩展名）
    static let bundledPluginNames: Set<String> = [
        %s
    ]

    /// 把随包发布的插件装进沙盒（首次启动、无网络也能用）
    func installBundledPlugins() async {
        guard plugins.isEmpty, !isWorking else { return }
        // 项目用 fileSystemSynchronizedGroups，.js 会被平铺拷到 bundle 根目录，
        // 所以这里不按子目录找，而是按文件名白名单在根目录挑，
        // 免得把 MusicFreeVendor.js 这类运行库也当成插件装上。
        let bundled = (Bundle.main.urls(forResourcesWithExtension: "js", subdirectory: nil) ?? [])
            .filter { Self.bundledPluginNames.contains($0.deletingPathExtension().lastPathComponent) }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
        guard !bundled.isEmpty else { return }
        isWorking = true
        var failures: [String] = []
        for (index, url) in bundled.enumerated() {
            statusMessage = String(
                format: String(localized: "正在安装内置插件（%%d/%%d）"),
                index + 1,
                bundled.count
            )
            do {
                guard let data = try? Data(contentsOf: url),
                      let code = String(data: data, encoding: .utf8) else { continue }
                _ = try await installPlugin(code: code, sourceURL: nil)
            } catch {
                failures.append("\\(url.lastPathComponent)：\\(error.localizedDescription)")
            }
        }
        isWorking = false
        statusMessage = ""
        if !failures.isEmpty { lastError = failures.joined(separator: "\\n") }
    }

''' % ",\n        ".join('"%s"' % n for n in sorted(
    f[:-3] for f in (os.listdir(PLUGIN_DIR) if os.path.isdir(PLUGIN_DIR) else []) if f.endswith(".js")
))


RELAY_BASE = "http://38.92.9.209/mj/proxy"

RELAY_HELPER = '''
    // MARK: - 音频中转

    /// 自建中转：补 Referer/UA 并透传 Range。
    /// 很多音源地址要求特定 Referer，或屏蔽 AVPlayer 的 UA，直连拿不到数据。
    static let relayBase = "%s"

    /// 把播放地址包成中转地址；已经是中转地址、非 http(s) 的一律原样返回。
    static func relayed(_ source: MediaSource) -> MediaSource {
        let abs = source.url.absoluteString
        guard abs.hasPrefix("http://") || abs.hasPrefix("https://") else { return source }
        guard !abs.hasPrefix(relayBase) else { return source }

        var components = URLComponents(string: relayBase)
        var items: [URLQueryItem] = [URLQueryItem(name: "u", value: abs)]
        if let referer = source.headers.first(where: {
            $0.key.caseInsensitiveCompare("Referer") == .orderedSame
        })?.value, !referer.isEmpty {
            items.append(URLQueryItem(name: "r", value: referer))
        }
        components?.queryItems = items
        guard let relayURL = components?.url else { return source }
        // 头交给中转处理，两边都设会打架
        return MediaSource(url: relayURL, headers: [:], quality: source.quality)
    }
''' % RELAY_BASE


def wire_audio_relay(src):
    """把 mediaSource() 的返回值全部经自建中转，解决「有地址也播不了」。"""
    path = os.path.join(src, "sonnets", "Services", "PluginManager.swift")
    if not os.path.isfile(path):
        info("PluginManager.swift not found, skip relay")
        return

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    if "static func relayed(" in text:
        info("audio relay already wired")
        return

    old = """                let headers = object["headers"]?.objectValue?.reduce(into: [String: String]()) { result, entry in
                    if let value = entry.value.stringValue { result[entry.key] = value }
                } ?? [:]
                return MediaSource(url: url, headers: headers, quality: quality)
            }
        }
        if let urlString = directURL(for: item, quality: quality), let url = URL(string: urlString) {
            return MediaSource(url: url, headers: [:], quality: quality)
        }"""

    new = """                let headers = object["headers"]?.objectValue?.reduce(into: [String: String]()) { result, entry in
                    if let value = entry.value.stringValue { result[entry.key] = value }
                } ?? [:]
                return Self.relayed(MediaSource(url: url, headers: headers, quality: quality))
            }
        }
        if let urlString = directURL(for: item, quality: quality), let url = URL(string: urlString) {
            return Self.relayed(MediaSource(url: url, headers: [:], quality: quality))
        }"""

    if old not in text:
        sys.stderr.write("[patch] WARNING: mediaSource return block not found; relay NOT wired\n")
        return

    text = text.replace(old, new, 1)

    anchor = "    func mediaSource(for item: MusicItem, quality: AudioQuality) async throws -> MediaSource {"
    if anchor in text:
        text = text.replace(anchor, RELAY_HELPER + "\n" + anchor, 1)
    else:
        sys.stderr.write("[patch] WARNING: mediaSource anchor missing\n")
        return

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    info("audio relay wired -> %s" % RELAY_BASE)


def bundle_plugins(src):
    """把 plugins/dist 里的 .js 打进 App，并在 PluginManager 里
       ① 只从白名单安装内置插件
       ② 每次启动清掉沙盒里不在白名单的旧插件（早期版本装进去的那些）"""
    if not os.path.isdir(PLUGIN_DIR):
        info("plugins/dist missing, skip bundled plugins")
        return 0

    dest = os.path.join(src, "sonnets", "BundledPlugins")
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    os.makedirs(dest, exist_ok=True)

    names = []
    count = 0
    for name in sorted(os.listdir(PLUGIN_DIR)):
        if not name.endswith(".js"):
            continue
        shutil.copyfile(os.path.join(PLUGIN_DIR, name), os.path.join(dest, name))
        names.append(name[:-3])  # 去掉 .js
        count += 1
    info("bundled %d plugin files -> sonnets/BundledPlugins/ (%s)"
         % (count, ", ".join(names)))

    names_literal = ",\n        ".join('"%s"' % n for n in names)

    install_src = '''    /// 允许存在的插件（内置白名单）。沙盒里不在这张表里的会被清掉。
    static let bundledPluginNames: Set<String> = [
        %s
    ]

    /// 把随包发布的插件装进沙盒（首次启动、无网络也能用）
    func installBundledPlugins() async {
        // 先清掉历史遗留：早期版本把别的插件内置进过包，装上后就留在沙盒里了
        purgeStalePlugins()

        guard plugins.isEmpty, !isWorking else { return }
        let bundled = (Bundle.main.urls(forResourcesWithExtension: "js", subdirectory: nil) ?? [])
            .filter { Self.bundledPluginNames.contains($0.deletingPathExtension().lastPathComponent) }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
        guard !bundled.isEmpty else { return }
        isWorking = true
        var failures: [String] = []
        for (index, url) in bundled.enumerated() {
            statusMessage = String(
                format: String(localized: "正在安装内置插件（%%d/%%d）"),
                index + 1,
                bundled.count
            )
            do {
                guard let data = try? Data(contentsOf: url),
                      let code = String(data: data, encoding: .utf8) else { continue }
                _ = try await installPlugin(code: code, sourceURL: nil)
            } catch {
                failures.append("\\(url.lastPathComponent)：\\(error.localizedDescription)")
            }
        }
        isWorking = false
        statusMessage = ""
        if !failures.isEmpty { lastError = failures.joined(separator: "\\n") }
    }

    /// 删掉白名单之外的插件（文件 + 记录 + 运行时）
    private func purgeStalePlugins() {
        let stale = plugins.filter { !Self.bundledPluginNames.contains($0.platformIdentifier) }
        guard !stale.isEmpty else { return }
        for p in stale {
            runtimes[p.id] = nil
            try? fileManager.removeItem(at: pluginsDirectory.appending(path: p.localFilename))
        }
        plugins.removeAll { !Self.bundledPluginNames.contains($0.platformIdentifier) }
        if let sel = selectedPluginID, !plugins.contains(where: { $0.id == sel }) {
            selectedPluginID = plugins.first(where: \\.enabled)?.id
        }
        persistPlugins()
    }

''' % names_literal

    path = os.path.join(src, "sonnets", "Services", "PluginManager.swift")
    if not os.path.isfile(path):
        info("PluginManager.swift not found, skip bundled install hook")
        return count

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    # 幂等：先移除旧版注入的 installBundledPlugins 块
    text = re.sub(
        r"    /// 随包发布的内置插件文件名[^\n]*\n.*?\n    }\n\n(?=    func bootstrap)",
        "",
        text,
        flags=re.S,
    )
    text = re.sub(
        r"    static let bundledPluginNames: Set<String> = \[.*?\n    \]\n\n",
        "",
        text,
        flags=re.S,
    )
    text = re.sub(
        r"    /// 把随包发布的插件装进沙盒.*?\n    }\n\n(?=    func bootstrap)",
        "",
        text,
        flags=re.S,
    )

    marker = "    func bootstrap() async {"
    if marker in text:
        text = text.replace(marker, install_src + marker, 1)
    else:
        info("bootstrap() marker not found; bundled hook not injected")

    if "await installBundledPlugins()" not in text:
        text = re.sub(
            r"(func bootstrap\(\) async \{\n)(\s*guard plugins\.isEmpty, !isWorking else \{ return \})",
            r"\1        await installBundledPlugins()\n        if !plugins.isEmpty { return }\n\2",
            text,
            count=1,
        )

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    info("bootstrap() installs bundled plugins first; stale plugins purged on launch")
    return count


def download_error_diagnostics(src):
    """网络源拿到的如果是 HTML 错误页或空内容，给出可读原因，
    别让用户只看到「插件无法解析」。"""
    path = os.path.join(src, "sonnets", "Services", "PluginManager.swift")
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    helper = '''    /// 抓到的如果是 HTML（CDN 被劫持 / 返回错误页），换成可读的提示
    private func describeParseFailure(_ data: Data) -> String {
        let head = String(decoding: data.prefix(400), as: UTF8.self)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let lower = head.lowercased()
        if lower.hasPrefix("<!doctype") || lower.hasPrefix("<html") {
            return String(localized: "服务器返回了网页而不是插件列表（可能被网络劫持或该地址不可达），请换一个镜像地址")
        }
        if head.isEmpty {
            return String(localized: "服务器返回了空内容，请检查网络或换一个镜像地址")
        }
        return String(localized: "返回内容不是有效的插件列表")
    }

'''
    if "func describeParseFailure" not in text:
        marker = "    private func looksLikeJavaScript(_ data: Data) -> Bool {"
        if marker in text:
            text = text.replace(marker, helper + marker, 1)

    # looksLikeJavaScript 原实现只看前 300 字节有没有 "module.exports"，
    # 一旦索引的 desc 文案里出现这个词，JSON 就会被当成 JS 解析，报
    # "Unexpected token ':'"。改成：以 { 或 [ 开头的先当 JSON 处理。
    old_detect = '''    private func looksLikeJavaScript(_ data: Data) -> Bool {
        let prefix = String(decoding: data.prefix(300), as: UTF8.self)
        return prefix.contains("module.exports") || prefix.contains("Object.defineProperty(exports")
    }'''
    new_detect = '''    private func looksLikeJavaScript(_ data: Data) -> Bool {
        let prefix = String(decoding: data.prefix(300), as: UTF8.self)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        // 以 { 或 [ 开头的一律当 JSON（索引/清单），别再被 desc 里的字样误导
        if prefix.hasPrefix("{") || prefix.hasPrefix("[") { return false }
        return prefix.contains("module.exports") || prefix.contains("Object.defineProperty(exports")
    }'''
    if old_detect in text:
        text = text.replace(old_detect, new_detect, 1)

    old = "        let descriptors = try parseSource(data: data, baseURL: url)"
    new = """        let descriptors: [PluginSourceDescriptor]
        do {
            descriptors = try parseSource(data: data, baseURL: url)
        } catch {
            throw PluginRuntimeError.invalidPlugin(describeParseFailure(data))
        }"""
    if old in text:
        text = text.replace(old, new, 1)

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    info("parse failure now reports HTML / empty-body causes")


def rename_app(src):
    """把显示名改成 MJ。

    只改 CFBundleDisplayName（+ 两套 InfoPlist.strings）：
    iOS 桌面图标名优先读 CFBundleDisplayName，读不到才回退 CFBundleName。
    CFBundleName 用的是 $(PRODUCT_NAME)=sonnets，和 CFBundleExecutable 指向的
    可执行文件名一致，动它会导致启动失败，所以保留不动。"""
    plist = os.path.join(src, "sonnets", "AppInfo.plist")
    if os.path.isfile(plist):
        with open(plist, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        text = re.sub(
            r"(<key>CFBundleDisplayName</key>\s*<string>)[^<]*(</string>)",
            r"\g<1>%s\g<2>" % APP_DISPLAY_NAME,
            text,
        )
        with open(plist, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        info("display name -> %s (CFBundleDisplayName)" % APP_DISPLAY_NAME)

    for lproj in ("zh-Hans.lproj", "en.lproj"):
        p = os.path.join(src, "sonnets", lproj, "InfoPlist.strings")
        if not os.path.isfile(p):
            continue
        with open(p, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        text = re.sub(
            r'"CFBundleDisplayName"\s*=\s*"[^"]*"\s*;',
            '"CFBundleDisplayName" = "%s";' % APP_DISPLAY_NAME,
            text,
        )
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        info("display name -> %s (%s)" % (APP_DISPLAY_NAME, lproj))


FORBIDDEN_PATTERNS = [
    r"\.tabBarMinimizeBehavior\s*\(",
    r"\.tabViewBottomAccessory\s*\(",
    r"\.tabViewBottomAccessoryPlacement",
    r"\.glassEffect\w*\s*\(",
    r"GlassEffectContainer\s*\(",
]


def assert_upstream_apis(src):
    offenders = []
    for root, _dirs, files in os.walk(os.path.join(src, "sonnets")):
        for name in files:
            if not name.endswith(".swift"):
                continue
            full = os.path.join(root, name)
            with open(full, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
            for idx, line in enumerate(lines):
                for pat in FORBIDDEN_PATTERNS:
                    if not re.search(pat, line):
                        continue
                    window = "".join(lines[max(0, idx - 25) : idx + 1])
                    if "available(iOS 26" not in window:
                        offenders.append(
                            "%s:%d %s"
                            % (os.path.relpath(full, src), idx + 1, line.strip())
                        )
    if offenders:
        sys.stderr.write("[patch] WARNING: iOS 26 API without a guard:\n")
        for item in offenders[:20]:
            sys.stderr.write("  %s\n" % item)
    else:
        info("availability check ok (all iOS 26 APIs are guarded)")


def main():
    if len(sys.argv) < 3:
        die("usage: patch.py <src_dir> <min_ios>")
    src = os.path.abspath(sys.argv[1])
    min_ios = sys.argv[2]

    try:
        min_float = float(min_ios)
    except ValueError:
        die("min_ios is not a number: %r" % min_ios)
    if min_float < MIN_SUPPORTED:
        die(
            "min_ios %s < %.1f: upstream uses the iOS 18-only SwiftUI "
            "Tab(_:systemImage:value:) API; use 18.0 or higher"
            % (min_ios, MIN_SUPPORTED)
        )

    proj = os.path.join(src, "sonnets.xcodeproj", "project.pbxproj")
    if not os.path.isfile(proj):
        die("project.pbxproj not found at %s" % proj)

    patch_pbxproj(proj, min_ios)
    ensure_shared_scheme(src)
    strip_icon_appearances(src)
    upgrade_availability_guards(src)
    patch_plugin_source(src)
    download_error_diagnostics(src)
    bundle_plugins(src)
    wire_audio_relay(src)
    rename_app(src)
    assert_upstream_apis(src)
    info("done")


if __name__ == "__main__":
    main()
