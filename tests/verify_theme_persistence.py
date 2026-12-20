#!/usr/bin/env python3
"""深色模式切换回归校验（静态源码检查，无需 Android/Gradle 环境）。

背景：Manifest 把 MainActivity 的 theme 硬编码为浅色 Theme.Cleaner；
若主题只在 applyTheme() 里 setTheme 后 recreate()，重建出的新 Activity
会再次套用 Manifest 的浅色主题，且实例字段重新初始化为 false——深色模式
开关形同虚设。主题必须在 onCreate 的 setContentView 之前、依据持久化状态
设置，切换状态也要落盘。

用法：python3 tests/verify_theme_persistence.py [MainActivity.kt]
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = (
    pathlib.Path(sys.argv[1])
    if len(sys.argv) > 1
    else ROOT / "app/src/main/kotlin/com/cleaner/app/MainActivity.kt"
)
CI = ROOT / ".github/workflows/android-ci.yml"
code = SRC.read_text(encoding="utf-8")


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("OK:", msg)


def method_body(name):
    """截取方法体（按花括号配平，忽略字符串/注释里的简单括号）。"""
    m = re.search(r"\b(?:private |override )*fun " + re.escape(name) + r"\s*\(", code)
    assert m, f"未找到方法 {name}"
    start = code.find("{", m.end())
    assert start != -1
    depth = 0
    for i in range(start, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return code[start + 1 : i]
    raise AssertionError(f"方法 {name} 花括号不配平")


# 1) 主题必须在 onCreate 最早阶段设置，且按持久化状态二选一
on_create = method_body("onCreate")
set_theme = on_create.find("setTheme(")
super_call = on_create.find("super.onCreate(")
content_view = on_create.find("setContentView(")
check(set_theme != -1, "onCreate 中必须调用 setTheme")
check(
    super_call != -1 and set_theme < super_call,
    "setTheme 必须在 super.onCreate 之前（recreate 后仍生效）",
)
check(
    content_view != -1 and set_theme < content_view,
    "setTheme 必须在 setContentView 之前",
)
check(
    "isDarkMode" in on_create[set_theme : on_create.find("\n", set_theme)],
    "onCreate 必须用 isDarkMode 选择主题",
)
check(
    "Theme_Cleaner_Dark" in on_create and "Theme_Cleaner" in on_create,
    "onCreate 必须同时覆盖深色与浅色主题",
)

# 2) isDarkMode 必须持久化，不能是会被 recreate 重置的实例字段
check(
    not re.search(r"private var isDarkMode\s*=\s*(true|false)", code),
    "isDarkMode 不能初始化为普通实例字段（recreate 会丢失）",
)
check(
    re.search(r"private var isDarkMode\s*:\s*Boolean", code) and "get()" in code,
    "isDarkMode 必须有自定义 getter",
)
check(
    "getSharedPreferences" in code and "putBoolean" in code,
    "isDarkMode 必须通过 SharedPreferences 读写持久化状态",
)
check("isDarkMode = !isDarkMode" in code, "菜单切换仍应翻转 isDarkMode")

# 3) applyTheme 只负责重建，主题设置集中在 onCreate
apply_theme = method_body("applyTheme")
check("recreate()" in apply_theme, "applyTheme 必须调用 recreate()")
check(
    "setTheme(" not in apply_theme,
    "applyTheme 不应再调用 setTheme（新建 Activity 会套用 Manifest 浅色主题）",
)

# 4) CI 必须真正运行本脚本（不能 continue-on-error 吞掉）
ci = CI.read_text(encoding="utf-8")
check("verify_theme_persistence.py" in ci, "CI 必须运行主题回归校验")
blocks = re.split(r"(?=^ +- name:)", ci, flags=re.MULTILINE)
theme_blocks = [b for b in blocks if "verify_theme_persistence.py" in b]
check(bool(theme_blocks), "CI 中存在运行主题校验的步骤")
check(
    all("continue-on-error" not in b for b in theme_blocks),
    "主题回归校验不能被 continue-on-error 吞掉",
)

print("PASS: 深色模式主题持久化校验全部通过")
