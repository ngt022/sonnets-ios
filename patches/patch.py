#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch upstream `deepinerrrr/sonnets` for an unsigned CI build.

做了什么（全部幂等，重复跑不会叠加）：
1. 部署目标 IPHONEOS_DEPLOYMENT_TARGET 从 26.x 降到 MIN_IOS（默认 18.0）
2. 删掉 DEVELOPMENT_TEAM（上游是作者自己的 4GZ5H8SQ5W，留着会让 xcodebuild 去要证书）
3. 把 CODE_SIGN_STYLE 改成 Manual、关掉自动签名
4. PRODUCT_BUNDLE_IDENTIFIER 换成中性的 com.sideload.sonnets
5. 关闭 ENABLE_USER_SCRIPT_SANDBOXING（避免个别 $() 脚本阶段被沙箱挡）
6. 校验：MIN_IOS < 18 直接报错退出（代码里用了 iOS 18 才有的 Tab(_:systemImage:value:)）
"""
import os
import re
import sys

MIN_SUPPORTED = 18.0
BUNDLE_ID = "com.sideload.sonnets"


def die(msg: str) -> None:
    sys.stderr.write("[patch] ERROR: %s\n" % msg)
    sys.exit(1)


def patch_pbxproj(path: str, min_ios: str) -> None:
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

    # 2) kill DEVELOPMENT_TEAM
    text = re.sub(r"\n\s*DEVELOPMENT_TEAM\s*=\s*[A-Za-z0-9]+\s*;", "", text)

    # 3) manual signing
    text = re.sub(
        r"CODE_SIGN_STYLE\s*=\s*Automatic\s*;",
        "CODE_SIGN_STYLE = Manual;",
        text,
    )

    # 4) neutral bundle id
    text = re.sub(
        r"PRODUCT_BUNDLE_IDENTIFIER\s*=\s*[A-Za-z0-9_.\-]+\s*;",
        "PRODUCT_BUNDLE_IDENTIFIER = %s;" % BUNDLE_ID,
        text,
    )

    # 5) user script sandboxing
    text = re.sub(
        r"ENABLE_USER_SCRIPT_SANDBOXING\s*=\s*YES\s*;",
        "ENABLE_USER_SCRIPT_SANDBOXING = NO;",
        text,
    )

    if text == original:
        sys.stderr.write("[patch] pbxproj unchanged (already patched?)\n")

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("[patch] patched %s -> iOS %s, bundle %s" % (path, min_ios, BUNDLE_ID))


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


def ensure_shared_scheme(src: str) -> None:
    """上游没提交 shared scheme，CI 里 `-scheme` 找不到目标；这里补一个。"""
    proj_name = "sonnets.xcodeproj"
    pbx = os.path.join(src, proj_name, "project.pbxproj")
    with open(pbx, "r", encoding="utf-8") as fh:
        text = fh.read()

    # PBXNativeTarget 段的 UUID + name
    m = re.search(
        r"([0-9A-F]{24})\s*/\*\s*(\w+)\s*\*/\s*=\s*\{\s*isa = PBXNativeTarget;",
        text,
    )
    if not m:
        die("cannot locate PBXNativeTarget in pbxproj")
    blueprint, target_name = m.group(1), m.group(2)
    print("[patch] native target %s = %s" % (target_name, blueprint))

    scheme = SCHEME_TEMPLATE.format(
        blueprint=blueprint, name=target_name, project=proj_name
    )
    scheme_dir = os.path.join(src, proj_name, "xcshareddata", "xcschemes")
    os.makedirs(scheme_dir, exist_ok=True)
    scheme_path = os.path.join(scheme_dir, target_name + ".xcscheme")
    with open(scheme_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(scheme)
    print("[patch] wrote shared scheme %s" % scheme_path)


def assert_upstream_apis(src: str) -> None:
    """确认上游仍然只依赖 iOS 18 以内的 API（若上游升级了，这里会先报警）。"""
    forbidden = [
        r"\.tabBarMinimizeBehavior\s*\(",
        r"\.tabViewBottomAccessory\s*\(",
        r"\.glassEffect\w*\s*\(",
        r"GlassEffectContainer\s*\(",
        r"\.tabViewBottomAccessoryPlacement",
    ]
    offenders = []
    for root, _dirs, files in os.walk(os.path.join(src, "sonnets")):
        for name in files:
            if not name.endswith(".swift"):
                continue
            full = os.path.join(root, name)
            with open(full, "r", encoding="utf-8") as fh:
                lines = fh.readlines()
            for idx, line in enumerate(lines):
                for pat in forbidden:
                    if not re.search(pat, line):
                        continue
                    window = "".join(lines[max(0, idx - 25): idx + 1])
                    if "available(iOS 26" not in window:
                        offenders.append(
                            "%s:%d %s" % (os.path.relpath(full, src), idx + 1, line.strip())
                        )
    if offenders:
        sys.stderr.write("[patch] WARNING: iOS 26 API without availability guard:\n")
        for item in offenders[:20]:
            sys.stderr.write("  %s\n" % item)
    else:
        print("[patch] availability check ok (all iOS 26 APIs are guarded)")


def main() -> None:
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
            "min_ios %s < %.1f: upstream uses iOS 18-only SwiftUI Tab API; "
            "use 18.0 or higher" % (min_ios, MIN_SUPPORTED)
        )

    proj = os.path.join(src, "sonnets.xcodeproj", "project.pbxproj")
    if not os.path.isfile(proj):
        die("project.pbxproj not found at %s" % proj)

    patch_pbxproj(proj, min_ios)
    ensure_shared_scheme(src)
    assert_upstream_apis(src)
    print("[patch] done")


if __name__ == "__main__":
    main()
