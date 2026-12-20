#!/usr/bin/env python3
"""删除保护的源码契约回归检查（不依赖 Android SDK / Gradle，CI 可直接跑）。

真正的逻辑验证由 app/src/test/kotlin/.../DuplicateGroupGuardTest.kt 的 JVM 单测
（gradle test）完成；这里保证适配器不会再绕过数据模型层的保护，且单测与依赖
不会被误删，属于轻量、可移植的门禁。

运行：python3 tests/test_deletion_guard.py
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = ROOT / "app/src/main/kotlin/com/cleaner/app/DuplicateGroup.kt"
ADAPTER = ROOT / "app/src/main/kotlin/com/cleaner/app/DuplicateGroupAdapter.kt"
BUILD = ROOT / "app/build.gradle"
UNIT_TEST = ROOT / "app/src/test/kotlin/com/cleaner/app/DuplicateGroupGuardTest.kt"


def check() -> list[str]:
    problems: list[str] = []
    model = MODEL.read_text(encoding="utf-8")
    adapter = ADAPTER.read_text(encoding="utf-8")

    if "fun setMarkedForDeletion(" not in model:
        problems.append("DuplicateGroup 缺少统一的删除标记入口 setMarkedForDeletion")
    if "files.count { !it.markedForDeletion } <= 1" not in model:
        problems.append("setMarkedForDeletion 未检查「最后一个保留文件」")
    if "group.setMarkedForDeletion(fileIndex, isChecked)" not in adapter:
        problems.append("适配器开关未走数据模型的保护入口")
    if "entry.markedForDeletion = isChecked" in adapter:
        problems.append("适配器仍在直接写 markedForDeletion，会绕过保护")
    if "!isChecked && fileIndex == 0" in adapter:
        problems.append("保留标记 chip 仍绑定 fileIndex == 0，非首项被保留时不会显示")
    if "switchDelete.isChecked = !isChecked" not in adapter:
        problems.append("保护拒绝后未把开关复位，UI 会与数据不一致")
    if "reverting = true" not in adapter or "if (reverting) return@setOnCheckedChangeListener" not in adapter:
        problems.append("开关复位未做重入保护，会再次触发监听器")
    if not UNIT_TEST.is_file():
        problems.append("缺少 JVM 回归单测 DuplicateGroupGuardTest.kt")
    if "testImplementation 'junit:junit:" not in BUILD.read_text(encoding="utf-8"):
        problems.append("app/build.gradle 缺少 JUnit 依赖，gradle test 不会执行单测")
    return problems


def main() -> int:
    problems = check()
    if problems:
        for p in problems:
            print(f"FAIL: {p}")
        print(f"删除保护契约检查失败（{len(problems)} 项）")
        return 1
    print("PASS: 删除保护契约检查通过（模型入口 / 适配器具名调用 / 开关复位 / JVM 单测与依赖）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
