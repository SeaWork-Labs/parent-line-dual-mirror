#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双镜速览算分器（确定性）

把 20 道速览题（四轴 × 5 题，每题 0-2 分）换算成：
  - 四轴得分（0-10）与阶位（1-5）
  - 双镜坐标
  - 主错位类型（A-G，按固定优先级只输出一个）
  - 建议路径（A/B/C/维护）

设计原则：
  1. 算分必须确定性 —— 同一组答案永远得到同一结果，不交给模型"估"。
  2. 缺题按剩余题数等比折算，不静默补 0。
  3. 只报一个主错位，避免一次抛给家长一堆问题。

用法：
  python3 score_dual_mirror.py --input answers.json
  python3 score_dual_mirror.py --demo
  python3 score_dual_mirror.py --selftest

answers.json 结构：
  {"child_smile": [2,1,1,0,1], "child_stage": [...], "parent_mind": [...], "family_system": [...]}
  每轴 5 个整数，取值 0/1/2；某项不了解可写 null（按折算处理）。
"""
import argparse
import json
import sys

AXES = [
    ("child_smile", "孩子 SMILE 成熟度",
     ["依赖启动期", "秩序成形期", "内化自律期", "自驱整合期", "自我进化期"]),
    ("child_stage", "孩子成长阶段",
     ["扎根", "破土", "生长", "绽放", "成林"]),
    ("parent_mind", "家长心智成熟度",
     ["魔幻心智", "以我为尊", "规范主导", "自主导向", "内观自变"]),
    ("family_system", "家庭系统阶段",
     ["情绪缠绕期", "权威管控期", "结构平衡期", "协同共育期", "韧性生态期"]),
]

# 统一阈值：0-2 → 1 阶；3-4 → 2 阶；5-7 → 3 阶；8-9 → 4 阶；10 → 5 阶
BANDS = [(2, 1), (4, 2), (7, 3), (9, 4), (10, 5)]


def level_of(score):
    """0-10 分 → 1-5 阶"""
    if not 0 <= score <= 10:
        raise ValueError("轴得分必须在 0-10 之间，收到 %r" % (score,))
    for upper, lv in BANDS:
        if score <= upper:
            return lv
    return 5


def axis_score(answers):
    """单轴 5 题 → (折算后 0-10 分, 已答题数, 跳题数)"""
    if len(answers) != 5:
        raise ValueError("每轴必须 5 题，收到 %d 题" % len(answers))
    valid = [a for a in answers if a is not None]
    for a in valid:
        if a not in (0, 1, 2):
            raise ValueError("单题分值只能是 0/1/2 或 null，收到 %r" % (a,))
    if not valid:
        raise ValueError("该轴全部题目为 null，无法计分")
    raw = sum(valid)
    skipped = 5 - len(valid)
    if skipped:
        score = int(round(raw / (2 * len(valid)) * 10))
    else:
        score = raw
    return score, len(valid), skipped


def judge(c):
    """四轴坐标 → 主错位。按 A→B→C→D→F→E→G 固定优先级，只返回一个。"""
    smile, stage = c["child_smile"]["level"], c["child_stage"]["level"]
    mind, system = c["parent_mind"]["level"], c["family_system"]["level"]

    if mind >= 4 and system <= 2:
        return ("A", "个人先进 / 家庭滞后",
                "你的认知已经走在前面，卡住的是家庭这套系统",
                "先建夫妻联盟，再谈孩子")
    if mind <= 2 and system >= 3:
        return ("B", "系统稳定 / 理念滞后",
                "家里的流程是稳的，但你的判断标准还在旧版本",
                "家长心智升级")
    if system <= 2 and smile <= 2:
        return ("C", "土壤与发动机同时熄火",
                "先稳土壤，现在动孩子层面只会更对抗",
                "家庭情绪与规则")
    if stage >= 2 and smile <= 2 and system >= 3:
        return ("D", "自主需求上升 vs 能力未跟上",
                "他要自己说了算，但还不会自己管自己",
                "结构内放权 + 自我管理训练")
    if mind >= 4 and system >= 3 and smile <= 2:
        return ("F", "容器好但孩子未启动",
                "土壤不缺，缺的是启动方式",
                "孩子自我管理 + 资源整合")
    if system >= 3 and smile >= 3:
        return ("E", "黄金组合",
                "系统在托着你，重点是别乱动",
                "维护 + 向自我进化跃迁")
    return ("G", "普遍低位",
            "不是某一处坏了，是整套都还在低阶运转",
            "家长镜先动一件事（4 周）")


PATH_OF = {
    "A": "路径 A · 系统滞后型",
    "B": "路径 B · 理念滞后型",
    "C": "路径 A · 系统滞后型",
    "D": "路径 C · 启动不足型",
    "E": "维护型（每 8 周复测）",
    "F": "路径 C · 启动不足型",
    "G": "路径 A · 系统滞后型",
}


def score(answers):
    coord = {}
    for key, name, stages in AXES:
        if key not in answers:
            raise ValueError("缺少轴：%s" % key)
        s, answered, skipped = axis_score(answers[key])
        lv = level_of(s)
        coord[key] = {
            "name": name,
            "score": s,
            "max": 10,
            "level": lv,
            "stage": stages[lv - 1],
            "answered": answered,
            "skipped": skipped,
        }
    code, kind, conclusion, action = judge(coord)
    return {
        "coordinates": coord,
        "mismatch": {
            "code": code,
            "type": kind,
            "conclusion": conclusion,
            "action": action,
            "path": PATH_OF[code],
        },
        "retest_after_weeks": 4,
    }


DEMO = {
    "child_smile": [1, 1, 0, 1, 1],
    "child_stage": [1, 1, 1, 0, 0],
    "parent_mind": [1, 1, 2, 1, 1],
    "family_system": [0, 1, 1, 0, 1],
}


def selftest():
    cases = []

    def levels(answers):
        """由同一套阈值推出期望阶位，避免测试用例里手算错"""
        return [level_of(axis_score(answers[k])[0]) for k, _, _ in AXES]

    def add(name, answers, want_code, want_levels=None):
        r = score(answers)
        got = [r["coordinates"][k]["level"] for k, _, _ in AXES]
        exp_levels = want_levels if want_levels is not None else levels(answers)
        ok = r["mismatch"]["code"] == want_code and got == exp_levels
        cases.append((name, ok, want_code, r["mismatch"]["code"], exp_levels, got))

    # 全 0 分：按 A→B→C→…→G 的固定优先级，先命中 C（土壤与发动机同时熄火），
    # 不会落到兜底 G。这是有意为之：全低时最该说的是"先稳土壤"。
    add("全 0 分 → C（双熄火优先于兜底）",
        {k: [0, 0, 0, 0, 0] for k, _, _ in AXES}, "C")
    add("全满分 → 黄金组合 E",
        {k: [2, 2, 2, 2, 2] for k, _, _ in AXES}, "E")
    add("家长心智高 + 系统低 → A",
        {"child_smile": [1, 1, 1, 1, 1], "child_stage": [1, 1, 1, 1, 1],
         "parent_mind": [2, 2, 2, 1, 1], "family_system": [1, 1, 0, 0, 0]}, "A")
    add("家长心智低 + 系统高 → B",
        {"child_smile": [1, 1, 1, 1, 1], "child_stage": [1, 1, 1, 1, 1],
         "parent_mind": [0, 1, 0, 1, 0], "family_system": [2, 2, 1, 1, 1]}, "B")
    add("自主抬头但能力未跟上 → D",
        {"child_smile": [1, 1, 1, 1, 0], "child_stage": [1, 1, 1, 1, 1],
         "parent_mind": [1, 1, 1, 1, 2], "family_system": [1, 1, 1, 1, 2]}, "D")
    add("容器好但孩子未启动 → F",
        {"child_smile": [0, 0, 1, 0, 1], "child_stage": [0, 0, 1, 0, 1],
         "parent_mind": [2, 2, 1, 1, 2], "family_system": [1, 1, 1, 1, 2]}, "F")
    add("三轴都中位、无显著落差 → G",
        {"child_smile": [0, 1, 0, 0, 0], "child_stage": [0, 0, 0, 0, 1],
         "parent_mind": [1, 1, 2, 1, 1], "family_system": [1, 1, 1, 1, 1]}, "G")

    # 跳题折算：4 题得 6 分（满分 8）→ 折算 8 分 → 4 阶
    r = score({"child_smile": [2, 2, 2, None, 0], "child_stage": [1, 1, 1, 1, 1],
               "parent_mind": [1, 1, 1, 1, 1], "family_system": [1, 1, 1, 1, 1]})
    ok = r["coordinates"]["child_smile"]["score"] == 8 and r["coordinates"]["child_smile"]["skipped"] == 1
    cases.append(("跳题等比折算", ok, 8, r["coordinates"]["child_smile"]["score"], "-", "-"))

    # 边界：4 分仍是 2 阶，5 分进 3 阶
    for sc, want, label in [(4, 2, "4 分 → 2 阶"), (5, 3, "5 分 → 3 阶"), (9, 4, "9 分 → 4 阶"), (10, 5, "10 分 → 5 阶")]:
        got = level_of(sc)
        cases.append((label, got == want, want, got, "-", "-"))

    # 非法输入必须报错，不能静默通过
    for bad, label in [
        ({"child_smile": [0, 0, 0, 0], "child_stage": [1] * 5, "parent_mind": [1] * 5, "family_system": [1] * 5}, "题数不足应报错"),
        ({"child_smile": [3, 0, 0, 0, 0], "child_stage": [1] * 5, "parent_mind": [1] * 5, "family_system": [1] * 5}, "越界分值应报错"),
        ({"child_smile": [None] * 5, "child_stage": [1] * 5, "parent_mind": [1] * 5, "family_system": [1] * 5}, "全 null 应报错"),
        ({"child_smile": [1] * 5, "child_stage": [1] * 5, "parent_mind": [1] * 5}, "缺轴应报错"),
    ]:
        try:
            score(bad)
            cases.append((label, False, "raise", "no-raise", "-", "-"))
        except (ValueError, KeyError):
            cases.append((label, True, "raise", "raise", "-", "-"))

    failed = 0
    for name, ok, want, got, wl, gl in cases:
        print(("  PASS  " if ok else "  FAIL  ") + name +
              ("" if ok else "   want=%s got=%s %s %s" % (want, got, wl, gl)))
        failed += 0 if ok else 1
    print("\n%d / %d 通过" % (len(cases) - failed, len(cases)))
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description="双镜速览算分器")
    ap.add_argument("--input", help="answers.json 路径")
    ap.add_argument("--demo", action="store_true", help="跑一组示例答案")
    ap.add_argument("--selftest", action="store_true", help="跑内置用例")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(selftest())

    data = DEMO if args.demo else None
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)
    if data is None:
        ap.print_help()
        sys.exit(2)

    print(json.dumps(score(data), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
