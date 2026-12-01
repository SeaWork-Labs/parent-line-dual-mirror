#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双镜速览算分 · 集成测试

运行：python3 tests/test_integration.py
退出码：0 全通过；1 有失败。可直接接 CI。
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from score_dual_mirror import AXES, level_of, score  # noqa: E402

PASS = FAIL = 0
ERRORS = []


def eq(name, actual, expected):
    global PASS, FAIL
    if actual == expected:
        PASS += 1
        print("  PASS  %s" % name)
    else:
        FAIL += 1
        ERRORS.append("%s: 期望 %r, 实际 %r" % (name, expected, actual))
        print("  FAIL  %s: 期望 %r, 实际 %r" % (name, expected, actual))


def raises(name, fn):
    global PASS, FAIL
    try:
        fn()
        FAIL += 1
        ERRORS.append("%s: 未抛异常" % name)
        print("  FAIL  %s: 未抛异常" % name)
    except (ValueError, KeyError):
        PASS += 1
        print("  PASS  %s（正确报错）" % name)


def answers(smile, stage, mind, system):
    return {"child_smile": smile, "child_stage": stage,
            "parent_mind": mind, "family_system": system}


def main():
    print("== 阶位阈值边界 ==")
    for sc, want in [(0, 1), (2, 1), (3, 2), (4, 2), (5, 3), (7, 3), (8, 4), (9, 4), (10, 5)]:
        eq("%d 分 → %d 阶" % (sc, want), level_of(sc), want)
    raises("11 分越界", lambda: level_of(11))
    raises("-1 分越界", lambda: level_of(-1))

    print("== 四轴换算 ==")
    r = score(answers([2, 2, 2, 2, 2], [2, 2, 2, 2, 2], [2, 2, 2, 2, 2], [2, 2, 2, 2, 2]))
    eq("全满分四轴均为 10", [r["coordinates"][k]["score"] for k, _, _ in AXES], [10, 10, 10, 10])
    eq("全满分四轴均为 5 阶", [r["coordinates"][k]["level"] for k, _, _ in AXES], [5, 5, 5, 5])
    eq("全满分命中黄金组合 E", r["mismatch"]["code"], "E")
    eq("复测周期 4 周", r["retest_after_weeks"], 4)

    r = score(answers([0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]))
    eq("全零分命中双熄火 C", r["mismatch"]["code"], "C")
    eq("全零分阶位均为 1", [r["coordinates"][k]["level"] for k, _, _ in AXES], [1, 1, 1, 1])

    print("== 错位判定 ==")
    eq("A 个人先进/家庭滞后",
       score(answers([1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [2, 2, 2, 1, 1], [1, 1, 0, 0, 0]))["mismatch"]["code"], "A")
    eq("B 系统稳定/理念滞后",
       score(answers([1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [0, 1, 0, 1, 0], [2, 2, 1, 1, 1]))["mismatch"]["code"], "B")
    eq("D 自主超前/能力未跟上",
       score(answers([1, 1, 1, 1, 0], [1, 1, 1, 1, 1], [1, 1, 1, 1, 2], [1, 1, 1, 1, 2]))["mismatch"]["code"], "D")
    eq("F 容器好/孩子未启动",
       score(answers([0, 0, 1, 0, 1], [0, 0, 1, 0, 1], [2, 2, 1, 1, 2], [1, 1, 1, 1, 2]))["mismatch"]["code"], "F")
    eq("G 无显著落差兜底",
       score(answers([0, 1, 0, 0, 0], [0, 0, 0, 0, 1], [1, 1, 2, 1, 1], [1, 1, 1, 1, 1]))["mismatch"]["code"], "G")

    print("== 只报一个主错位 ==")
    r = score(answers([0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]))
    eq("mismatch 结构只有一个 code", len([r["mismatch"]["code"]]), 1)
    eq("mismatch 带 path 字段", bool(r["mismatch"].get("path")), True)

    print("== 跳题折算 ==")
    r = score(answers([2, 2, 2, None, 0], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1]))
    eq("4 题得 6 分折算为 8 分", r["coordinates"]["child_smile"]["score"], 8)
    eq("skipped 计数为 1", r["coordinates"]["child_smile"]["skipped"], 1)
    eq("answered 计数为 4", r["coordinates"]["child_smile"]["answered"], 4)

    print("== 非法输入必须报错 ==")
    raises("题数不足", lambda: score(answers([0, 0, 0, 0], [1] * 5, [1] * 5, [1] * 5)))
    raises("分值越界", lambda: score(answers([3, 0, 0, 0, 0], [1] * 5, [1] * 5, [1] * 5)))
    raises("整轴 null", lambda: score(answers([None] * 5, [1] * 5, [1] * 5, [1] * 5)))
    raises("缺轴", lambda: score({"child_smile": [1] * 5, "child_stage": [1] * 5, "parent_mind": [1] * 5}))

    print("\n%d 通过 / %d 失败" % (PASS, FAIL))
    if ERRORS:
        print("失败项：")
        for e in ERRORS:
            print("  - " + e)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
