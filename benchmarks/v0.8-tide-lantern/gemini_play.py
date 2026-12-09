"""Local Gemini Developer API entry point for the private v0.8 referee."""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import socket
import ssl
import sys
from contextlib import nullcontext
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from referee import MODES, ROOT, SPECS_DIR, Session, default_registry

DEFAULT_MODEL = "gemini-4-neon"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/"
MAX_RESPONSE_BYTES = 8192 * 8192


class ApiError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    """Do not forward the key on an unexpected redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def reply_text(data):
    usage = data.get("usageMetadata") or {}
    counts = []
    for key, label in (("thoughtsTokenCount", "思考"), ("candidatesTokenCount", "答案")):
        n = usage.get(key)
        if type(n) is int and n >= 0:
            counts.append(f"{label} {n} tokens")
    stats = "（" + "；".join(counts) + "）" if counts else ""
    candidates = data.get("candidates") or []
    if not candidates:
        blocked = (data.get("promptFeedback") or {}).get("blockReason")
        reason = safe_enum(blocked)
        raise ApiError(f"Gemini 沒有回傳候選答案{stats}；blockReason={reason}。")
    candidate = candidates[0]
    finish = candidate.get("finishReason")
    reason = safe_enum(finish)
    if finish == "MAX_TOKENS":
        raise ApiError(f"Gemini 達到輸出上限（MAX_TOKENS）{stats}。"
                       "可用較低的 --thinking-level 或調高 --max-output-tokens；本回合未執行。")
    if finish not in (None, "STOP"):
        raise ApiError(f"Gemini 回覆未完成；finishReason={reason}{stats}。本回合未執行。")
    parts = (candidate.get("content") or {}).get("parts") or []
    reply = "".join(p.get("text", "") for p in parts if not p.get("thought", False))
    if not reply.strip():
        raise ApiError(f"Gemini 沒回傳可執行的文字；finishReason={reason}{stats}。本回合未執行。")
    return reply


def safe_enum(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z0-9_]{1,48}", value) else "未提供"


def turn(role, value):
    return {"role": role, "parts": [{"text": value}]}


def generate(model, key, history, opener=None, *, max_output_tokens=None, thinking_level=None, timeout=60):
    if not re.fullmatch(r"gemini-[a-z0-9][a-z0-9.-]*", model):
        raise ApiError("模型 ID 格式不正確。")
    config = {"candidateCount": 1, "maxOutputTokens": max_output_tokens
              if max_output_tokens is not None else (8192 if model == "gemini-4-neon" else 2048)}
    if thinking_level is not None:
        config["thinkingConfig"] = {"thinkingLevel": thinking_level.upper()}
    request = Request(
        ENDPOINT + model + ":generateContent",
        data=json.dumps({
            "contents": history,
            "generationConfig": config,
        }, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with (opener or build_opener(NoRedirect())).open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ApiError("Gemini 回覆過大，已停止。")
            return reply_text(json.loads(raw))
    except HTTPError as exc:
        statuses = {
            400: "請求或金鑰無效，請檢查 API key 與模型。",
            401: "驗證失敗，請檢查 API key。",
            403: "API key 或 Google 專案沒有使用權限。",
            404: "目前專案找不到此模型，請用 --model 指定可用的模型。",
            429: "觸及用量或速率上限，已停止且不自動重試。",
        }
        raise ApiError(f"Gemini API HTTP {exc.code}：{statuses.get(exc.code, '請求失敗，未自動重試。')}") from None
    except (OSError, HTTPException) as exc:
        cause = exc.reason if isinstance(exc, URLError) else exc
        if isinstance(cause, TimeoutError):
            message = f"連線或讀取逾時（設定 {timeout} 秒）。可用 --timeout 延長等待"
        elif isinstance(cause, socket.gaierror):
            message = "找不到 Gemini API 主機（DNS）"
        elif isinstance(cause, ssl.SSLError):
            message = "Gemini API 的 TLS 安全連線未能建立"
        else:
            message = "Gemini API 連線無法建立或意外中斷"
        raise ApiError(message + "；未自動重試。") from None
    except (ValueError, AttributeError, TypeError):
        raise ApiError("無法讀取 Gemini API 的回覆。") from None


def safe_display(value, limit=300):
    return "".join(c if c.isprintable() else " " for c in value[:limit])


def run(session, opening, answer, max_calls):
    history = [turn("user", opening)]
    print(session.current_prompt(), flush=True)
    attempted = 0
    try:
        while not session.closed and attempted < max_calls:
            attempted += 1
            print(f"\n請求 {attempted}/{max_calls}…", flush=True)
            raw = answer(history)
            accepted, output = session.submit(raw)
            first = next((line for line in raw.splitlines() if line.strip()), "")
            print(f"Gemini > {safe_display(first)}", flush=True)
            history.append(turn("model", raw))
            if not accepted:
                output = "指令未被接受，盤面未變。\n" + output + "\n\n" + session.render_card()
            print(output, flush=True)
            if not session.closed:
                history.append(turn("user", output))
    except (ApiError, KeyboardInterrupt) as exc:
        reason = str(exc) if isinstance(exc, ApiError) else "已手動停止。"
        print(reason, file=sys.stderr)
        return 1, attempted, reason
    if session.closed:
        return 0, attempted, "遊戲已結束"
    reason = "已達請求上限，這局未結束。可用 --max-calls 調整。"
    print(reason)
    return 0, attempted, reason


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="用 Gemini API 試跑潮燈塔 v0.8（本機裁判）")
    parser.add_argument("mode", nargs="?", choices=MODES, default="blind")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"模型 ID（預設 {DEFAULT_MODEL}）")
    parser.add_argument("--max-calls", type=int, default=12, help="單局最多請求數，含格式錯誤（1–30，預設 12）")
    parser.add_argument("--thinking-level", choices=("low", "medium", "high", "xhigh"),
                        help="指定模型思考檔位；未指定沿用模型預設")
    parser.add_argument("--max-output-tokens", type=int,
                        help="每次輸出上限（Neon 預設 8192；其他模型 2048）")
    parser.add_argument("--timeout", type=int, default=60,
                        help="連線／讀取逾時秒數（1–600，預設 60）")
    parser.add_argument("--log", type=Path, help="選填；存成本機 JSON，不覆蓋同名檔")
    parser.add_argument("--mock", action="store_true", help="只測本機流程，不讀金鑰、不連 Gemini")
    args = parser.parse_args()
    if not 1 <= args.max_calls <= 30:
        parser.error("--max-calls 必須介於 1 到 30。")
    if not args.mock and not re.fullmatch(r"gemini-[a-z0-9][a-z0-9.-]*", args.model):
        parser.error("請輸入像 gemini-3.5-flash-lite 的模型 ID。")
    if args.max_output_tokens is not None and not 1 <= args.max_output_tokens <= 65536:
        parser.error("--max-output-tokens 必須介於 1 到 65536。")
    if not 1 <= args.timeout <= 600:
        parser.error("--timeout 必須介於 1 到 600 秒。")
    cap = args.max_output_tokens or (8192 if args.model == "gemini-4-neon" else 2048)
    if args.log and args.log.exists():
        parser.error("紀錄檔已存在，請改用新檔名。")

    spec, tower = default_registry(SPECS_DIR).get_tower(MODES[args.mode])
    session = Session(spec, tower, "mock" if args.mock else args.model,
                      metadata={"runner": "gemini_api_trial", "mock": args.mock,
                                "thinking_level": args.thinking_level, "max_output_tokens": cap,
                                "timeout_seconds": args.timeout})
    opening = (ROOT / "player" / f"{args.mode}.txt").read_text(encoding="utf-8-sig").strip()
    if args.mock:
        choices = iter(["R2F A", "A", "A", "END"])
        answer = lambda history: next(choices, "END")
        print("離線模擬：不會呼叫 Gemini API。")
    else:
        print(f"模型：{args.model}｜單局最多 {args.max_calls} 次請求（可能使用額度）。")
        print(f"思考：{args.thinking_level or '模型預設'}｜每次輸出上限：{cap} tokens｜連線／讀取逾時：{args.timeout} 秒")
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            if not sys.stdin.isatty():
                parser.error("找不到 GEMINI_API_KEY；請從互動式 PowerShell 執行以輸入金鑰。")
            try:
                key = getpass.getpass("Gemini API key（不顯示、不寫入檔案）：").strip()
            except (EOFError, KeyboardInterrupt):
                print("未送出任何請求。", file=sys.stderr)
                return 1
        if not key or not re.fullmatch(r"[!-~]+", key):
            parser.error("未輸入有效 API key；未送出任何請求。")
        answer = lambda history: generate(args.model, key, history,
                                          max_output_tokens=cap, thinking_level=args.thinking_level,
                                          timeout=args.timeout)

    try:
        if args.log:
            args.log.parent.mkdir(parents=True, exist_ok=True)
        log = args.log.open("x", encoding="utf-8") if args.log else nullcontext()
    except OSError as exc:
        print(f"無法建立紀錄檔（{type(exc).__name__}），未送出請求。", file=sys.stderr)
        return 1
    with log as f:
        code, attempted, reason = run(session, opening, answer, args.max_calls)
        session.metadata.update({"requests_attempted": attempted, "run_end": reason})
        if f:
            json.dump(session.to_dict(), f, ensure_ascii=False, indent=2)
            f.write("\n")
            print(f"本機紀錄：{args.log}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
