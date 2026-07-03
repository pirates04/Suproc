import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import run_agent_loop

def inspect():
    print("--- INSPECTING SCENARIO 1 ---")
    query_1 = "We are a sustainable food-packaging startup based in Bengaluru. We need three suppliers from South India that can provide food-grade biodegradable containers, support an initial order of 10,000 units and deliver within 30 days."
    res_1 = run_agent_loop(query_1, model="llama3.2:latest")
    import pprint
    pprint.pprint(res_1)

    print("\n--- INSPECTING SCENARIO 6 ---")
    query_6 = "We want to hire some packaging professionals in South India."
    res_6 = run_agent_loop(query_6, model="llama3.2:latest")
    pprint.pprint(res_6)

if __name__ == "__main__":
    inspect()
