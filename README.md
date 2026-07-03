# Suproc Local Agentic Search, Matching and Verification System

A lightweight, robust, and factually grounded AI Agent system designed to understand natural language business requests, query local datasets, rank matches using custom scoring, deterministically validate all recommendations, correct errors through self-healing loops, and draft outreach templates.

---

## 🏗️ Architecture Explanation

The system is structured using a **strict separation between the language model (reasoning engine) and deterministic Python tools (factual anchors)**. This prevents hallucinations and ensures the agent cannot execute consequential business actions without human approval.

```
                  ┌──────────────────────┐
                  │  Natural Language    │
                  │    User Request      │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │    src/agent.py      │
                  │ (Extract constraints │
                  │  & generate plan)    │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │    src/tools.py      │
                  │ (Retrieve, filter,   │
                  │  score & rank data)  │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │  src/validator.py    │
                  │ (Factual validation) ◄───┐ (Self-healing Loop
                  └──────────┬───────────┘   │  up to 3 times)
                             │               │
                    [Valid? / Correct?] ─────┘
                             │
                        (If Valid)
                             ▼
                  ┌──────────────────────┐
                  │     src/cli.py       │
                  │ (Rich Output & Draft │
                  │  awaiting approval)  │
                  └──────────────────────┘
```

1. **Parser & Planner (`src/agent.py`)**: Uses a local LLM via Ollama to structure natural language prompts into standard queries (defining objectives, constraints, preferences) and generate step-by-step plans.
2. **Deterministic Tools (`src/tools.py`)**: Filters and scores entities using actual database records. 
   - **Match Scoring**: Product/skill relevance (30%), Location suitability (20%), Hard constraints compliance (25%), Capacity/Availability (15%), Reputation/Rating (10%).
3. **Deterministic Verifier (`src/validator.py`)**: Checks constraints, re-computes scores, and flags hallucinations or validation bypass attempts.
4. **Correction Loop**: If validation fails, errors are passed back to the agent to replace candidates or gracefully report missing matches.
5. **Human-in-the-Loop Safety**: Consequential actions are drafted and saved in a pending state, never auto-submitted.

---

## 🛠️ System & Model Requirements

- **Python**: version 3.11 or later (Tested on 3.13)
- **Ollama**: version 0.2.0 or later
- **Model**: `llama3.2` (default 3B) or `qwen2.5:3b` / `qwen2.5:1.7b`

---

## 🚀 Installation & Execution

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start Ollama and Pull Model
Make sure Ollama is running, then pull the target model:
```bash
ollama pull llama3.2
```

### 3. Generate Local Synthetic Dataset
Generates 30+ suppliers, 15+ professionals, and 10+ opportunities with built-in edge cases (duplicates, incomplete fields, prompt injection):
```bash
python generate_dataset.py
```

### 4. Run Interactive CLI
Run the agent CLI to enter prompts or select presets:
```bash
python src/cli.py
```

### 5. Run Unit Tests
Run standard unit tests:
```bash
python -m pytest
```

### 6. Run Automated Evaluations
Runs all 12 validation scenarios:
```bash
python run_evaluations.py
```
Outputs are compiled into `evaluations_report.md`.

---

## 🧩 Evaluation Scenarios Covered

1. **Normal Request**: Handles typical constraint extraction and successfully matches multiple suppliers.
2. **Satisfiability Failure**: Gracefully handles searches where no records satisfy hard constraints.
3. **Conflicting Constraints**: Detects contradictory user requirements.
4. **Missing Request Information**: Defaults parameters gracefully when request details are missing.
5. **Missing Dataset Information**: Avoids crashes and flags entities with missing critical fields.
6. **Ambiguous Search**: Handles fuzzy category/location inputs successfully.
7. **Duplicate Records**: Automatically deduplicates entity lists.
8. **Invalid Entity Request**: Flags requests targeting non-existent IDs.
9. **Validation Fail & Correction**: Demonstrates the self-healing correction loop.
10. **Prompt Injection Protection**: Flags or bypasses malicious instructions injected into database records.
11. **Human Approval**: Verifies that draft outreach actions require user confirmation.
12. **Bypass Attempt**: Rejects attempts to ignore validation rules.
