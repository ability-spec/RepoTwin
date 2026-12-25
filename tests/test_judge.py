from repotwin.card import TaskCard
from repotwin.github import RepoInfo
from repotwin.judge import group_for, judge_candidate, to_bool


def test_group_for():
    assert group_for(True, True) == "analogs"
    assert group_for(True, False) == "approach"
    assert group_for(False, True) == "neighbors"
    assert group_for(False, False) is None


def test_to_bool():
    assert to_bool("Yes") and to_bool(1) and to_bool(True)
    assert not to_bool("no") and not to_bool(None) and not to_bool("maybe") and not to_bool([1])


def test_judge_checklist_is_consistent_and_language_is_computed():
    target = RepoInfo(full_name="me/a", html_url="", language="Python")
    cand = RepoInfo(full_name="x/b", html_url="", language="python", readme="hello")

    class LLM:
        def complete_json(self, system, user):
            assert "me/a" in user and "x/b" in user
            return {
                "same_task": "true", "same_domain": False,
                "matches": {"problem": True, "inputs": "yes", "domain": True, "language": False},
                "reason": "  same   task ", "candidate_summary": "does b",
            }

    v = judge_candidate(LLM(), target, TaskCard(), cand)
    assert v.group == "approach"
    assert v.matches["domain"] is False  # forced to agree with same_domain
    assert v.matches["language"] is True  # computed from GitHub data, LLM value ignored
    assert v.matches["outputs"] is False  # missing -> False
    assert v.score == 3 and v.total == 7
    assert v.reason == "same task"


def _judge(target_kind, cand_kind):
    class LLM:
        def complete_json(self, system, user):
            return {
                "same_task": True, "same_domain": True, "candidate_kind": cand_kind, "reason": "both do speech",
                "matches": {f: True for f in ("problem", "inputs", "outputs", "users", "approach", "domain")},
            }

    a = RepoInfo(full_name="me/bench", html_url="", language="Python")
    b = RepoInfo(full_name="x/asr", html_url="", language="Python")
    return judge_candidate(LLM(), a, TaskCard(kind=target_kind), b)


def test_model_is_not_an_analog_of_a_benchmark():
    v = _judge("benchmark", "tool")  # the model said same_task=true; the kinds disagree
    assert v.group == "neighbors" and not v.same_task
    assert v.matches["problem"] is False and v.score == 6
    assert v.reason.startswith("Different kind of project (tool, yours is benchmark)")


def test_same_or_unknown_kind_keeps_the_verdict():
    for a, b in [("benchmark", "benchmark"), ("other", "tool"), ("tool", "other"), ("tool", None), ("tool", "nonsense")]:
        assert _judge(a, b).group == "analogs"


def test_facts_are_cleaned_and_always_complete():
    class LLM:
        def complete_json(self, system, user):
            return {"facts": {"domain": {"yours": " Uzbek  and Kazakh ", "theirs": "x" * 500},
                              "users": "oops", "inputs": {"yours": "unknown", "theirs": 5}}}

    a = RepoInfo(full_name="me/a", html_url="", language="Python")
    v = judge_candidate(LLM(), a, TaskCard(), RepoInfo(full_name="x/b", html_url=""))
    assert set(v.facts) == set(v.matches)
    assert v.facts["domain"]["yours"] == "Uzbek and Kazakh" and len(v.facts["domain"]["theirs"]) == 60
    assert v.facts["users"] == v.facts["inputs"] == {"yours": "", "theirs": ""}
    assert v.facts["language"] == {"yours": "Python", "theirs": ""}
