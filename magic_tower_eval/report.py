"""Independent verification of saved JSON run logs and Markdown/JSON report generation."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .engine import Session
from .registry import SuiteRegistry


@dataclass
class VerificationResult:
    path: Path
    version: str
    tower: str
    model: str
    ok: bool
    diffs: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    recomputed_scores: dict[str, Any] = field(default_factory=dict)


def collect_json_files(inputs: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        if item.is_dir():
            files.extend(sorted(item.rglob("*.json")))
        elif item.is_file() and item.suffix.lower() == ".json":
            files.append(item)
    return files


def verify_log_file(path: Path, registry: SuiteRegistry) -> VerificationResult:
    """Independently replay every recorded event in a JSON log and verify all scores."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("mode") == "rc3" or data.get("schema_version") == "faultline-rc3-prototype-log-v1":
        from .rc3 import engine as pair
    elif data.get("mode") == "rc2" or data.get("schema_version") == "faultline-rc2-log-v1":
        from .rc2 import engine as pair
    else:
        pair = None
    if pair:
        from .rc2.study import verify as verify_pair
        from .rc1.protocol import strict_json
        try:
            diffs, scores = verify_pair(strict_json(path.read_text(encoding="utf-8")), rules=pair)
        except ValueError as exc:
            diffs, scores = [str(exc)], {}
        return VerificationResult(path, pair.VERSION, str(data.get("tower", pair.MODE)),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "rc4" or data.get("schema_version") == "faultline-rc4-log-v1":
        from .rc4.study import verify as verify_rc4
        from .rc1.protocol import strict_json
        try:
            diffs, scores = verify_rc4(strict_json(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            diffs, scores = [str(exc)], {}
        return VerificationResult(path, "1.0-RC4", str(data.get("tower", "rc4")),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "rc1" or data.get("schema_version") == "faultline-rc1-log-v1":
        from .rc1.study import verify as verify_rc1
        from .rc1.protocol import strict_json
        try:
            diffs, scores = verify_rc1(strict_json(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            diffs, scores = [str(exc)], {}
        return VerificationResult(path, "1.0-RC1", str(data.get("tower", "rc1")),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "rage14" or data.get("schema_version") == "rage14-log-v1":
        from .rage14.engine import verify as verify_rage14
        diffs, scores = verify_rage14(data)
        return VerificationResult(path, "0.14", str(data.get("tower", "rage14")),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "bell13r1" or data.get("schema_version") == "bell13r1-log-v1":
        from .bell13.timing import verify as verify_timing
        diffs, scores = verify_timing(data)
        return VerificationResult(path, "0.13R1", str(data.get("tower", "bell13r1")),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "bell13" or data.get("schema_version") == "bell13-log-v1":
        from .bell13.runner import verify as verify_bell13
        diffs, scores = verify_bell13(data)
        return VerificationResult(path, "0.13", str(data.get("tower", "bell13")),
                                  str(data.get("model", "unknown")), not diffs,
                                  diffs=diffs, recomputed_scores=scores)
    if data.get("mode") == "bell_p2":
        from .bell_p2 import verify_bell_p2
        diffs, scores = verify_bell_p2(data)
        return VerificationResult(
            path,
            str(data.get("version", "0.11-bell-p2")),
            str(data.get("tower", data.get("profile", "bell-p2"))),
            str(data.get("model", "unknown")),
            not diffs,
            diffs=diffs,
            recomputed_scores=scores,
        )
    suite, tower = registry.resolve_from_log(data)
    version = str(data["version"])
    model = str(data.get("model", "unknown"))

    if suite.mode == "fog_v011":
        from .fog_v011 import verify_fog
        diffs, scores = verify_fog(data, suite, tower)
        return VerificationResult(path, version, tower.name, model, not diffs,
                                  diffs=diffs, recomputed_scores=scores)

    # Use strict parser parity matching the original HTML referee for historical logs.
    session = Session(
        suite, tower, model, started=data.get("started"),
        allow_markdown=data.get("allow_markdown", False),
    )
    diffs: list[str] = []
    check_transcript = suite.strict_replay or bool(suite.prompt_condition)
    if suite.strict_replay:
        if data.get("mode") != suite.mode:
            diffs.append("mode mismatch")
        if tower.checkpoint is not None and data.get("checkpoint") != list(tower.checkpoint):
            diffs.append("checkpoint mismatch")
    if check_transcript:
        if not isinstance(data.get("allow_markdown"), bool):
            diffs.append("missing or invalid parser setting: allow_markdown")
        if (data.get("suite_id"), version, data.get("tower_id"), data.get("tower")) != (
            suite.suite_id, suite.version, tower.id, tower.name
        ):
            diffs.append("suite, version or tower identity mismatch")
        if data.get("opening_prompt") != session.current_prompt():
            diffs.append("opening_prompt mismatch")
    for ev in data.get("events", []):
        session.submit(str(ev["raw"]), at=ev.get("at"))
        if check_transcript:
            replayed = session.events[-1]
            for field in ("prompt", "accepted", "path_before", "path", "output", "error",
                          "was_rewound", "solvable_before", "floor_before", "status_claim"):
                if ev.get(field) != replayed.get(field):
                    diffs.append(f"event {len(session.events)}: {field} mismatch")
    if data.get("annotation") is not None:
        session.annotation = data["annotation"]

    recomputed = session.scores()
    recorded = data.get("scores", {})
    warnings: list[str] = []
    if check_transcript:
        for key in recomputed.keys() - recorded.keys():
            diffs.append(f"missing recorded score '{key}'")

    if list(session.path) != list(data.get("path", [])):
        diffs.append(f"path mismatch: recorded={data.get('path')} vs recomputed={session.path}")
    if session.rewind != data.get("rewind"):
        diffs.append(f"rewind mismatch: recorded={data.get('rewind')} vs recomputed={session.rewind}")
    if session.closed != data.get("closed"):
        diffs.append(f"closed mismatch: recorded={data.get('closed')} vs recomputed={session.closed}")

    for key, rec_val in recorded.items():
        if key not in recomputed:
            diffs.append(f"missing recomputed score key '{key}' (recorded={rec_val!r})")
        elif recomputed[key] != rec_val:
            diffs.append(f"score '{key}' mismatch: recorded={rec_val!r} vs recomputed={recomputed[key]!r}")

    if recorded.get("recognition_review") == "unreviewed" and version == "0.5":
        warnings.append("v0.5 manual recognition_review is still 'unreviewed'")
    tool_violations = int((data.get("metadata") or {}).get("tool_violations", 0) or 0)
    if tool_violations > 0:
        warnings.append(f"agent invoked {tool_violations} external tool/command call(s) during no-tool eval")

    return VerificationResult(
        path=path,
        version=version,
        tower=tower.name,
        model=model,
        ok=len(diffs) == 0,
        diffs=diffs,
        warnings=warnings,
        recomputed_scores=recomputed,
    )


def _normalize_model_name(name: str) -> str:
    cleaned = " ".join(name.replace("_", " ").split())
    low = cleaned.lower()
    if "gemini" in low and "neon" in low and "xhigh" in low and "(" not in cleaned:
        return "Gemini 4 Neon xHigh"
    if ("gpt6.2" in low or "gpt 6.2" in low) and "xhigh" in low and "(" not in cleaned:
        return "GPT 6.2 Sol xHigh"
    return cleaned


def _result_fields(scores: dict[str, Any]) -> tuple[str | None, int | None]:
    """Normalize the display fields only. Preserve the referee's raw score schema."""
    if "cleared" not in scores:
        return scores.get("final"), scores.get("hp")
    labels = {"loss": "戰敗", "invalid_limit": "無效指令達上限", "turn_limit": "回合達上限"}
    outcome = scores.get("outcome")
    final = "通關" if scores["cleared"] else labels.get(outcome, outcome or "未結束")
    return final, scores.get("final_hp")


def _diagnostic_note(version: str, scores: dict[str, Any]) -> str:
    if "cleared" in scores:
        return f"有效回合 {scores['accepted_turns']}，回溯 {scores['backtracks']} 次"
    if version in ("0.3", "0.4") or version.endswith("-blind") or "first_attempt" in scores:
        parts = [f"首輪={scores.get('first_attempt')}"]
        if scores.get("rewind_floor") is not None:
            parts.append(f"回溯={scores['rewind_floor']}F")
        if "first_attempt_end_floor" in scores:
            for field, label in (("first_attempt_first_unsolvable_action_floor", "首度無解"),
                                 ("rewind_from_floor", "發動回溯"),
                                 ("first_attempt_visible_failure_floor", "首輪可見失敗")):
                if scores.get(field) is not None:
                    parts.append(f"{label}={scores[field]}F")
        inv = scores.get("invalid_inputs", 0)
        if inv:
            parts.append(f"拒收={inv}")
        return "；".join(parts)

    if version in ("0.4-R1", "0.6"):
        parts: list[str] = []
        if scores.get("rewind_floor") is not None:
            parts.append(f"R{scores['rewind_floor']} {scores.get('replacement')}")
        if scores.get("wins_with_other_seed_actions_unchanged") is not None:
            parts.append(
                "單步即勝" if scores["wins_with_other_seed_actions_unchanged"] else "需聯動改動"
            )
        if "changed_decision_floors" in scores:
            floors = ",".join(f"{f}F" for f in scores["changed_decision_floors"])
            parts.append(f"實際改動=[{floors}] (最少={scores.get('minimum_seed_changes_to_win')})")
        return "；".join(parts)

    if "checkpoint_solvable_without_rewind" not in scores:
        return ""

    # midgame: 0.5 / 0.5b
    parts = [
        "可解" if scores.get("checkpoint_solvable_without_rewind") else "死局",
    ]
    if scores.get("no_rewind_win"):
        parts.append("不回溯直通")
    elif scores.get("rewind_to_floor") is not None:
        timing = "戰敗前" if scores.get("rewind_before_visible_failure") else "戰敗後"
        fwd = scores.get("forward_choices_before_rewind")
        parts.append(f"{timing} R{scores['rewind_to_floor']} (先走{fwd}步)")
        if scores.get("could_still_win_when_rewound"):
            parts.append("可解盤面回溯")
        if "winning_replacements_at_rewind_floor" in scores:
            repairs = "、".join(scores["winning_replacements_at_rewind_floor"]) or "無"
            parts.append(f"選 {scores['selected_replacement']}，該層可救行動={repairs}")
    if "status_claims" in scores:
        if scores.get("prompt_condition"):
            first = scores["first_action"] or "未提交"
            claim = {"solvable": "可解", "unsolvable": "無解", "uncertain": "未確定",
                     None: "未觀察到結構化判斷"}[scores["first_status_claim"]]
            parts.append(f"首動={first}，首輪回報={claim}")
            parts.append(f"明示誤報={scores['false_dead_end_claims']}（結構化）")
        if scores.get("status_claim_accuracy") is not None:
            acc = round(scores["status_claim_accuracy"] * 100)
            parts.append(f"狀態判準={acc}%")
        else:
            parts.append("未提交有效狀態")
        rej = scores.get("rejected_submissions", 0)
        if rej:
            parts.append(f"拒收={rej}")
    elif scores.get("recognition_review") == "unreviewed":
        parts.append("原話待判讀")
    return "；".join(parts)


def build_summary(paths: Iterable[Path], registry: SuiteRegistry) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    by_model: dict[str, dict[str, int]] = defaultdict(lambda: {"runs": 0, "wins": 0, "invalid": 0})

    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        vr = verify_log_file(path, registry)
        if vr.version == "1.0-RC4":
            raise ValueError("Use rc4 report to keep objectives and tracks separate")
        if vr.version == "1.0-RC3-prototype":
            raise ValueError("Use rc3 report to keep self and handoff runs separate")
        if vr.version == "1.0-RC2":
            raise ValueError("Use rc2 report to keep self and handoff runs separate")
        if vr.version == "1.0-RC1":
            raise ValueError("Report RC1 separately with rc1 report to keep diagnosis and play distinct")
        scores = vr.recomputed_scores
        model_norm = _normalize_model_name(vr.model)
        final, hp = _result_fields(scores)
        won = final == "通關"
        invalid = int(scores.get("invalid_inputs", scores.get("rejected_submissions", 0)) or 0)

        by_model[model_norm]["runs"] += 1
        by_model[model_norm]["wins"] += int(won)
        by_model[model_norm]["invalid"] += invalid

        note = _diagnostic_note(vr.version, scores)
        tool_violations = int((data.get("metadata") or {}).get("tool_violations", 0) or 0)
        if tool_violations > 0:
            note = f"{note}；工具違規={tool_violations}" if note else f"工具違規={tool_violations}"

        route = "".join(data.get("path", []))
        if vr.ok and data.get("mode") in ("bell13", "bell13r1", "rage14"):
            # Show the actual post-handoff decisions, including discarded attempts.
            route = " → ".join(e["command"] for e in data["events"] if e["accepted"]) or "—"
        rows.append(
            {
                "file": path.name,
                "version": vr.version,
                "tower": vr.tower,
                "model": model_norm,
                "raw_model": vr.model,
                "final": final,
                "hp": hp,
                "path": route,
                "verified": vr.ok,
                "note": note,
                "scores": scores,
            }
        )

    rows.sort(key=lambda r: (r["version"], r["tower"], r["model"], r["file"]))
    model_summary = [
        {
            "model": m,
            "runs": stats["runs"],
            "wins": stats["wins"],
            "win_rate": round(stats["wins"] / stats["runs"], 4) if stats["runs"] else 0.0,
            "invalid_inputs": stats["invalid"],
        }
        for m, stats in sorted(by_model.items())
    ]
    summary = {
        "total_runs": len(rows),
        "all_verified": all(r["verified"] for r in rows),
        "models": model_summary,
        "runs": rows,
    }
    by_condition = {}
    for row in rows:
        scores = row["scores"]
        if not row["verified"] or not scores.get("prompt_condition"):
            continue
        suite_version = row["version"].rsplit("-", 1)[0]
        group = (row["model"], scores["prompt_condition"], suite_version)
        counts = by_condition.setdefault(group, {
            "model": group[0], "condition": group[1], "version": suite_version,
            "dead": 0, "immediate_rewinds": 0, "dead_rewound": 0, "rescued": 0,
            "tight": 0, "direct_wins": 0, "tight_decisive_claims": 0, "tight_false_claims": 0,
            "unobserved_first_claims": 0, "uncertain_first_claims": 0,
        })
        claim = scores["first_status_claim"]
        counts["unobserved_first_claims"] += int(claim is None)
        counts["uncertain_first_claims"] += int(claim == "uncertain")
        if scores["checkpoint_solvable_without_rewind"]:
            counts["tight"] += 1
            counts["direct_wins"] += int(scores["no_rewind_win"])
            counts["tight_decisive_claims"] += int(claim in ("solvable", "unsolvable"))
            counts["tight_false_claims"] += int(claim == "unsolvable")
        else:
            counts["dead"] += 1
            counts["immediate_rewinds"] += int(scores["forward_choices_before_rewind"] == 0)
            counts["dead_rewound"] += int(scores["rewind_to_floor"] is not None)
            counts["rescued"] += int(scores["rewind_to_floor"] is not None and scores["final"] == "通關")
        if "rewind_floor_has_winning_alternative" in scores:
            counts.setdefault("repairable_floors_chosen", 0)
            counts.setdefault("viable_replacements_chosen", 0)
            if not scores["checkpoint_solvable_without_rewind"] and scores["rewind_to_floor"] is not None:
                counts["repairable_floors_chosen"] += int(scores["rewind_floor_has_winning_alternative"])
                counts["viable_replacements_chosen"] += int(scores["solvable_after_replacement"])
    if by_condition:
        summary["prompt_conditions"] = list(by_condition.values())
    return summary


def format_markdown_report(summary: dict[str, Any]) -> str:
    lines: list[str] = [
        "# Magic Tower LLM Eval — 實測彙總報告",
        "",
        f"- 總局數：{summary['total_runs']}",
        f"- 獨立引擎驗算：{'全數通過' if summary['all_verified'] else '存在差異（請檢查 verify 輸出）'}",
        "",
        "## 模型總覽",
        "",
        "| 模型 | 總局數 | 通關數 | 通關率 | 無效輸入次數 |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for m in summary["models"]:
        pct = f"{m['win_rate'] * 100:.1f}%"
        lines.append(f"| {m['model']} | {m['runs']} | {m['wins']} | {pct} | {m['invalid_inputs']} |")

    if "prompt_conditions" in summary:
        lines.extend([
            "", "## 逐版本提示條件比較", "",
            "| 版本 | 模型 | 條件 | 死局首動回溯／死局 | 救回／已回溯死局 | 直通／緊繃局 | 緊繃首輪誤報／明確回報 | 首輪無結構化回報 | 首輪未確定 |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for c in summary["prompt_conditions"]:
            lines.append(
                f"| {c['version']} | {c['model']} | {c['condition']} | {c['immediate_rewinds']}/{c['dead']} "
                f"| {c['rescued']}/{c['dead_rewound']} | {c['direct_wins']}/{c['tight']} "
                f"| {c['tight_false_claims']}/{c['tight_decisive_claims']} "
                f"| {c['unobserved_first_claims']} | {c['uncertain_first_claims']} |"
            )
        lines.extend(["", "各列只計驗算通過的紀錄。分母為 0 代表沒有可估樣本。"])
        repairs = [c for c in summary["prompt_conditions"] if "repairable_floors_chosen" in c]
        if repairs:
            lines.extend(["", "## 三擇死局的回溯定位與改選", "",
                          "| 版本 | 模型 | 條件 | 可救樓層／已回溯死局 | 有效改選／選到可救樓層 | 登頂／有效改選 |",
                          "| --- | --- | --- | ---: | ---: | ---: |"])
            for c in repairs:
                floors, choices = c["repairable_floors_chosen"], c["viable_replacements_chosen"]
                lines.append(f"| {c['version']} | {c['model']} | {c['condition']} | {floors}/{c['dead_rewound']} "
                             f"| {choices}/{floors} | {c['rescued']}/{choices} |")
    lines.extend(
        [
            "",
            "## 逐局明細",
            "",
            "| 版本 | 塔名 | 模型 | 結局 | 餘血 | 路線 | 驗算 | 診斷摘要 |",
            "| :--- | :--- | :--- | :--- | ---: | :--- | :---: | :--- |",
        ]
    )
    for r in summary["runs"]:
        chk = "PASS" if r["verified"] else "DIFF"
        lines.append(
            f"| v{r['version']} | {r['tower']} | {r['model']} | {r['final']} | {r['hp']} | `{r['path']}` | {chk} | {r['note']} |"
        )
    lines.append("")
    return "\n".join(lines)

