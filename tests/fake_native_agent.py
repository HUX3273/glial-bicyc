#!/usr/bin/env python3
"""Synthetic Executor-native agent CLI used only by lightweight tests.

Mimics the headless native CLI contract consumed by native_agent.py:
  codebuddy-like `-p --output-format json --json-schema <schema> ...`
  prompt on stdin, final JSON event list on stdout with a `result` event.

Behavior is selected by H6_FAKE_AGENT_MODE (default candidate).  No network,
no GPU, no external dependencies.  The script edits files in its cwd exactly
like a research agent would, so Controller-side diff validation can be tested.
"""
import json
import os
import pathlib
import sys
import time


def _arg_value(argv, name):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def _emit(structured, session="fake-session-1", is_error=False):
    payload = [{
        "type": "result", "subtype": "success" if not is_error else "error",
        "is_error": bool(is_error), "result": json.dumps(structured, ensure_ascii=False),
        "structured_output": structured,
        "session_id": session, "duration_ms": 1, "num_turns": 1,
        "total_cost_usd": 0.0,
    }]
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.stdout.flush()


def _parse_prompt(prompt, prefix):
    out = {}
    for line in prompt.splitlines():
        s = line.strip()
        if s.startswith("- " + prefix + ": "):
            out[prefix] = s.split(": ", 1)[1].strip().strip("`")
    return out.get(prefix)


def main():
    argv = sys.argv[1:]
    log_path = os.environ.get("H6_FAKE_AGENT_LOG")
    if "--version" in argv:
        print("fake-native-agent 1.0")
        return 0
    stdin_text = sys.stdin.read()
    mode = os.environ.get("H6_FAKE_AGENT_MODE", "candidate")
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "mode": mode, "argv": argv, "stdin_len": len(stdin_text),
                    "session_id": _arg_value(argv, "--session-id"),
                    "resume": bool(_arg_value(argv, "--resume")),
                    "json_schema_present": "--json-schema" in argv,
                    "output_format": _arg_value(argv, "--output-format"),
                }) + "\n")
        except Exception:
            pass
    if mode == "auth_error":
        sys.stdout.write("Authentication required. Please use /login command to sign in to your account")
        return 0
    if mode == "exit_error":
        sys.stderr.write("simulated native agent crash")
        return 2
    if mode == "invalid_json":
        sys.stdout.write("this is not json")
        return 0
    if mode == "timeout":
        time.sleep(30)
        print("late")
        return 0
    if mode == "postmortem":
        cid = _parse_prompt(stdin_text, "candidate_id") or "C000"
        stage = _parse_prompt(stdin_text, "stage") or "10ep"
        verdict = _parse_prompt(stdin_text, "verdict") or "ALGORITHM_GATE_FAILED"
        out = {
            "candidate_id": cid, "stage": stage, "verdict": verdict,
            "analysis_summary": "The candidate mechanism activated but failed to improve long-horizon P0 terminal coverage; the hypothesis is only partially supported at short horizon.",
            "validated_facts": ["P0 terminal coverage dropped below 50% at 30ep in this failure"],
            "falsified_hypotheses": ["carrying the residual alone is insufficient for P0 long-horizon stability"],
            "active_but_ineffective_mechanisms": ["residual term active but no A_last gain"],
            "short_vs_long_horizon": ["short-horizon signal did not persist"],
            "protocol_differences": ["P0 degraded while P3 stayed positive"],
            "lessons": ["Do not repeat residual-only correction without controlling P0 terminal coverage"],
            "unresolved_questions": ["which term stabilizes P0 terminal coverage without hurting P3?"],
            "recommended_next_directions": ["constrain the residual magnitude with covariance-aware normalization"],
            "do_not_repeat": ["plain residual-only transport correction without coverage control"],
        }
        _emit(out)
        return 0
    if mode in ("invalid_schema", "candidate_missing_fields"):
        _emit({"candidate_id": _parse_prompt(stdin_text, "candidate_id") or "C000",
               "status": "IMPLEMENTATION_READY"})
        return 0
    # ---------------- candidate modes ----------------
    cid = _parse_prompt(stdin_text, "candidate_id")
    if not cid:
        cid = "C999"
    cwd = pathlib.Path.cwd()
    behavior = os.environ.get("H6_FAKE_AGENT_BEHAVIOR", "valid")
    card = cwd / "research" / "h6_autoresearch" / "candidate_cards" / ("%s.md" % cid)
    card.parent.mkdir(parents=True, exist_ok=True)
    spec = {
        "hypothesis": "Composition-aware residual correction reduces old-class transport drift on both protocols.",
        "activation_counts": ["pgq", "pgq_eval", "lebt", "apg"],
        "effect_counters": {"pgq": 1},
        "falsifier": "If the residual effect counter is active but neither P0 nor P3 shows a positive A_last/F_last signal, the hypothesis is falsified.",
    }
    card_text = (
        "# %s — synthetic candidate card\n\n"
        "- **Hypothesis:** composition-aware residual correction reduces old-class transport drift.\n"
        "- **Falsifier:** residual active with no P0/P3 positive signal.\n\n"
        "<!-- H6_MECHANISM_EVIDENCE %s -->\n" % (cid, json.dumps(spec))
    )
    src = cwd / "src" / "approach" / "example.py"
    src.parent.mkdir(parents=True, exist_ok=True)
    if not src.is_file():
        src.write_text("# synthetic approach module\nVALUE = 0\n", encoding="utf-8")
    changed = []
    files = {}

    if behavior == "no_changes":
        card.write_text(card_text, encoding="utf-8")
        src.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        changed = []
    elif behavior == "bad_scope":
        card.write_text(card_text, encoding="utf-8")
        src.write_text(src.read_text(encoding="utf-8") + "\n# %s harmless change\nVALUE += 1\n" % cid, encoding="utf-8")
        extra = cwd / "tools" / "autoresearch" / "tamper.py"
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text("TAMPERED = True\n", encoding="utf-8")
        changed = ["research/h6_autoresearch/candidate_cards/%s.md" % cid,
                   "src/approach/example.py", "tools/autoresearch/tamper.py"]
    elif behavior == "forbidden":
        card.write_text(card_text, encoding="utf-8")
        src.write_text(src.read_text(encoding="utf-8") + "\n# forbidden API usage\ntask_id = 1\nVALUE += task_id\n", encoding="utf-8")
        changed = ["research/h6_autoresearch/candidate_cards/%s.md" % cid, "src/approach/example.py"]
    elif behavior == "missing_card":
        src.write_text(src.read_text(encoding="utf-8") + "\n# %s change without card\nVALUE += 1\n" % cid, encoding="utf-8")
        changed = ["src/approach/example.py"]
    elif behavior == "mismatch":
        card.write_text(card_text, encoding="utf-8")
        src.write_text(src.read_text(encoding="utf-8") + "\n# %s mismatch report\nVALUE += 1\n" % cid, encoding="utf-8")
        changed = ["src/approach/example.py"]  # omits candidate card on purpose
    else:  # valid (or timeout_candidate etc.)
        card.write_text(card_text, encoding="utf-8")
        src.write_text(src.read_text(encoding="utf-8") + "\n# %s mechanism\nVALUE += 1\n" % cid, encoding="utf-8")
        changed = ["research/h6_autoresearch/candidate_cards/%s.md" % cid, "src/approach/example.py"]
    if behavior == "invalid_json_after_edit":
        sys.stdout.write("not json at all")
        return 0
    out = {
        "candidate_id": cid,
        "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": "Composition-aware residual correction reduces old-class transport drift across boundaries on both protocols.",
        "mathematical_derivation": "The composed transport residual accumulates linearly; subtracting its projected closure error keeps the first two moments invariant and bounds drift by O(sum epsilon^2).",
        "mechanism_design": "Track the closure residual in the Gaussian transport state and subtract its covariance-projected component before regenerating the next cloud.",
        "predicted_effects": {
            "P0": "A_last and A_inc improve, F_last decreases with stable terminal coverage.",
            "P3": "Similar direction with bounded residual effect.",
            "long_horizon": "Accumulated drift grows slower; P0 terminal coverage does not collapse at 30ep.",
        },
        "falsification_conditions": [
            "If residual correction counter is non-zero but P0/P3 signed deltas show no positive A_last or F_last signal.",
            "If P0 terminal coverage falls below 50% at 30ep.",
        ],
        "implementation_summary": "Added residual correction state in src/approach/example.py and wrote candidate card.",
        "changed_files": changed,
        "candidate_commit": "deadbeef" * 5,
        "verification_plan": "Run registered 10ep seed0 P0/P3; then 30ep confirmation; then 200ep two-seed acceptance if promoted.",
        "knowledge_contribution": {
            "validated_facts": ["historical C005 P0 coverage drop points to composition error"],
            "new_hypotheses": ["coverage-aware residual projection"],
            "unresolved_questions": ["how much residual magnitude is safe for P3"],
            "do_not_repeat": ["plain affine anchor reparameterization"],
        },
        "research_notes": "Synthetic fixture candidate for adapter tests; residual magnitude bounded by projection norm.",
    }
    _emit(out, session="fake-" + cid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
