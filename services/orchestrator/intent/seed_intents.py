import os
import sys
import yaml
import numpy as np
from uuid import uuid4
from qdrant_client.models import PointStruct

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))

from services.orchestrator.intent.store import IntentStore, COLLECTION_NAME

def compute_empirical_threshold(store: IntentStore = None, examples_dict: dict = None) -> float:
    print("Computing empirical threshold across all intents...")
    if store is None:
        store = IntentStore.instance()
    if examples_dict is None:
        yaml_path = os.path.join(os.path.dirname(__file__), "../../../config/intent_examples.yaml")
        with open(yaml_path, "r") as f:
            examples_dict = yaml.safe_load(f)
    
    # Pre-embed everything
    embedded_examples = []
    for intent, phrases in examples_dict.items():
        for phrase in phrases:
            vec = store.embed(phrase)
            embedded_examples.append({"intent": intent, "phrase": phrase, "vector": vec})
            
    max_cross_contamination = 0.0
    
    # Pairwise comparison
    for a in embedded_examples:
        for b in embedded_examples:
            if a["intent"] != b["intent"]:
                # Cosine similarity
                dot = np.dot(a["vector"], b["vector"])
                norm_a = np.linalg.norm(a["vector"])
                norm_b = np.linalg.norm(b["vector"])
                sim = dot / (norm_a * norm_b)
                if sim > max_cross_contamination:
                    max_cross_contamination = float(sim)
                    
    print(f"Max cross-intent contamination score: {max_cross_contamination:.4f}")
    
    # The threshold is set just above the max cross-intent contamination score.
    #
    # IMPORTANT — floor rationale for multi-qa-MiniLM-L6-cos-v1:
    # This model produces sparse similarity distributions. Pairwise analysis of 189
    # intent examples shows:
    #   - Intra-intent pairs: mean=0.29, median=0.28, only 9.5% score above 0.55
    #   - Cross-intent pairs: max contamination=0.67, P99=0.37
    # Setting the floor at 0.82 means only 0.5% of same-intent pairs get a Tier-1
    # direct hit — effectively disabling Tier-1 for almost all real queries.
    # The correct floor for this model is 0.55:
    #   - 9.5% same-intent hit rate (fast, reliable Tier-1 path)
    #   - 0.07% cross-intent false positive rate (safely caught by Tier-2)
    # Tier-2 (disambiguation) and Tier-3 (full LLM) handle the remaining queries.
    threshold = max(0.55, max_cross_contamination + 0.01)
    
    # Save the threshold to a config file for the classifier to use
    threshold_path = os.path.join(os.path.dirname(__file__), "../../../config/intent_threshold.txt")
    with open(threshold_path, "w") as f:
        f.write(str(threshold))
        
    return threshold

def seed_qdrant(force=False):
    store = IntentStore.instance()
    yaml_path = os.path.join(os.path.dirname(__file__), "../../../config/intent_examples.yaml")
    
    if force:
        try:
            store.client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    store._ensure_collection()
    
    with open(yaml_path, "r") as f:
        data = yaml.safe_load(f)
        
    points = []
    total_phrases = 0
    for intent, phrases in data.items():
        for phrase in phrases:
            vector = store.embed(phrase)
            points.append(
                PointStruct(
                    id=str(uuid4()),
                    vector=vector,
                    payload={"intent": intent, "phrase": phrase}
                )
            )
            total_phrases += 1
            
    # Upsert to Qdrant
    print(f"Upserting {total_phrases} intent examples to Qdrant...")
    store.client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )
    print("Successfully seeded Qdrant.")
    
    # Compute threshold
    threshold = compute_empirical_threshold(store, data)
    print(f"🚀 Recommended 3-Tier Threshold is: {threshold:.4f}")
    
if __name__ == "__main__":
    seed_qdrant()
