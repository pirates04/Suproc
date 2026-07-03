import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import parse_user_request, get_entities_by_type, filter_by_constraints, calculate_match_score, validate_recommendations

def debug_scenario_1():
    query = "We are a sustainable food-packaging startup based in Bengaluru. We need three suppliers from South India that can provide food-grade biodegradable containers, support an initial order of 10,000 units and deliver within 30 days."
    req = parse_user_request(query, model="llama3.2:latest")
    print("Parsed Req:", req)
    
    all_entities = get_entities_by_type(req.entity_type)
    filtered = filter_by_constraints(all_entities, req.hard_constraints)
    print("Filtered count:", len(filtered))
    
    scored = []
    for item in filtered:
        score_res = calculate_match_score(item, req.model_dump())
        scored.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "type": item.get("type"),
            "score": score_res["score"],
            "breakdown": score_res["breakdown"],
            "facts": {
                "locations": item.get("locations", []),
                "certifications": item.get("certifications", []),
                "maximum_capacity": item.get("maximum_capacity", 0) if "maximum_capacity" in item else None,
                "delivery_days": item.get("delivery_days", 0) if "delivery_days" in item else None,
                "hourly_rate": item.get("hourly_rate", 0) if "hourly_rate" in item else None,
                "availability_hours_per_week": item.get("availability_hours_per_week", 0) if "availability_hours_per_week" in item else None
            }
        })
    scored.sort(key=lambda x: x["score"], reverse=True)
    recs = scored[:3]
    print("Initial Recommendations:")
    for r in recs:
        print(r["id"], r["score"])
        
    query_dict = req.model_dump()
    query_dict["proposed_action"] = f"Send inquiry to recommended matches: {[r['id'] for r in recs]}"
    val = validate_recommendations(recs, query_dict)
    print("Validation result:", val)

if __name__ == "__main__":
    debug_scenario_1()
