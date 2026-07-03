import json
import os

DATASET_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "dataset.json")

def load_dataset():
    if not os.path.exists(DATASET_PATH):
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}. Run generate_dataset.py first.")
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def get_entities_by_type(entity_type: str):
    """
    Returns a list of entities matching the entity type.
    entity_type can be 'supplier', 'professional', or 'opportunity'
    """
    data = load_dataset()
    if entity_type == "supplier" or entity_type == "business":
        return data.get("suppliers", [])
    elif entity_type == "professional":
        return data.get("professionals", [])
    elif entity_type == "opportunity" or entity_type == "project" or entity_type == "bounty":
        return data.get("opportunities", [])
    return []

def get_entity_by_id(entity_id: str):
    """
    Finds a single entity by ID across all categories.
    """
    data = load_dataset()
    for cat in ["suppliers", "professionals", "opportunities"]:
        for item in data.get(cat, []):
            if item.get("id") == entity_id:
                return item
    return None
