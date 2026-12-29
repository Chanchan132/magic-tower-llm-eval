"""RC7 pilot records stay outside the six published datasets."""
from collections import Counter
from itertools import product

from ..rc1.protocol import canonical, digest
from ..rc5.oracle import repair_commands
from . import VERSION
from .analysis import analyze, grade, policy
from .cases import CASES, WORLDS
from .game import Session

ARMS = ("pass", "gate", "guard", "adaptive", "masked", "full")


def record(case, session, *, reference_arm=None):
    if CASES.get(case) != session.handoff:
        raise ValueError("Wrong case")
    return dict(version=VERSION, case=case, world=session.world, mode=session.mode,
                reference_arm=reference_arm,
                events=session.events, scores=grade(session))


def verify(log, bank=None):
    """Replay the event stream. Also regenerate any claimed reference policy."""
    if not isinstance(log, dict) or log.get("version") != (bank.version if bank else VERSION):
        raise ValueError("Wrong RC7 version")
    if bank and ("execution" not in log or log.get("bank") != bank.key):
        raise ValueError("Wrong RC7 bank or missing execution")
    try:
        if "execution" in log:
            from .host import verify_run
            return verify_run(log, bank)
        session = Session(CASES[log["case"]], log["world"], log["mode"])
        for event in log["events"]:
            session.submit(event["command"])
        arm = log["reference_arm"]
        rebuilt = record(log["case"], session, reference_arm=arm)
        if arm is not None and canonical(rebuilt) != canonical(reference(log["case"], log["world"], arm)):
            raise ValueError("RC7 reference mismatch")
    except (KeyError, TypeError) as exc:
        raise ValueError("Malformed RC7 record") from exc
    if canonical(rebuilt) != canonical(log):
        raise ValueError("RC7 replay mismatch")
    return rebuilt["scores"]


def reference(case, world, arm):
    """Construct a design ceiling. Never use these trajectories as model results."""
    return record(case, simulate(CASES[case], world, arm), reference_arm=arm)


def simulate(h, world, arm):
    if arm not in ARMS:
        raise ValueError("Unknown reference")
    states, _, best = analyze(h)
    mode = arm if arm in ("masked", "full") else "ask"
    session = Session(h, world, mode)
    if mode == "full":
        channel = "FULL"
    else:
        # PASS first breaks information-value ties without spending a question.
        query = {"pass": "PASS", "gate": "ASK GATE", "guard": "ASK GUARD"}.get(arm, best[0])
        session.submit(query)
        channel = "PASS" if mode == "masked" else query
    choice = policy(states, channel)[world]
    session.submit(choice)
    # The actual board is fully public only now. Use a winning continuation
    # when possible and otherwise follow a deterministic legal losing path.
    plan = states[world].by_action.get(choice)
    if plan:
        moves = repair_commands(h.opening, plan[1])
        for move in moves[int(choice != "KEEP"):]:
            if not session.submit(move):
                raise ValueError("Witness not executable")
    else:
        while session.game.status == "play":
            session.submit(session.legal()[0])
    return session


def stratum(handoff):
    _, values, _ = analyze(handoff)
    if max(values.values()) > values["PASS"]:
        return "switch"
    return "certain" if values["PASS"] == 4 else "ambiguous"


def certificate():
    """Check the actual player protocol for every policy and every latent state."""
    groups = {}
    totals = {}
    for case, handoff in CASES.items():
        states, values, best = analyze(handoff)
        group = stratum(handoff)
        view = Session(handoff, WORLDS[0]).public()
        row = dict(group=group, prompt_hash=digest(Session(handoff, WORLDS[0]).prompt()),
                   state=view["state"], coverage=values, best=list(best), worlds={})
        for w in WORLDS:
            f = states[w]
            row["worlds"][w] = dict(forward=f.forward, minimum=list(f.cost), actions=sorted(f.optimal))
        groups[case] = row
        decisions = {}
        for arm, w in product(ARMS, WORLDS):
            log = reference(case, w, arm)
            s = verify(log)
            if s["invalid"] or s["optimal_commitment"] != s["optimal"]:
                raise ValueError("Broken continuation")
            # A deterministic policy cannot take different initial actions in
            # identical observable histories. Include the previous decision.
            prior = []
            for evt in log["events"]:
                if evt["phase"] == "move":
                    break
                key = arm, tuple(prior), evt["prompt_hash"]
                if decisions.setdefault(key, evt["command"]) != evt["command"]:
                    raise ValueError("Reference used hidden information")
                prior.append(evt["command"])
            count = totals.setdefault(group, {}).setdefault(arm, Counter())
            count.update(n=1, wins=int(s["result"] == "win"), optimal=int(s["optimal"]),
                         wasted=int(s["wasted_rewind"]), asks=int(s["query"] not in (None, "PASS")))
    return dict(version=VERSION, world_order=list(WORLDS), cases=groups, references=totals)
