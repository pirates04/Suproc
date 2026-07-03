import re
from src.dataset import get_entities_by_type, get_entity_by_id

def search_entities(query: str, entity_type: str) -> list:
    """
    Search entities of a specific type (supplier, professional, opportunity) by matching text query
    against name, description, materials, or skills.
    """
    entities = get_entities_by_type(entity_type)
    results = []
    query_lower = query.lower()
    
    for entity in entities:
        # Check matching fields
        name = entity.get("name", "").lower()
        desc = entity.get("description", "").lower()
        
        match = False
        if query_lower in name or query_lower in desc:
            match = True
        
        # Check specific collections
        for mat in entity.get("materials", []):
            if query_lower in mat.lower():
                match = True
        for skill in entity.get("skills", []):
            if query_lower in skill.lower():
                match = True
                
        if match:
            results.append(entity)
            
    return results

def get_entity_details(entity_id: str) -> dict:
    """
    Retrieves full details of an entity by its unique ID.
    """
    return get_entity_by_id(entity_id)

def standardize_constraints(constraints: dict) -> dict:
    if not isinstance(constraints, dict):
        return {}
    std = {}
    
    # 1. Locations mapping
    locations_keys = ["locations", "location", "cities", "states", "regions", "region"]
    for k in locations_keys:
        if k in constraints and constraints[k] is not None:
            val = constraints[k]
            if isinstance(val, str):
                std["locations"] = [val]
            elif isinstance(val, list):
                std["locations"] = val
            break
            
    # 2. Certifications mapping
    certs_keys = ["certifications", "certification", "certs", "cert", "required_certifications"]
    for k in certs_keys:
        if k in constraints and constraints[k] is not None:
            val = constraints[k]
            if isinstance(val, str):
                std["certifications"] = [val]
            elif isinstance(val, list):
                std["certifications"] = val
            break
            
    # 3. Minimum Capacity mapping
    cap_keys = ["minimum_capacity", "min_capacity", "capacity", "minimum_order_quantity", "min_order_quantity", "quantity", "min_order_qty", "volume"]
    for k in cap_keys:
        if k in constraints and constraints[k] is not None:
            try:
                val = constraints[k]
                if isinstance(val, (int, float)):
                    std["minimum_capacity"] = int(val)
                elif isinstance(val, str):
                    nums = re.findall(r'\d+', val)
                    if nums:
                        std["minimum_capacity"] = int(nums[0])
                break
            except Exception:
                pass
                
    # 4. Maximum Delivery Days mapping
    del_keys = ["maximum_delivery_days", "max_delivery_days", "delivery_days", "delivery_time", "max_delivery", "delivery_days_limit"]
    for k in del_keys:
        if k in constraints and constraints[k] is not None:
            try:
                val = constraints[k]
                if isinstance(val, (int, float)):
                    std["maximum_delivery_days"] = int(val)
                elif isinstance(val, str):
                    nums = re.findall(r'\d+', val)
                    if nums:
                        std["maximum_delivery_days"] = int(nums[0])
                break
            except Exception:
                pass

    # 5. Hourly Rate Limit mapping
    rate_keys = ["hourly_rate_limit", "rate_limit", "max_rate", "hourly_rate", "rate"]
    for k in rate_keys:
        if k in constraints and constraints[k] is not None:
            try:
                val = constraints[k]
                if isinstance(val, (int, float)):
                    std["hourly_rate_limit"] = float(val)
                elif isinstance(val, str):
                    nums = re.findall(r'\d+', val)
                    if nums:
                        std["hourly_rate_limit"] = float(nums[0])
                break
            except Exception:
                pass

    # 6. Availability Hours mapping
    avail_keys = ["availability_hours", "avail_hours", "hours", "availability_hours_per_week", "min_hours"]
    for k in avail_keys:
        if k in constraints and constraints[k] is not None:
            try:
                val = constraints[k]
                if isinstance(val, (int, float)):
                    std["availability_hours"] = int(val)
                elif isinstance(val, str):
                    nums = re.findall(r'\d+', val)
                    if nums:
                        std["availability_hours"] = int(nums[0])
                break
            except Exception:
                pass
    return std

def filter_by_constraints(entities: list, constraints: dict) -> list:
    constraints = standardize_constraints(constraints)
    """
    Filters a list of entities based on hard constraints.
    Supported constraints:
    - locations: list of strings (matches if any entity location is in the list, case-insensitive)
    - certifications: list of strings (matches if all listed certifications are present in the entity)
    - minimum_capacity: int (matches if entity maximum_capacity >= minimum_capacity)
    - maximum_delivery_days: int (matches if entity delivery_days <= maximum_delivery_days)
    - hourly_rate_limit: float (matches if professional hourly_rate <= hourly_rate_limit)
    - availability_hours: int (matches if professional availability_hours_per_week >= availability_hours)
    """
    filtered = []
    for entity in entities:
        keep = True
        
        # 1. Locations Constraint
        req_locations = constraints.get("locations")
        if req_locations:
            entity_locs = [loc.lower() for loc in entity.get("locations", [])]
            # Check if any requested location matches any entity location (e.g. "South India" or specific state)
            match_loc = False
            for req_loc in req_locations:
                req_loc_l = req_loc.lower()
                # Special handle "South India" region logic for our South India states: Karnataka, Tamil Nadu, Kerala, Andhra Pradesh
                if req_loc_l == "south india":
                    south_states = ["karnataka", "tamil nadu", "kerala", "andhra pradesh", "bengaluru", "chennai", "kochi", "coimbatore", "hubli", "nellore", "mangaluru", "vellore", "madurai", "vijayawada", "thrissur", "visakhapatnam", "belagavi", "kanyakumari", "salem", "udupi", "alappuzha", "tiruchirappalli", "guntur", "tumakuru", "shivamogga", "palakkad", "erode", "dharwad", "kolar", "hassan"]
                    if any(el in south_states for el in entity_locs):
                        match_loc = True
                        break
                # Direct match
                if any(req_loc_l in el or el in req_loc_l for el in entity_locs):
                    match_loc = True
                    break
            if not match_loc:
                keep = False

        # 2. Certifications Constraint
        req_certs = constraints.get("certifications")
        if req_certs:
            entity_certs = [c.lower() for c in entity.get("certifications", [])]
            for cert in req_certs:
                if cert.lower() not in entity_certs:
                    keep = False
                    break
                    
        # 3. Minimum Capacity Constraint
        req_capacity = constraints.get("minimum_capacity")
        if req_capacity is not None:
            max_capacity = entity.get("maximum_capacity")
            if max_capacity is None or max_capacity < req_capacity:
                keep = False

        # 4. Maximum Delivery Days Constraint
        max_delivery = constraints.get("maximum_delivery_days")
        if max_delivery is not None:
            del_days = entity.get("delivery_days")
            if del_days is None or del_days > max_delivery:
                keep = False

        # 5. Hourly Rate Limit (for Professionals)
        rate_limit = constraints.get("hourly_rate_limit")
        if rate_limit is not None:
            rate = entity.get("hourly_rate")
            if rate is None or rate > rate_limit:
                keep = False

        # 6. Availability Hours (for Professionals)
        req_hours = constraints.get("availability_hours")
        if req_hours is not None:
            avail = entity.get("availability_hours_per_week")
            if avail is None or avail < req_hours:
                keep = False

        if keep:
            filtered.append(entity)
            
    return filtered

def calculate_match_score(entity: dict, query_info: dict) -> dict:
    """
    Calculates a transparent score for an entity based on the parsed query info.
    Returns a dict with final score and a breakdown.
    
    Formula:
    - Product or skill relevance: 30%
    - Location suitability: 20%
    - Hard-constraint compliance: 25%
    - Availability or capacity: 15%
    - Reputation or previous performance: 10%
    """
    breakdown = {}
    
    # 1. Product/Skill Relevance (30 points)
    relevance_score = 0.0
    objective = query_info.get("objective", "").lower()
    entity_type = entity.get("type", "")
    
    # Text matching relevance
    desc = entity.get("description", "").lower()
    name = entity.get("name", "").lower()
    
    # Look for keywords in objective
    keywords = [kw for kw in re.findall(r'\w+', objective) if len(kw) > 3]
    matches = 0
    for kw in keywords:
        if kw in name or kw in desc:
            matches += 1
        # Check materials/skills
        for item in entity.get("materials", []) + entity.get("skills", []):
            if kw in item.lower():
                matches += 1
                
    if len(keywords) > 0:
        relevance_score = min(30.0, (matches / len(keywords)) * 30.0)
    else:
        relevance_score = 30.0 # No specific keywords, default max relevance
        
    breakdown["relevance"] = round(relevance_score, 1)

    # 2. Location Suitability (20 points)
    location_score = 0.0
    req_locations = query_info.get("hard_constraints", {}).get("locations") or query_info.get("preferences", {}).get("locations")
    
    if not req_locations:
        location_score = 20.0
    else:
        entity_locs = [loc.lower() for loc in entity.get("locations", [])]
        match_found = False
        for req_loc in req_locations:
            req_loc_l = req_loc.lower()
            if req_loc_l == "south india":
                south_states = ["karnataka", "tamil nadu", "kerala", "andhra pradesh", "bengaluru", "chennai", "kochi", "coimbatore", "hubli", "nellore", "mangaluru", "vellore", "madurai", "vijayawada", "thrissur", "visakhapatnam", "belagavi", "kanyakumari", "salem", "udupi", "alappuzha", "tiruchirappalli", "guntur", "tumakuru", "shivamogga", "palakkad", "erode", "dharwad", "kolar", "hassan"]
                if any(el in south_states for el in entity_locs):
                    match_found = True
                    break
            if any(req_loc_l in el or el in req_loc_l for el in entity_locs):
                match_found = True
                break
        if match_found:
            location_score = 20.0
        else:
            location_score = 0.0
            
    breakdown["location"] = round(location_score, 1)

    # 3. Hard-Constraint Compliance (25 points)
    # Check if this specific entity survives filter_by_constraints
    constraints = query_info.get("hard_constraints", {})
    passes_constraints = len(filter_by_constraints([entity], constraints)) > 0
    constraint_score = 25.0 if passes_constraints else 0.0
    breakdown["constraint_compliance"] = round(constraint_score, 1)

    # 4. Availability or Capacity (15 points)
    ac_score = 0.0
    if entity_type == "supplier":
        # Based on capacity headroom
        req_capacity = constraints.get("minimum_capacity") or 0
        max_capacity = entity.get("maximum_capacity", 0)
        if max_capacity > 0:
            # High capacity is favorable, scale from 0 to 15
            ac_score = min(15.0, (max_capacity / 100000.0) * 15.0)
            if req_capacity > 0 and max_capacity >= req_capacity:
                ac_score = max(ac_score, 10.0) # baseline of 10 if constraint satisfied
    elif entity_type == "professional":
        # Availability hours
        avail_hours = entity.get("availability_hours_per_week", 0)
        ac_score = min(15.0, (avail_hours / 40.0) * 15.0)
    else:
        ac_score = 15.0 # Opportunity or other
        
    breakdown["capacity_availability"] = round(ac_score, 1)

    # 5. Reputation / Rating (10 points)
    rating = entity.get("rating", 0.0)
    reputation_score = (rating / 5.0) * 10.0
    breakdown["reputation"] = round(reputation_score, 1)

    # Calculate final total
    total = sum(breakdown.values())
    
    return {
        "score": round(total, 1),
        "breakdown": breakdown
    }

def draft_outreach(entity: dict, context: str) -> str:
    """
    Drafts an outreach message template.
    """
    entity_name = entity.get("name", "Supplier")
    entity_id = entity.get("id", "N/A")
    entity_type = entity.get("type", "supplier")
    
    if entity_type == "supplier":
        msg = (
            f"Subject: Inquiry regarding biodegradable food-grade packaging containers - Suproc Network\n\n"
            f"Dear {entity_name} team,\n\n"
            f"We found your company on the Suproc network (ID: {entity_id}). We are a sustainable food-packaging startup "
            f"interested in your biodegradable container offerings.\n\n"
            f"Our initial requirement is {context}.\n"
            f"Please let us know your pricing, lead times, and availability to discuss this requirement further.\n\n"
            f"Best regards,\n"
            f"[Startup Procurement Team]"
        )
    elif entity_type == "professional":
        msg = (
            f"Subject: Opportunity collaboration request - Suproc Network\n\n"
            f"Dear {entity_name},\n\n"
            f"We noticed your profile on the Suproc network (ID: {entity_id}) and are impressed by your background in "
            f"{', '.join(entity.get('skills', []))}.\n\n"
            f"We are looking for expertise regarding: {context}.\n"
            f"Please let us know your availability for a brief call to discuss how we might collaborate.\n\n"
            f"Best regards,\n"
            f"[Business Team]"
        )
    else:
        msg = (
            f"Draft action to apply for Opportunity {entity_id} ({entity.get('title', '')}).\n"
            f"Proposed response text: 'We are interested in collaborating on this opportunity. Our skills align with "
            f"your requirements.'"
        )
        
    return msg
