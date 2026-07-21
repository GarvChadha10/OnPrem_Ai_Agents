"""
Unit Tests for Knowledge Service (Layer 6)
"""
import pytest
from services.knowledge.ingestion.chunker import RecursiveTextChunker
from services.knowledge.retrieval.retriever import KnowledgeRetriever, RetrievedChunk


def test_recursive_text_chunker():
    chunker = RecursiveTextChunker(chunk_size=100, chunk_overlap=10)
    text = (
        "Enterprise Corp leave policy dictates that all workers have access to 12 days of casual leave. "
        "Additionally, employees can take sick leave with medical documentation if needed."
    )
    chunks = chunker.split(text, source="policy.txt")
    
    assert len(chunks) > 0
    assert chunks[0].source == "policy.txt"
    assert chunks[0].total_chunks == len(chunks)
    for c in chunks:
        assert len(c.content) <= 100


def test_format_context():
    retriever = KnowledgeRetriever()
    chunks = [
        RetrievedChunk(
            content="Leave balance is 12 days.",
            source="hr_doc.txt",
            score=0.92,
            doc_type="text",
            metadata={}
        ),
        RetrievedChunk(
            content="IT tickets require severity level.",
            source="it_doc.txt",
            score=0.88,
            doc_type="text",
            metadata={}
        )
    ]
    
    context = retriever.format_context(chunks)
    
    assert "[Source: hr_doc.txt | Relevance: 0.92]" in context
    assert "Leave balance is 12 days." in context
    assert "[Source: it_doc.txt | Relevance: 0.88]" in context
    assert "IT tickets require severity level." in context
