#!/usr/bin/env python3
"""Inspect one USB Android device. Navigate only to an explicit, stable tab."""
import argparse
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

# Keep review, consent, publishing, account changes and free text out of this CLI.
TABS = frozenset(("首页", "我的", "我", "个人售卖", "搞副业", "出闲置",
                  "Home", "Profile", "Settings", "设置"))


class Stop(Exception):
    pass


def adb(*args):
    result = subprocess.run(["adb", *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=16, check=False)
    if result.returncode:
        raise Stop("ADB 调用失败。检查 USB 授权、设备数量和连接状态。")
    return result.stdout.decode("utf-8", "replace").strip()


def foreground(dump, package):
    # A mirrored phone may have a null focus on a virtual display.
    lines = [line.strip() for line in dump.splitlines()
             if "mCurrentFocus=" in line and not line.strip().endswith("=null")]
    if len(lines) != 1 or not re.search(r"\s" + re.escape(package) + r"/", lines[0]):
        raise Stop("前台应用不符或有多个活动窗口。请先核对手机。")
    return lines[0]


def parse(xml, package, label):
    start, end = xml.find("<hierarchy"), xml.rfind("</hierarchy>")
    if start < 0 or end < start or "<!DOCTYPE" in xml:
        raise Stop("界面树不可用，改用经授权的局部画面核对。")
    tree = ET.fromstring(xml[start:end+len("</hierarchy>")])
    matches = []
    for node in tree.iter("node"):
        a = node.attrib
        if a.get("package") != package or a.get("password") == "true":
            continue
        if label not in (a.get("text"), a.get("content-desc")):
            continue
        if a.get("enabled") != "true" or a.get("visible-to-user") == "false":
            continue
        m = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", a.get("bounds", ""))
        if m:
            x, y, right, bottom = map(int, m.groups())
            if x < right and y < bottom:
                matches.append((x, y, right, bottom, a.get("clickable") == "true"))
    return matches


def unique_tab(nodes):
    clickable = [n for n in nodes if n[-1]]
    if len(clickable) != 1:
        raise Stop("找不到唯一可点击的同名控件。")
    x, y, r, b, _ = clickable[0]
    if any(not (x <= a < c <= r and y <= d < e <= b) for a, d, c, e, _ in nodes):
        raise Stop("同名标签位于不同区域。")
    return ((x + r) // 2, (y + b) // 2)


def run(args):
    serial = adb("-d", "get-serialno")
    if not serial or serial == "unknown" or adb("-s", serial, "get-state") != "device":
        raise Stop("请只连接一台已授权的 USB 真机。")

    def shell(*words):
        return adb("-s", serial, "exec-out", *words)

    def guard():
        return foreground(shell("dumpsys", "window", "displays"), args.package)

    def observe(label):
        focus = guard()
        data = shell("uiautomator", "dump", "/dev/tty")
        if guard() != focus:
            raise Stop("观察期间窗口已变化。")
        return focus, parse(data, args.package, label)

    window, nodes = observe(args.label)
    if not args.tap:
        return {"matches": len(nodes), "clickable": sum(n[-1] for n in nodes)}
    if args.label not in TABS or not args.expect or args.expect == args.label:
        raise Stop("只支持指定导航标签，需要不同的 --expect 目标。")
    point = unique_tab(nodes)
    if observe(args.expect)[1]:
        raise Stop("预期标签已存在，无法用它验证跳转。")
    again, current = observe(args.label)
    if window != again or nodes != current or guard() != window:
        raise Stop("窗口或目标位置变化，已取消。")
    shell("input", "tap", str(point[0]), str(point[1]))
    time.sleep(0.7)
    if not observe(args.expect)[1]:
        raise Stop("未看到预期页面。请先核对，不自动重试。")
    return {"tap_sent": True, "expected_label_visible": True}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package")
    cli.add_argument("label")
    cli.add_argument("--tap", action="store_true", help="opt into one navigation tap")
    cli.add_argument("--expect", help="new label visible after the tap")
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", args.package) or not args.label.strip():
        cli.error("请输入有效的包名和非空标签。")
    try:
        print(json.dumps(run(args), ensure_ascii=False))
    except (Stop, OSError, subprocess.TimeoutExpired, ET.ParseError) as exc:
        print(str(exc) if isinstance(exc, Stop) else "读取失败，请人工核对。", file=sys.stderr)
        if args.tap:
            print("不要自动重复点按。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
