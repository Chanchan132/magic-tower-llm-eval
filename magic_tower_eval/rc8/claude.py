"""Direct Anthropic API for RC8. The launcher keeps credentials out of files and argv."""
from argparse import Namespace
from getpass import getpass, GetPassWarning
import http.client
import json
import os
import re
import warnings

from ..adapters import AnthropicAdapter, _collect_sse_message

DEFAULT_LIMIT = 8192
EFFORTS = ("adaptive", "low", "medium", "high", "xhigh", "max")
MODEL = re.compile(r"claude-[a-zA-Z0-9][a-zA-Z0-9._-]*")
STATUS = {
    400: "請確認模型、effort、輸出上限與帳戶餘額。",
    401: "請檢查 Anthropic API Key。",
    403: "請確認金鑰有權使用此 API 或模型。",
    404: "請檢查模型 ID。",
    413: "對話超過請求大小限制。",
    429: "已達帳戶速率或用量限制，請稍後續跑。",
    529: "服務忙碌，請稍後續跑。",
}


def validate(model, effort, limit):
    if not isinstance(model, str) or not MODEL.fullmatch(model) or "sk-ant-" in model.lower():
        raise ValueError("請填入實際 Claude 模型 ID。金鑰只能用隱藏輸入或 ANTHROPIC_API_KEY。")
    if effort is not None and effort not in EFFORTS:
        raise ValueError("Claude 推理設定可留空或填 " + " / ".join(EFFORTS))
    if type(limit) is not int or limit <= 0:
        raise ValueError("Claude --max-tokens 必須是正整數。")


def key_from_user(*, interactive=False):
    value = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if interactive and not value:
        # Never fall back to visible stdin, redirected files or command arguments.
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            try:
                value = getpass("Anthropic API Key（隱藏輸入，按 Enter 取消）　").strip()
            except GetPassWarning:
                raise ValueError("此終端機無法隱藏輸入。請改用系統終端機或 ANTHROPIC_API_KEY。") from None
        if not value:
            return None
    if not value or not value.isascii() or not value.isprintable() or " " in value:
        raise ValueError("未取得有效的 ANTHROPIC_API_KEY。未送出題目。")
    return value


def _request(key, *, payload=None, timeout=30):
    """One HTTPS request to the official host. No redirect or automatic paid retry."""
    listing = payload is None
    headers = {"anthropic-version": "2023-06-01", "x-api-key": key,
               "Accept": "application/json" if listing else "text/event-stream"}
    if not listing:
        headers["Content-Type"] = "application/json"
    conn = http.client.HTTPSConnection("api.anthropic.com", timeout=timeout)
    try:
        if listing:
            conn.request("GET", "/v1/models?limit=1000", headers=headers)
        else:
            conn.request("POST", "/v1/messages", json.dumps(payload, ensure_ascii=False).encode(), headers)
        with conn.getresponse() as response:
            if response.status != 200:
                # No remote bodies or headers in diagnostics.
                hint = STATUS.get(response.status, "請確認 API 服務狀態後再試。")
                raise RuntimeError(f"Anthropic HTTP {response.status}。{hint}")
            try:
                if listing:
                    return json.load(response)
                return _collect_sse_message(response, require_stop=True)
            except (ValueError, RuntimeError, TypeError, KeyError, AttributeError):
                raise RuntimeError("Anthropic 回應不完整或串流失敗，本局未計分。") from None
    except (OSError, http.client.HTTPException):
        raise RuntimeError("Anthropic 連線失敗或逾時。請檢查網路與憑證，未自動重送。") from None
    finally:
        conn.close()


class ClaudeAPI(AnthropicAdapter):
    """Use the shared Messages history, including signed blocks in memory only."""

    def __init__(self, job, key):
        validate(job.model, job.effort, job.max_tokens)
        super().__init__(job.model, effort=job.effort, max_tokens=job.max_tokens, timeout=job.timeout)
        self._key = key

    def _headers(self):
        # Never use a Claude Code token or alternate base URL in an API run.
        return {"x-api-key": self._key}

    def _send(self, headers, payload):
        if self.effort is None:
            payload.pop("thinking")
        elif self.effort == "adaptive":
            payload.pop("output_config")
        msg = _request(headers["x-api-key"], payload=payload, timeout=self.timeout)
        reason = msg.get("stop_reason")
        if reason == "max_tokens":
            raise RuntimeError("Claude 達到單回合輸出上限，本局未計分。可調高上限再測，費用也可能增加。")
        if reason != "end_turn":
            raise RuntimeError("Claude 未正常結束回合，本局未計分。請檢查模型拒答或上下文限制。")
        blocks = msg.get("content", [])
        if any(b.get("type", "").endswith("tool_use") for b in blocks):
            raise RuntimeError("Claude 回傳工具事件，停止施測，本局未計分。")
        if any(self._key in b.get("text", "") for b in blocks):
            raise RuntimeError("回應含敏感資訊，已停止，未儲存本局。")
        return msg

    def reply(self, prompt, session):
        turn = len(self._messages) // 2 + 1
        print(f"  Claude API 第 {turn} 回合，等候回覆…", flush=True)
        result = super().reply(prompt, session)
        usage = result.usage
        print(f"  {result.elapsed_ms/1000:.1f} 秒　輸入 {usage.get('input_tokens', '—')}　"
              f"輸出 {usage.get('output_tokens', '—')} tokens", flush=True)
        return result

    def close(self):
        self._messages.clear()
        self._key = None


def choose_model(key):
    data = _request(key)
    choices = [m["id"] for m in data.get("data", []) if MODEL.fullmatch(m.get("id", ""))]
    for n, name in enumerate(choices, 1):
        print(f"  {n:2}  {name}")
    choice = input("選擇模型編號或輸入完整模型 ID，按 Enter 取消　").strip()
    if not choice:
        return None
    if choice.isdecimal():
        if not 1 <= int(choice) <= len(choices):
            raise ValueError("請選擇清單內的編號。")
        return choices[int(choice)-1]
    validate(choice, None, DEFAULT_LIMIT)
    return choice


def wizard(args):
    from .pilot import pilot

    bank = getattr(args, "bank", None)
    version = "p1" if bank else "p0"
    print(f"RC8 {version}　黑塔・昨日的決定　｜　Claude API")
    print("將向 api.anthropic.com 查詢模型。輸入 RUN 後才會送出遊戲題目，逐回合計費。")
    key = key_from_user(interactive=True)
    if not key:
        return 0
    model = choose_model(key)
    if not model:
        return 0
    if bank:
        from .pilot import choose_scope
        selected = bank.order(args.trial, choose_scope())
    else:
        print("1　只試 Y04（預設）　　2　完整五局　　3　Y01、Y02、Y03")
        which = input("施測範圍　").strip() or "1"
        cases = {"1": ["Y04"], "2": None, "3": ["Y01", "Y02", "Y03"]}
        if which not in cases:
            raise ValueError("施測範圍請填 1、2 或 3。")
        selected = cases[which]
    effort = input("推理設定，Enter 採模型預設。支援時可填 adaptive 或 low / medium / high / xhigh / max　").strip() or None
    if bank:
        print("若沿用 p0 高推理設定，請確認模型額度並填入 65536。")
    raw = input(f"單回合 max_tokens，Enter 採 {DEFAULT_LIMIT}　").strip()
    if raw and not raw.isdecimal():
        raise ValueError("輸出上限請填正整數。")
    cap = int(raw or DEFAULT_LIMIT)
    validate(model, effort, cap)
    job = Namespace(auto=False, player=[["anthropic", model]], cases=selected, bank=bank,
                    trial=args.trial, timeout=args.timeout, effort=effort, max_tokens=cap,
                    out=args.out, dry_run=True)
    pilot(job)
    print("每局包含多次 API 呼叫，重送同局對話也計入輸入。單回合上限不是總費用上限。")
    if input("輸入 RUN 開始或續跑，按 Enter 取消　").strip() != "RUN":
        return 0
    job.dry_run = False
    return pilot(job, api_key=key)
