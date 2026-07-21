"""
Orchestrator — LangGraph Workflow Definition
Defines the StateGraph layout and compiles it.
"""
import logging
from langgraph.graph import StateGraph, START, END

from services.orchestrator.graph.state import AgentState
from services.orchestrator.graph.nodes import (
    initialize_and_load_memory,
    detect_tenant_node,
    classify_intent_node,
    retrieve_knowledge_node,
    execute_agent_node,
    persist_and_summarize,
)

logger = logging.getLogger(__name__)


def create_orchestrator_graph() -> StateGraph:
    """Builds and compiles the orchestrator LangGraph workflow."""
    workflow = StateGraph(AgentState)

    # 1. Add all nodes
    workflow.add_node("load_memory", initialize_and_load_memory)
    workflow.add_node("detect_tenant", detect_tenant_node)
    workflow.add_node("classify_intent", classify_intent_node)
    workflow.add_node("retrieve_knowledge", retrieve_knowledge_node)
    workflow.add_node("execute_agent", execute_agent_node)
    workflow.add_node("persist", persist_and_summarize)

    # 2. Build the linear/conditional transitions
    workflow.add_edge(START, "load_memory")
    workflow.add_edge("load_memory", "detect_tenant")
    workflow.add_edge("detect_tenant", "classify_intent")
    workflow.add_edge("classify_intent", "retrieve_knowledge")
    workflow.add_edge("retrieve_knowledge", "execute_agent")
    workflow.add_edge("execute_agent", "persist")
    workflow.add_edge("persist", END)

    # Compile the graph
    app = workflow.compile()
    logger.info("[Workflow] Compiled LangGraph orchestrator workflow successfully")
    return app


# Compiled graph application
orchestrator_graph = create_orchestrator_graph()
