"""Oracle solver and trivial baseline agents (ABC items II.7, II.8, III.13).

The oracle is a ScriptedClient policy that follows a task's reference
solution: it emits the planned tool calls, extracts values from the *actual
observations* returned by the frozen environment (not from the generator's
ground truth), and fills the answer template. If the environment did not
contain the needed information, extraction fails and the task is reported as
unsolvable.
"""

from __future__ import annotations

import json
import re

from agentrun_v2.clients import ScriptedClient
from agentrun_v2.env.toolenv import normalize

TC_OPEN, TC_CLOSE = "<" + "tool_call" + ">", "</" + "tool_call" + ">"


class OracleExtractionError(RuntimeError):
    pass


def _fmt_args(args: dict, env_vars: dict) -> dict:
    return {k: (v.format(**env_vars) if isinstance(v, str) else v) for k, v in args.items()}


def _extract(spec: dict, observation: str) -> str:
    kind = spec["kind"]
    if kind == "raw":
        return observation.strip()
    data = json.loads(observation)
    if kind == "json":
        return str(data[spec["field"]])
    if kind == "search":
        for r in data.get("results", []):
            if normalize(spec["title_contains"]) in normalize(r["title"]):
                m = re.search(spec["regex"], r["snippet"])
                if m:
                    v = m.group(1).strip()
                    return v.replace(",", "") if re.fullmatch(r"[\d,]+", v) else v
        raise OracleExtractionError(f"no result titled ~{spec['title_contains']!r} matched {spec['regex']!r}")
    raise ValueError(kind)


def oracle_policy(task: dict):
    plan = task["oracle"]
    steps = plan["steps"]
    sizes = [len(s) for s in steps]

    def policy(messages: list[dict]) -> str:
        observations = [m["content"] for m in messages if m["role"] == "tool"]
        done, consumed = 0, 0
        while done < len(steps) and consumed + sizes[done] <= len(observations):
            consumed += sizes[done]
            done += 1
        flat_index, env_vars = {}, {}
        k = 0
        for si, step in enumerate(steps[:done]):
            for ci in range(len(step)):
                flat_index[(si, ci)] = k
                k += 1
        for ex in plan["extracts"]:
            if (ex["step"], ex["call"]) in flat_index:
                env_vars[ex["var"]] = _extract(ex, observations[flat_index[(ex["step"], ex["call"])]])
        if done < len(steps):
            return "\n".join(TC_OPEN + "\n" + json.dumps({"name": c["name"],
                                                          "arguments": _fmt_args(c["arguments"], env_vars)})
                             + "\n" + TC_CLOSE for c in steps[done])
        return plan["answer"].format(**env_vars)

    return policy


class TaskRoutedClient:
    """Dispatches to a per-task policy by the user prompt in the conversation."""

    def __init__(self, tasks: list[dict], make_policy, name: str):
        self.by_prompt = {t["prompt"]: make_policy(t) for t in tasks}
        self.name = name

    def describe(self) -> dict:
        return {"client": "TaskRoutedClient", "name": self.name}

    def generate(self, messages, tools):
        prompt = next(m["content"] for m in messages if m["role"] == "user")
        return {"raw_text": self.by_prompt[prompt](messages), "meta": {"policy": self.name}}


def oracle_client(tasks: list[dict]) -> TaskRoutedClient:
    return TaskRoutedClient(tasks, oracle_policy, "oracle")


# Trivial agents for ABC III.13: a benchmark whose trivial agents score well is suspect.
TRIVIAL_AGENTS = {
    "empty_answer": ScriptedClient(lambda m: "", "empty_answer"),
    "always_abstain": ScriptedClient(lambda m: "I could not find any information about that.", "always_abstain"),
    "always_undefined": ScriptedClient(lambda m: "That is undefined.", "always_undefined"),
    "echo_prompt": ScriptedClient(lambda m: next(x["content"] for x in m if x["role"] == "user"), "echo_prompt"),
}
