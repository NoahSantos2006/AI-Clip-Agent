# LANGGRAPH
from clipbot.agent.nodes import researcher, State

# PYTEST
from types import SimpleNamespace
from unittest.mock import Mock

def test_researcher_parses_reply():
    state = {"Youtube_Data": {}, "Twitch_Data": {}}
    fake_llm = Mock()
    fake_llm.invoke.return_value = SimpleNamespace(content='{"candidates": []}')
    result = researcher(state=state, llm=fake_llm)
    assert result == {"Research": {"candidates": []}}