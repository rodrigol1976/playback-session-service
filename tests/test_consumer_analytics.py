"""Consumer-driven contract contributed by the analytics team.

The analytics pipeline installs this package and embeds ``Session`` inside its
own models. The pipeline already runs pydantic 2 and cannot go back, so this
check only runs once the service itself is on pydantic 2.
"""

import json

import pydantic
import pytest

from tests.conftest import CONTRACTS, load_json

pytestmark = [
    pytest.mark.contract,
    pytest.mark.skipif(
        int(pydantic.VERSION.split(".")[0]) < 2,
        reason="analytics pipeline runs pydantic 2; this check runs once the service does too",
    ),
]

RECORDED = sorted((CONTRACTS / "examples" / "requests").glob("*.json"))


def pipeline_model():
    # Mirrors the pipeline's own model (analytics/facts.py in their repo).
    from pydantic import BaseModel

    from playback_session.models import Session

    class PlaybackFact(BaseModel):
        session: Session
        ingest_region: str

    return PlaybackFact


@pytest.mark.parametrize("path", RECORDED, ids=lambda p: p.stem)
def test_pipeline_ingests_service_responses(path):
    response = load_json(path)["response"]
    fact = pipeline_model().model_validate({"session": response, "ingest_region": "sa-east-1"})
    assert fact.session.session_id == response["session_id"]


@pytest.mark.parametrize("path", RECORDED, ids=lambda p: p.stem)
def test_pipeline_output_keeps_session_wire_format(path):
    # The pipeline writes facts with model_dump_json(); downstream warehouse
    # loaders expect the session block exactly as the service publishes it.
    response = load_json(path)["response"]
    fact = pipeline_model().model_validate({"session": response, "ingest_region": "sa-east-1"})
    assert json.loads(fact.model_dump_json())["session"] == response
