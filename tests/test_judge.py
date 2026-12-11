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
