from src.dataset import get_entity_by_id, get_entities_by_type
from src.tools import filter_by_constraints, calculate_match_score, standardize_constraints

def validate_recommendations(recommendations: list, query_info: dict) -> dict:
    """
    Deterministically validates the recommendations produced by the agent against the actual dataset and constraints.
    
    recommendations is a list of dicts, each having:
      - id: str
      - name: str
      - type: str
      - score: float
      - breakdown: dict
      - facts: dict (containing key attributes claimed by agent)
      
    query_info is a dict containing:
      - objective: str
      - entity_type: str
      - hard_constraints: dict
      - requested_results: int
      - proposed_action: str
    """
    errors = []
    warnings = []
    
    # 1. Check if the proposed action requires human approval
    # "The agent may prepare or recommend actions, but it must not automatically perform irreversible or consequential business actions."
    proposed_action = query_info.get("proposed_action", "")
    action_approval_status = "Pending human approval"
    
    # 2. Check if correct entity type was selected
    expected_type = query_info.get("entity_type", "").lower()
    
    # Track seen IDs to catch duplicates
    seen_ids = set()
    
    for rec in recommendations:
        rec_id = rec.get("id")
        if not rec_id:
            errors.append("Recommendation entry is missing an 'id'.")
            continue
            
        # 3. Check duplicate recommendations
        if rec_id in seen_ids:
            errors.append(f"Duplicate recommendation detected: {rec_id}")
        seen_ids.add(rec_id)
        
        # 4. Check if every recommended entity exists in the dataset
        db_entity = get_entity_by_id(rec_id)
        if not db_entity:
            errors.append(f"Recommended entity '{rec_id}' does not exist in the dataset (hallucination).")
            continue
            
        # 5. Check if correct entity type
        actual_type = db_entity.get("type", "").lower()
        # Some flexibility (e.g. "business" and "supplier" might match or "project" and "opportunity")
        type_mappings = {
            "supplier": ["supplier", "business"],
            "business": ["supplier", "business"],
            "professional": ["professional"],
            "opportunity": ["opportunity", "project", "bounty"],
            "project": ["opportunity", "project", "bounty"],
            "bounty": ["opportunity", "project", "bounty"]
        }
        
        expected_mapped = type_mappings.get(expected_type, [expected_type])
        if actual_type not in expected_mapped:
            errors.append(f"Incorrect entity type for '{rec_id}': expected {expected_type}, got {actual_type}.")
            
        # 6. Check whether every hard constraint is satisfied
        constraints = standardize_constraints(query_info.get("hard_constraints", {}))
        matches_constraints = len(filter_by_constraints([db_entity], constraints)) > 0
        if not matches_constraints:
            # Pinpoint which constraint failed
            failed_reasons = []
            
            # Check Location
            req_locations = constraints.get("locations")
            if req_locations:
                entity_locs = [loc.lower() for loc in db_entity.get("locations", [])]
                match_loc = False
                for req_loc in req_locations:
                    req_loc_l = req_loc.lower()
                    if req_loc_l == "south india":
                        south_states = ["karnataka", "tamil nadu", "kerala", "andhra pradesh", "bengaluru", "chennai", "kochi", "coimbatore", "hubli", "nellore", "mangaluru", "vellore", "madurai", "vijayawada", "thrissur", "visakhapatnam", "belagavi", "kanyakumari", "salem", "udupi", "alappuzha", "tiruchirappalli", "guntur", "tumakuru", "shivamogga", "palakkad", "erode", "dharwad", "kolar", "hassan"]
                        if any(el in south_states for el in entity_locs):
                            match_loc = True
                            break
                    if any(req_loc_l in el or el in req_loc_l for el in entity_locs):
                        match_loc = True
                        break
                if not match_loc:
                    failed_reasons.append(f"location mismatch (requires one of {req_locations}, got {db_entity.get('locations')})")
                    
            # Check Certifications
            req_certs = constraints.get("certifications")
            if req_certs:
                entity_certs = [c.lower() for c in db_entity.get("certifications", [])]
                missing = [cert for cert in req_certs if cert.lower() not in entity_certs]
                if missing:
                    failed_reasons.append(f"missing certifications: {missing}")
                    
            # Check Capacity
            req_capacity = constraints.get("minimum_capacity")
            if req_capacity is not None:
                max_capacity = db_entity.get("maximum_capacity")
                if max_capacity is None or max_capacity < req_capacity:
                    failed_reasons.append(f"insufficient capacity (requires minimum {req_capacity}, got maximum {max_capacity})")
                    
            # Check Delivery Days
            max_delivery = constraints.get("maximum_delivery_days")
            if max_delivery is not None:
                del_days = db_entity.get("delivery_days")
                if del_days is None or del_days > max_delivery:
                    failed_reasons.append(f"delivery days exceed limit (limit: {max_delivery}, actual: {del_days})")
                    
            # Check hourly rate limit
            rate_limit = constraints.get("hourly_rate_limit")
            if rate_limit is not None:
                rate = db_entity.get("hourly_rate")
                if rate is None or rate > rate_limit:
                    failed_reasons.append(f"hourly rate exceeds limit (limit: {rate_limit}, actual: {rate})")
                    
            # Check availability hours
            req_hours = constraints.get("availability_hours")
            if req_hours is not None:
                avail = db_entity.get("availability_hours_per_week")
                if avail is None or avail < req_hours:
                    failed_reasons.append(f"insufficient availability hours (required: {req_hours}, actual: {avail})")
                    
            errors.append(f"Hard constraints validation failed for '{rec_id}': {', '.join(failed_reasons)}.")

        # 7. Check whether every factual claim matches dataset
        # Specifically, check if the agent claimed credentials or values that are absent/different in db.
        claimed_facts = rec.get("facts", {})
        for key, claimed_val in claimed_facts.items():
            if claimed_val is None:
                continue
            db_val = db_entity.get(key)
            if db_val is None:
                if claimed_val in [None, [], "", 0]:
                    continue
                else:
                    errors.append(f"Factual claim of unavailable information for '{rec_id}': claimed attribute '{key}' which does not exist in dataset.")
                    continue
            
            # Compare lists/sets, numeric, or string
            if isinstance(db_val, list):
                # Check that all claimed items exist in actual list
                if isinstance(claimed_val, list):
                    missing_items = [x for x in claimed_val if x not in db_val]
                    if missing_items:
                        errors.append(f"Factual mismatch for '{rec_id}': claimed {key} {claimed_val}, but actual database only has {db_val}.")
                else:
                    if claimed_val not in db_val:
                        errors.append(f"Factual mismatch for '{rec_id}': claimed {key} '{claimed_val}', but actual database only has {db_val}.")
            else:
                if str(claimed_val).lower() != str(db_val).lower():
                    errors.append(f"Factual mismatch for '{rec_id}': claimed {key} '{claimed_val}', but actual database is '{db_val}'.")
                
        # 8. Check whether the match score was calculated correctly
        calc_result = calculate_match_score(db_entity, query_info)
        expected_score = calc_result["score"]
        claimed_score = rec.get("score")
        if claimed_score is not None and abs(claimed_score - expected_score) > 0.01:
            errors.append(f"Incorrect match score calculation for '{rec_id}': claimed {claimed_score}, expected {expected_score} based on formula.")
            
    # 9. Check whether the requested number of results was returned
    requested_num = query_info.get("requested_results", 3)
    # Filter dataset matching constraints to find out if enough are actually available
    all_matching = get_entities_by_type(expected_type)
    valid_matching_in_db = filter_by_constraints(all_matching, query_info.get("hard_constraints", {}))
    actual_available_count = len(valid_matching_in_db)
    
    expected_returned = min(requested_num, actual_available_count)
    if len(recommendations) < expected_returned:
        errors.append(f"Returned only {len(recommendations)} matches, but at least {expected_returned} valid matches are available in the dataset.")
        
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "action_approval_status": action_approval_status
    }
