"""
Unit Tests for Central Orchestrator (Layer 4)
"""
import pytest
from unittest.mock import AsyncMock, patch
from services.orchestrator.intent.classifier import IntentClassifier
from services.orchestrator.graph.workflow import create_orchestrator_graph


@pytest.mark.asyncio
@patch("services.orchestrator.intent.classifier.get_llm_provider")
async def test_intent_classifier_hr(mock_get_llm):
    # Mock LLM response for HR query
    mock_llm = AsyncMock()
    mock_llm.complete.return_value.content = '{"intent": "hr_policy", "confidence": 0.95, "reasoning": "Asking about leave days"}'
    mock_get_llm.return_value = mock_llm

    classifier = IntentClassifier()
    res = await classifier.classify("How many leave days do I get?")
    
    assert res["intent"] == "hr_policy"
    assert res["confidence"] == 0.95


@pytest.mark.asyncio
@patch("services.orchestrator.intent.classifier.get_llm_provider")
async def test_intent_classifier_it(mock_get_llm):
    # Mock LLM response for IT query
    mock_llm = AsyncMock()
    mock_llm.complete.return_value.content = '{"intent": "it_support", "confidence": 0.88, "reasoning": "System is broken"}'
    mock_get_llm.return_value = mock_llm

    classifier = IntentClassifier()
    res = await classifier.classify("My mouse is not working")
    
    assert res["intent"] == "it_support"
    assert res["confidence"] == 0.88


def test_langgraph_workflow_edges():
    graph = create_orchestrator_graph()
    # Check that all nodes are present in compiled graph structure
    assert graph is not None
    # LangGraph CompiledGraph exposes get_graph() or nodes/edges
    node_names = [n for n in graph.get_graph().nodes.keys()]
    assert "load_memory" in node_names
    assert "detect_tenant" in node_names
    assert "classify_intent" in node_names
    assert "retrieve_knowledge" in node_names
    assert "execute_agent" in node_names
    assert "persist" in node_names
