import pytest

from repotwin.repo_ref import InvalidRepoRef, parse_repo_ref


@pytest.mark.parametrize(
    "text",
    [
        "ability-spec/central-asian-voice-benchmark",
        "https://github.com/ability-spec/central-asian-voice-benchmark",
        "github.com/ability-spec/central-asian-voice-benchmark/tree/main/src",
        "https://www.github.com/ability-spec/central-asian-voice-benchmark.git",
        "https://gittwin.dev/ability-spec/central-asian-voice-benchmark/approach?x=1#top",
        "  ability-spec/central-asian-voice-benchmark/  ",
    ],
)
def test_parses_common_forms(text):
    ref = parse_repo_ref(text)
    assert ref.full_name == "ability-spec/central-asian-voice-benchmark"


@pytest.mark.parametrize(
    "text",
    ["", "justone", "https://github.com/onlyowner", "-bad/repo", "owner/..", "own er/repo", "owner/re po"],
)
def test_rejects_invalid(text):
    with pytest.raises(InvalidRepoRef):
        parse_repo_ref(text)


def test_repo_with_dots_and_underscores():
    assert parse_repo_ref("pallets/jinja2.x_y").name == "jinja2.x_y"
