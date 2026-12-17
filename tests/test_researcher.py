# LANGGRAPH
from clipbot.agent.nodes import researcher, State
from clipbot.agent.schemas import ResearchOutput

# PYTEST
from types import SimpleNamespace
from unittest.mock import Mock

def test_researcher_returns_structured_output():
    state = {"Youtube_Data": {}, "Twitch_Data": {}}
    fake_llm = Mock()
    fake_llm.with_structured_output.return_value.invoke.return_value = ResearchOutput(candidates=[])
    result = researcher(state=state, llm=fake_llm)
    assert result == {"Research": {"candidates": []}}
    fake_llm.with_structured_output.assert_called_once_with(schema=ResearchOutput, method="json_schema")