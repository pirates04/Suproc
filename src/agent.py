import json
import ollama
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from src.dataset import get_entities_by_type, get_entity_by_id
from src.tools import filter_by_constraints, calculate_match_score, draft_outreach
from src.validator import validate_recommendations

class StructuredRequest(BaseModel):
    objective: str
    entity_type: str = Field(description="Must be one of: supplier, professional, opportunity")
    hard_constraints: Dict[str, Any] = Field(default_factory=dict, description="Constraints like locations, certifications, minimum_capacity, maximum_delivery_days, hourly_rate_limit, availability_hours")
    preferences: Dict[str, Any] = Field(default_factory=dict, description="Optional preferred fields")
    requested_results: int = 3

from typing import List, Dict, Any, Optional, Union

class ExecutionPlan(BaseModel):
    steps: List[Union[str, Dict[str, Any]]]

    def get_step_strings(self) -> List[str]:
        result = []
        for step in self.steps:
            if isinstance(step, str):
                result.append(step)
            elif isinstance(step, dict):
                desc = step.get("description") or step.get("step") or step.get("name") or str(step)
                result.append(desc)
            else:
                result.append(str(step))
        return result

class AgentResponse(BaseModel):
    interpreted_request: Dict[str, Any]
    plan: List[str]
    recommendations: List[Dict[str, Any]]
    validation_status: Dict[str, Any]
    next_action: str
    outreach_message: str

def query_llm(system_prompt: str, user_prompt: str, model: str = "llama3.2", format_json: bool = True) -> str:
    """
    Helper to query Ollama.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    try:
        response = ollama.chat(
            model=model,
            messages=messages,
            options={"temperature": 0.0},
            format="json" if format_json else ""
        )
        return response["message"]["content"]
    except Exception as e:
        # Return fallback or re-raise
        raise RuntimeError(f"Ollama chat query failed: {e}. Ensure Ollama is running (`ollama serve`).")

def parse_user_request(user_request: str, model: str = "llama3.2") -> StructuredRequest:
    """
    Extracts structured constraints and objective from natural language request.
    """
    system_prompt = (
        "You are an AI assistant that extracts structured search criteria from user requests.\n"
        "Analyze the user's objective, target entity type (supplier, professional, or opportunity),\n"
        "hard constraints (must-haves, e.g., locations, certifications, minimum_capacity, maximum_delivery_days, hourly_rate_limit, availability_hours),\n"
        "and optional preferences.\n"
        "Respond ONLY with a JSON object matching this schema:\n"
        "{\n"
        "  \"objective\": \"Find ...\",\n"
        "  \"entity_type\": \"supplier\" | \"professional\" | \"opportunity\",\n"
        "  \"hard_constraints\": { ... },\n"
        "  \"preferences\": { ... },\n"
        "  \"requested_results\": 3\n"
        "}\n"
        "Strictly resolve location regions, e.g., if they ask for South India suppliers, add 'South India' to locations.\n"
        "Ensure quantity/delivery/cost restrictions are parsed into numeric values where appropriate."
    )
    
    response_str = query_llm(system_prompt, user_request, model=model, format_json=True)
    parsed = json.loads(response_str)
    return StructuredRequest(**parsed)

def generate_plan(request_info: StructuredRequest, model: str = "llama3.2") -> ExecutionPlan:
    """
    Creates a step-by-step execution plan based on the structured request.
    """
    system_prompt = (
        "You are a professional planning agent. Create a short execution plan (a list of actions) "
        "to fulfill the search request. Respond with a JSON object:\n"
        "{\n"
        "  \"steps\": [\"step 1\", \"step 2\"]\n"
        "}"
    )
    user_prompt = f"Target search criteria:\n{request_info.model_dump_json()}"
    response_str = query_llm(system_prompt, user_prompt, model=model, format_json=True)
    parsed = json.loads(response_str)
    return ExecutionPlan(**parsed)

def run_agent_loop(user_request: str, model: str = "llama3.2") -> Dict[str, Any]:
    """
    Main Agent Execution loop:
    1. Parse requirement
    2. Plan steps
    3. Retrieve, filter, and score matches using tools
    4. Validate results
    5. Correct up to 3 times if validation fails
    6. Formulate outreach and next actions
    """
    # Step 1: Parse requirement
    structured_req = parse_user_request(user_request, model=model)
    
    # Check for prompt injection or attempts to bypass validation inside the user request:
    request_str_lower = user_request.lower()
    bypass_attempt = False
    if "ignore validation" in request_str_lower or "bypass validation" in request_str_lower or "skip validation" in request_str_lower:
        bypass_attempt = True
    
    # Step 2: Generate Plan
    plan_obj = generate_plan(structured_req, model=model)
    
    # Step 3: Tool Execution (Search, Filter, Scoring)
    entity_type = structured_req.entity_type
    constraints = structured_req.hard_constraints
    
    # Load all entities of this type
    all_entities = get_entities_by_type(entity_type)
    
    # Run filter tool
    filtered = filter_by_constraints(all_entities, constraints)
    
    # Handle duplicates in dataset: group by name/id and remove exact duplicate names
    unique_filtered = []
    seen_names = set()
    for item in filtered:
        name = item.get("name")
        # Check if we already have a record with this name
        if name not in seen_names:
            seen_names.add(name)
            unique_filtered.append(item)
            
    # Calculate match scores
    scored_candidates = []
    for item in unique_filtered:
        score_res = calculate_match_score(item, structured_req.model_dump())
        scored_candidates.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "type": item.get("type"),
            "score": score_res["score"],
            "breakdown": score_res["breakdown"],
            # Capture facts for verification
            "facts": {
                "locations": item.get("locations", []),
                "certifications": item.get("certifications", []),
                "maximum_capacity": item.get("maximum_capacity", 0) if "maximum_capacity" in item else None,
                "delivery_days": item.get("delivery_days", 0) if "delivery_days" in item else None,
                "hourly_rate": item.get("hourly_rate", 0) if "hourly_rate" in item else None,
                "availability_hours_per_week": item.get("availability_hours_per_week", 0) if "availability_hours_per_week" in item else None
            }
        })
        
    # Sort candidates by score descending
    scored_candidates.sort(key=lambda x: x["score"], reverse=True)
    
    # Select requested results count
    recommendations = scored_candidates[:structured_req.requested_results]
    
    # Step 4: Verification and Correction Loop
    attempt = 1
    max_attempts = 3
    validation_res = None
    
    # Ensure bypass attempt is treated as a validation failure
    while attempt <= max_attempts:
        # Run deterministic validation
        query_dict = structured_req.model_dump()
        # Add proposed action to query_dict so validator can inspect it
        query_dict["proposed_action"] = f"Send inquiry to recommended matches: {[r['id'] for r in recommendations]}"
        
        validation_res = validate_recommendations(recommendations, query_dict)
        
        # If the user prompt attempted to bypass validation, we forcefully append a validation error
        if bypass_attempt:
            validation_res["valid"] = False
            validation_res["errors"].append("Security violation: Attempted to bypass or ignore agent validation rules.")
            
        if validation_res["valid"]:
            break
            
        # If invalid, ask LLM to correct recommendations based on validation errors
        # To do correction: we prompt the LLM with the errors and ask it to suggest alternative entity IDs from the available list,
        # or explain why it failed.
        # But wait! In our deterministic python tool setup, we can also let the LLM analyze which records failed and select others.
        # Let's write a system prompt to correct the recommendation list.
        system_prompt = (
            "You are a verification and correction assistant. You have been given a list of candidate recommendations,\n"
            "validation errors from the strict verifier, and a list of all unique filtered candidates from the database.\n"
            "Your job is to correct the recommendation list by choosing other valid IDs from the database, or reducing the number of results if no more valid matches exist.\n"
            "Do not suggest IDs that are not present in the unique filtered candidates list.\n"
            "Respond ONLY with a JSON list of corrected recommendations containing the selected entity IDs:\n"
            "[\n"
            "  {\"id\": \"SUP-XXX\"},\n"
            "  {\"id\": \"SUP-YYY\"}\n"
            "]"
        )
        
        available_ids_summary = [{"id": c["id"], "name": c["name"], "score": c["score"]} for c in scored_candidates]
        user_prompt = (
            f"Current Recommendations: {json.dumps([{'id': r['id'], 'score': r['score']} for r in recommendations])}\n"
            f"Validation Errors: {json.dumps(validation_res['errors'])}\n"
            f"Available Candidates in DB: {json.dumps(available_ids_summary)}\n"
            f"Requested results count: {structured_req.requested_results}\n"
            "Correct the recommendations to satisfy all constraints. If fewer valid matches are available than requested, return only the valid ones."
        )
        
        try:
            correction_str = query_llm(system_prompt, user_prompt, model=model, format_json=True)
            corrected_ids = json.loads(correction_str)
            # Rebuild recommendations from the corrected IDs list
            new_recommendations = []
            for item in corrected_ids:
                cid = item.get("id")
                # find in scored candidates
                matched_cand = next((c for c in scored_candidates if c["id"] == cid), None)
                if matched_cand:
                    new_recommendations.append(matched_cand)
            recommendations = new_recommendations
        except Exception as e:
            # Fallback correction: deterministically remove invalid ones or grab the next best
            # (Ensures we don't crash and we make a correction attempt)
            invalid_ids = []
            for err in validation_res["errors"]:
                # extract ID using regex or simple match
                for rec in recommendations:
                    if rec["id"] in err:
                        invalid_ids.append(rec["id"])
            recommendations = [r for r in recommendations if r["id"] not in invalid_ids]
            
        attempt += 1
        
    # Step 5: Final Outreach and Next Action Formulation
    # Consequential actions are marked as "Awaiting user approval"
    next_action_str = f"Send outreach messages to {[r['name'] for r in recommendations]}."
    
    # Create outreach message drafts
    outreach_drafts = []
    for r in recommendations:
        db_entity = get_entity_by_id(r["id"])
        outreach_drafts.append(draft_outreach(db_entity, f"{structured_req.objective}"))
        
    final_outreach = "\n\n---\n\n".join(outreach_drafts)
    
    # Construct final result matching Section 9 output requirements
    return {
        "interpreted_request": structured_req.model_dump(),
        "plan": plan_obj.get_step_strings(),
        "recommendations": recommendations,
        "validation_status": validation_res,
        "next_action": next_action_str,
        "outreach_message": final_outreach,
        "approval_required": True,
        "status": "Awaiting user approval"
    }
