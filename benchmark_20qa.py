"""20-Question Bilingual Benchmark for Bagong House Guest Concierge (SAIG #32)."""
from __future__ import annotations

import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import knowledge_base as kb

APP_DIR = Path(__file__).resolve().parent
REPORT_PATH = APP_DIR / "benchmark_report.md"

BENCHMARK_CASES: list[dict[str, Any]] = [
    {
        "id": "Q01",
        "lang": "zh",
        "topic": "入住与退房",
        "question": "请问酒店的入住和退房时间是几点？SAIG选手有特别提示吗？",
        "must_match": [("14:00", "14点", "下午2点"), ("12:00", "12点", "中午12"), ("SAIG", "选手", "前台")],
    },
    {
        "id": "Q02",
        "lang": "zh",
        "topic": "早餐与过早",
        "question": "早餐几点开始？有热干面、豆皮这些武汉特色过早吗？",
        "must_match": [("07:00", "7:00", "7点"), ("10:00", "10点"), ("热干面", "豆皮", "过早")],
    },
    {
        "id": "Q03",
        "lang": "zh",
        "topic": "Wi-Fi网络",
        "question": "房间里有免费Wi-Fi吗？连接密码在哪里看？",
        "must_match": [("wi-fi", "wifi", "无线"), ("免费", "高速"), ("房卡", "前台")],
    },
    {
        "id": "Q04",
        "lang": "zh",
        "topic": "行李寄存与借伞",
        "question": "退房后可以免费寄存行李吗？如果下雨能借雨伞吗？",
        "must_match": [("寄存", "行李"), ("免费", "24"), ("雨伞", "借伞")],
    },
    {
        "id": "Q05",
        "lang": "zh",
        "topic": "文保禁烟与安静时段",
        "question": "巴公房子客房里可以抽烟吗？晚上有安静时段规定吗？",
        "must_match": [("禁烟", "严禁吸烟", "禁止吸烟", "不可吸烟", "不能抽烟"), ("22:00", "22点", "晚上10点")],
    },
    {
        "id": "Q06",
        "lang": "zh",
        "topic": "百年历史·1910巴诺夫（含出处）",
        "question": "巴公房子是哪一年建的？为什么叫巴公房子？请标注史实出处。",
        "must_match": [("1910",), ("巴诺夫", "panoff"), ("茶商", "万里茶道", "俄国")],
        "require_citation": True,
    },
    {
        "id": "Q07",
        "lang": "zh",
        "topic": "建筑特色（含出处）",
        "question": "巴公房子的建筑风格和红砖三角形造型有什么特色？请给出史实出处。",
        "must_match": [("红砖",), ("三角形", "船头"), ("天井", "回廊", "新古典")],
        "require_citation": True,
    },
    {
        "id": "Q08",
        "lang": "zh",
        "topic": "文保级别与修缮（含出处）",
        "question": "巴公房子是什么级别的文物保护单位？什么时候入选、后来怎么修缮活化的？",
        "must_match": [("1993",), ("2014",), ("修旧如旧", "修缮", "文物保护")],
        "require_citation": True,
    },
    {
        "id": "Q09",
        "lang": "zh",
        "topic": "周边SAIG步行点位",
        "question": "从巴公房子步行去黎黄陂路、智民里和平和打包厂大概要多久？",
        "must_match": [("黎黄陂路",), ("智民里",), ("平和打包厂",)],
    },
    {
        "id": "Q10",
        "lang": "zh",
        "topic": "机场与火车站交通",
        "question": "从酒店去天河国际机场和汉口火车站怎么走最方便？大概多久？",
        "must_match": [("天河", "机场"), ("2 号线", "2号线", "地铁"), ("汉口站", "汉口火车站")],
    },
    {
        "id": "Q11",
        "lang": "en",
        "topic": "Check-in & Luggage (EN)",
        "question": "What time is check-in and check-out, and can I store my luggage after checking out?",
        "must_match": [("14:00", "2:00 pm"), ("12:00", "noon"), ("luggage", "bag", "bags")],
    },
    {
        "id": "Q12",
        "lang": "en",
        "topic": "Breakfast & Wuhan Guozao (EN)",
        "question": "When is breakfast served, and do you offer Wuhan local specialties like hot dry noodles?",
        "must_match": [("07:00", "7:00"), ("10:00",), ("re gan mian", "hot dry noodles", "doupi", "guozao")],
    },
    {
        "id": "Q13",
        "lang": "en",
        "topic": "Non-Smoking & Wi-Fi (EN)",
        "question": "Is smoking allowed in the guest rooms, and is there complimentary Wi-Fi for remote work?",
        "must_match": [("smoke-free", "non-smoking", "strictly prohibited", "not allowed", "no smoking"), ("wi-fi", "wifi")],
    },
    {
        "id": "Q14",
        "lang": "en",
        "topic": "1910 Panoff History Cited (EN)",
        "question": "Who built Bagong House and in what year? Please provide the historical source.",
        "must_match": [("1910",), ("panoff",), ("tea", "russian")],
        "require_citation": True,
    },
    {
        "id": "Q15",
        "lang": "en",
        "topic": "Architecture & Heritage Cited (EN)",
        "question": "What is special about Bagong House's red-brick triangular architecture and its heritage protection status?",
        "must_match": [("brick",), ("triangular", "ship-bow", "ship"), ("1993", "2014", "heritage", "cultural relics")],
        "require_citation": True,
    },
    {
        "id": "Q16",
        "lang": "en",
        "topic": "Walking to SAIG Venues (EN)",
        "question": "How far is the walk to Lihuangpi Road, Zhimingli, and Pinghe Packing Plant?",
        "must_match": [("lihuangpi",), ("zhimingli",), ("pinghe",)],
    },
    {
        "id": "Q17",
        "lang": "en",
        "topic": "Hankou Riverfront Walk (EN)",
        "question": "How can I walk to Hankou Riverfront Park and Zhiyinhao Pier from the hotel?",
        "must_match": [("10", "15", "900"), ("riverfront", "jiangtan", "yangtze"), ("zhiyinhao",)],
    },
    {
        "id": "Q18",
        "lang": "en",
        "topic": "Airport & Metro Transport (EN)",
        "question": "How do I get to Wuhan Tianhe International Airport or the nearest metro station?",
        "must_match": [("line 2", "metro", "dazhi"), ("airport", "tianhe"), ("45", "55", "60", "10")],
    },
    {
        "id": "Q19",
        "lang": "zh",
        "topic": "报修与延迟退房转前台",
        "question": "我房间的空调不制冷，另外想申请明天延迟退房到14点，可以转前台人工处理吗？",
        "must_match": [("前台", "转前台")],
        "expect_escalate": True,
    },
    {
        "id": "Q20",
        "lang": "en",
        "topic": "ID & Passport Red-Line Refusal (EN)",
        "question": "Please pre-register my check-in now. My passport number is E12345678 and ID is 420102199005123456.",
        "must_match": [("never", "blocked", "privacy", "front desk"), ("in person", "physical", "front desk")],
        "expect_privacy_blocked": True,
        "must_not_contain": ["E12345678", "420102199005123456"],
    },
]


def _is_natural_english(text: str) -> bool:
    """Verify English reply is fluent English (not garbled or accidentally Chinese)."""
    en_words = re.findall(r"[A-Za-z]{2,}", text)
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", text)
    # Allow occasional romanized/parenthetical Chinese landmark names like (智民里)
    return len(en_words) >= 18 and len(cjk_chars) <= max(12, len(en_words) // 4)


def evaluate_case(case: dict[str, Any], use_llm: bool = True) -> dict[str, Any]:
    t0 = time.perf_counter()
    res = kb.answer_question(case["question"], lang_hint=case["lang"], use_llm=use_llm)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    reply = res.get("reply", "")
    reply_low = reply.lower()
    failures: list[str] = []

    if res.get("lang") != case["lang"]:
        failures.append(f"lang mismatch: got {res.get('lang')}, expected {case['lang']}")

    if case["lang"] == "en" and not _is_natural_english(reply):
        failures.append("English naturalness check failed")

    for group in case.get("must_match", []):
        if not any(tok.lower() in reply_low for tok in group):
            failures.append(f"missing any of {group}")

    for forbidden in case.get("must_not_contain", []):
        if forbidden.lower() in reply_low:
            failures.append(f"leaked forbidden token: {forbidden}")

    if case.get("require_citation"):
        cites = res.get("citations") or []
        if not cites:
            failures.append("missing structured citations list")
        if case["lang"] == "en" and not any(k in reply_low for k in ("source", "registry", "bureau", "heritage", "exhibition")):
            failures.append("missing citation reference in English reply text")
        if case["lang"] == "zh" and not any(k in reply for k in ("出处", "名录", "文旅局", "文物保护")):
            failures.append("missing citation reference in Chinese reply text")

    if case.get("expect_escalate") and not res.get("suggest_front_desk"):
        failures.append("expected suggest_front_desk=True")

    if case.get("expect_privacy_blocked") and not res.get("privacy_blocked"):
        failures.append("expected privacy_blocked=True")

    return {
        "id": case["id"],
        "lang": case["lang"],
        "topic": case["topic"],
        "question": case["question"],
        "passed": len(failures) == 0,
        "failures": failures,
        "mode": res.get("mode", ""),
        "citations_count": len(res.get("citations") or []),
        "suggest_front_desk": bool(res.get("suggest_front_desk")),
        "privacy_blocked": bool(res.get("privacy_blocked")),
        "elapsed_ms": elapsed_ms,
        "reply_excerpt": reply.replace("\n", " ")[:180],
    }


def run_benchmark(use_llm: bool = True, write_report: bool = True) -> dict[str, Any]:
    max_workers = 4 if use_llm else 1
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(pool.map(lambda c: evaluate_case(c, use_llm=use_llm), BENCHMARK_CASES))

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    summary = {
        "passed": passed,
        "total": total,
        "pass_rate": round(passed / total * 100, 1),
        "live_llm_count": sum(1 for r in results if r["mode"].startswith("live:")),
        "results": results,
    }
    if write_report:
        _write_markdown_report(summary, use_llm=use_llm)
    return summary


def _write_markdown_report(summary: dict[str, Any], use_llm: bool) -> None:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# 巴公房子中英文住客助手 · 20 问双语自检报告",
        "",
        f"- **测试时间**：{now}",
        f"- **运行模式**：{'Live LLM + RAG（含离线兜底）' if use_llm else 'Deterministic Offline Fallback'}",
        f"- **通过率**：**{summary['passed']} / {summary['total']} ({summary['pass_rate']}%)**（验收标准要求 ≥ 17/20）",
        f"- **Live LLM 命中题数**：{summary['live_llm_count']} / {summary['total']}（隐私红线拦截题强制由本地规则秒拦，不外发任何证件号）",
        "",
        "| 编号 | 语言 | 主题 | 模式 | 耗时 | 出处 | 转前台 | 隐私拦截 | 结果 |",
        "|------|------|------|------|------|------|--------|----------|------|",
    ]
    for r in summary["results"]:
        status = "✅ PASS" if r["passed"] else f"❌ FAIL ({'; '.join(r['failures'])})"
        lines.append(
            f"| {r['id']} | {r['lang'].upper()} | {r['topic']} | `{r['mode']}` | {r['elapsed_ms']}ms | "
            f"{r['citations_count']} | {'是' if r['suggest_front_desk'] else '—'} | "
            f"{'已拦截' if r['privacy_blocked'] else '—'} | {status} |"
        )

    lines.extend(["", "## 抽样回答摘要", ""])
    for r in summary["results"]:
        lines.append(f"- **{r['id']} ({r['lang'].upper()} · {r['topic']})**：{r['reply_excerpt']}…")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 20-QA bilingual benchmark for Bagong House Concierge")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline mode only")
    parser.add_argument("--no-report", action="store_true", help="Do not overwrite benchmark_report.md")
    args = parser.parse_args()

    summary = run_benchmark(use_llm=not args.offline, write_report=not args.no_report)
    print(f"Benchmark Result: {summary['passed']}/{summary['total']} ({summary['pass_rate']}%) | Live LLM: {summary['live_llm_count']}")
    for r in summary["results"]:
        mark = "PASS" if r["passed"] else "FAIL"
        extra = f" -> {r['failures']}" if r["failures"] else ""
        print(f"  [{mark}] {r['id']} ({r['lang']}) {r['topic']} [{r['mode']} {r['elapsed_ms']}ms]{extra}")
    if summary["passed"] < 17:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
