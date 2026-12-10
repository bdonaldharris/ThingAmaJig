import hashlib
from typing import Any

import pytest
import yaml

from thingamajig.definition import load_definition
from thingamajig.runplan import RunPlanError, parse_run_plan, plan_problems

DEF_SHA = "a" * 64


def plan_data(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema_version": 1,
        "plan_id": "stage-a-run-1",
        "authorization": "https://example.invalid/issues/41#authorization",
        "experiment": {"experiment_id": "reference-stage-a", "definition_sha256": DEF_SHA, "materials": {"baseline.fixture": "b" * 64}},
        "slots": [{"order": 1, "task": "testbed-14", "arm": "B"}],
        "subject": {"repository": "builder-garage-testbed", "baseline_commit": "b" * 40},
        "budgets": {"trial_time_seconds": 3600, "max_turns": None, "max_attempts": 2, "max_replacements": 1},
        "protected": {
            "repositories": [{"url": "https://github.com/o/testbed.git", "exact": True, "refs": {"refs/heads/main": "c" * 40}}],
            "archives": [{"url": "https://example.invalid/pilot.zip", "sha256": "d" * 64}],
        },
    }
    data.update(changes)
    return data


def encoded(data: dict[str, Any]) -> tuple[bytes, str]:
    raw = yaml.safe_dump(data, sort_keys=False).encode()
    return raw, hashlib.sha256(raw).hexdigest()


def test_a_plan_with_its_authorized_digest_is_accepted() -> None:
    raw, digest = encoded(plan_data())
    loaded = parse_run_plan(raw, digest.upper())
    assert loaded.sha256 == digest and loaded.plan.slots[0].arm == "B"


def test_a_wrong_digest_is_refused_before_parsing() -> None:
    with pytest.raises(RunPlanError, match="does not match the authorized digest"):
        parse_run_plan(b"not: [valid", "0" * 64)


def test_one_changed_byte_is_refused() -> None:
    raw, digest = encoded(plan_data())
    with pytest.raises(RunPlanError):
        parse_run_plan(raw.replace(b"3600", b"3601"), digest)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"budgets": {"trial_time_seconds": 1, "max_turns": None, "max_attempts": 2, "max_replacements": 13}}, "max_replacements"),
        ({"budgets": {"trial_time_seconds": 1, "max_turns": None, "max_attempts": 0, "max_replacements": 0}}, "max_attempts"),
        ({"slots": [{"order": 1, "task": "t", "arm": "B"}, {"order": 1, "task": "t", "arm": "B"}]}, "must not repeat"),
        ({"protected": {"repositories": [], "archives": []}}, "protected.repositories"),
        ({"authorization": ""}, "authorization"),
        ({"extra": 1}, "extra"),
    ],
)
def test_invalid_plans_are_refused(changes: dict[str, Any], message: str) -> None:
    raw, digest = encoded(plan_data(**changes))
    with pytest.raises(RunPlanError, match=message):
        parse_run_plan(raw, digest)


def test_plain_http_archives_are_refused() -> None:
    data = plan_data()
    data["protected"]["archives"][0]["url"] = "http://example.invalid/pilot.zip"
    raw, digest = encoded(data)
    with pytest.raises(RunPlanError, match="archives"):
        parse_run_plan(raw, digest)


def test_repeated_keys_are_refused() -> None:
    raw = yaml.safe_dump(plan_data(), sort_keys=False).encode() + b"plan_id: again\n"
    with pytest.raises(RunPlanError, match="duplicate key"):
        parse_run_plan(raw, hashlib.sha256(raw).hexdigest())


def test_plan_problems_name_every_disagreement(write_definition: Any) -> None:
    loaded = load_definition(write_definition())
    raw, digest = encoded(
        plan_data(
            slots=[{"order": 1, "task": "testbed-14", "arm": "A"}, {"order": 9, "task": "testbed-14", "arm": "B"}],
            subject={"repository": "elsewhere", "baseline_commit": "b" * 40},
        )
    )
    problems = plan_problems(parse_run_plan(raw, digest).plan, definition=loaded.definition, definition_sha256=loaded.sha256, materials={})
    text = "\n".join(problems)
    assert "definition digest" in text
    assert "material digests" in text
    assert "slot 1 names task" in text
    assert "slot 9 is not an allocation order" in text
    assert "pinned baseline" in text
