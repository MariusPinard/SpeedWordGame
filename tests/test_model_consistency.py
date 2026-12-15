import json

import pytest

from scripts.generate_agents import ROOT, artifacts, read_model
from speedwordgame.runtime import PARAMETERS


def test_generated_artifacts_match_model_and_defaults():
    definitions, links = read_model()
    assert all(path.read_text(encoding="utf-8") == content for path, content in artifacts())
    assert sum(map(len, links.values())) == 17
    attributes = {a["name"] for d in definitions.values() for a in d.get("attributes", [])}
    assert attributes == PARAMETERS.keys() and len(attributes) == 7


def test_whiteboard_definition_matches_course_reference():
    path = ROOT / "references" / "WhiteboardDemo.igssystem"
    if not path.is_file():
        pytest.skip("La démo Whiteboard du cours est nécessaire pour cette comparaison")
    definitions, _ = read_model()
    reference = json.loads(path.read_text(encoding="utf-8-sig"))
    whiteboard, = (c["definition"] for c in reference["library"]["classes"] if c["className"] == "Whiteboard")
    assert definitions["Whiteboard"] == whiteboard
