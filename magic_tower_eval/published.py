"""Compatibility for the redacted RC5/6 seed 4259 command archives."""
from .rc1.protocol import canonical, digest
from .rc5 import study as rc5
from .rc5.engine import generate
from .rc6 import study as rc6

CONDITIONS = {5: {"Hint": "hint", "Hint+": "hint+", "Full": "full"},
              6: {"Menu-3": "menu", "Effect": "menu-effect"}}


def replay_public(rc, row):
    """Verify legacy checksum and replay the actual prompt regime independently."""
    mode = CONDITIONS[rc][row["condition"]]
    commands = row["commands"]

    def play(condition):
        it = iter(commands)

        def answer(_):
            cmd = next(it, None)
            if not isinstance(cmd, str):
                raise ValueError("Truncated or non-text command")
            return cmd

        if rc == 5:
            log = rc5.run(generate(4259, 10), row["tower"], condition, reply=answer)
        else:
            log = rc6.run(4259, row["tower"], condition, 3, reply=answer, label=row["model"])
        if len(log["records"]) != len(commands) or any(
            r["accepted"] != (r["raw"] != "INVALID") for r in log["records"]
        ):
            raise ValueError("Extra command or unexpected rejection")
        return log

    log = play(mode)
    # RC5 Hint+ was appended by the host outside the referee. No independent
    # host prompt digest was published. RC6 stores both digests.
    if rc == 6 and digest([r["prompt_hash"] for r in log["records"]]) != row["prompt_digest"]:
        raise ValueError("Public prompt digest mismatch")
    old_mode = {"hint+": "hint", "menu-effect": "menu"}.get(mode, mode)
    old = play(old_mode) if old_mode != mode else log
    if old["checksum"] != row["public_checksum"]:
        raise ValueError("Public checksum mismatch")
    if old is not log:
        def transitions(run):
            return canonical([{k: v for k, v in r.items() if k != "prompt_hash"}
                              for r in run["records"]])
        if transitions(old) != transitions(log) or old["scores"] != log["scores"]:
            raise ValueError("Changed transitions under extended prompt")
    return log
