import pytest
from src.tools import search_entities, get_entity_details, filter_by_constraints, calculate_match_score, draft_outreach
from src.validator import validate_recommendations

def test_search_entities():
    # Search for known supplier
    res = search_entities("EcoPack", "supplier")
    assert len(res) >= 1
    assert any(x["id"] == "SUP-001" for x in res)

def test_filter_by_constraints():
    entities = [
        {
            "id": "SUP-001",
            "locations": ["Bengaluru", "Karnataka"],
            "certifications": ["food-grade"],
            "maximum_capacity": 50000,
            "delivery_days": 15,
            "type": "supplier"
        },
        {
            "id": "SUP-005",
            "locations": ["Coimbatore", "Tamil Nadu"],
            "certifications": ["food-grade"],
            "maximum_capacity": 80000,
            "delivery_days": 45,
            "type": "supplier"
        }
    ]
    
    # Filter by capacity & delivery days
    constraints = {
        "locations": ["South India"],
        "certifications": ["food-grade"],
        "minimum_capacity": 10000,
        "maximum_delivery_days": 30
    }
    
    filtered = filter_by_constraints(entities, constraints)
    # SUP-001 satisfies all constraints. SUP-005 fails maximum_delivery_days (45 > 30).
    assert len(filtered) == 1
    assert filtered[0]["id"] == "SUP-001"

def test_match_scoring():
    entity = {
        "id": "SUP-001",
        "name": "EcoPack Solutions",
        "type": "supplier",
        "locations": ["Bengaluru", "Karnataka"],
        "certifications": ["food-grade"],
        "maximum_capacity": 50000,
        "delivery_days": 15,
        "rating": 4.8,
        "description": "Premium manufacturer of food-grade biodegradable containers"
    }
    query_info = {
        "objective": "biodegradable container",
        "hard_constraints": {
            "locations": ["Karnataka"],
            "certifications": ["food-grade"],
            "minimum_capacity": 10000,
            "maximum_delivery_days": 30
        }
    }
    
    score_res = calculate_match_score(entity, query_info)
    assert "score" in score_res
    assert score_res["score"] > 0
    # Breakdown check
    bd = score_res["breakdown"]
    assert bd["location"] == 20.0
    assert bd["constraint_compliance"] == 25.0
    assert bd["reputation"] == 9.6

def test_validator():
    # Valid recommendations validation
    recs = [
        {
            "id": "SUP-001",
            "name": "EcoPack Solutions Bengaluru",
            "type": "supplier",
            "score": 72.1,
            "breakdown": {"relevance": 30.0, "location": 20.0, "constraint_compliance": 25.0, "capacity_availability": 7.5, "reputation": 9.6},
            "facts": {"locations": ["Bengaluru", "Karnataka"]}
        }
    ]
    query_info = {
        "objective": "biodegradable container",
        "entity_type": "supplier",
        "hard_constraints": {
            "locations": ["Karnataka"]
        },
        "requested_results": 1
    }
    
    val_res = validate_recommendations(recs, query_info)
    # The score in recommendations is 72.1, let's check validation outcome.
    # calculate_match_score for SUP-001 with this query_info:
    # location = 20, compliance = 25, reputation = 9.6, relevance = 30 (since 'biodegradable container' matches desc), capacity = 7.5 (50000/100000 * 15). Total = 92.1.
    # So 72.1 is incorrect, validator must catch it.
    assert val_res["valid"] is False
    assert any("Incorrect match score calculation" in err for err in val_res["errors"])

    # Test with correct score
    recs[0]["score"] = 92.1
    recs[0]["breakdown"] = {"relevance": 30.0, "location": 20.0, "constraint_compliance": 25.0, "capacity_availability": 7.5, "reputation": 9.6}
    val_res_correct = validate_recommendations(recs, query_info)
    assert val_res_correct["valid"] is True
