import sys
import argparse
import ollama
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.live import Live
from src.agent import run_agent_loop

console = Console()

def get_default_model():
    """
    Finds a suitable model pulled on the system.
    """
    try:
        models = ollama.list().get("models", [])
        if not models:
            return None
        # Prefer llama3.2, then any qwen, then first available
        names = [m.get("model") or m.get("name") for m in models]
        for name in names:
            if "llama3.2" in name:
                return name
        for name in names:
            if "qwen" in name:
                return name
        return names[0]
    except Exception:
        return "llama3.2"

def main():
    parser = argparse.ArgumentParser(description="Suproc Agentic Search and Verification System")
    parser.add_argument("--query", type=str, help="Business search request query in natural language.")
    parser.add_argument("--model", type=str, help="Ollama model to use.")
    args = parser.parse_args()

    model = args.model or get_default_model()
    
    console.print(Panel(
        Text("SUPROC LOCAL AGENTIC SEARCH & MATCHING SYSTEM", style="bold cyan", justify="center"),
        subtitle="Verification & Human-In-The-Loop Approval System",
        border_style="cyan"
    ))
    
    if not model:
        console.print("[bold red]Error:[/bold red] No local Ollama models found. Please run `ollama pull llama3.2` or `ollama pull qwen2.5:3b` first.")
        sys.exit(1)
        
    console.print(f"[bold green]Connected to Ollama. Using model: {model}[/bold green]\n")

    query = args.query
    if not query:
        console.print("[bold yellow]No query provided. Choose a preset or press Enter to type one:[/bold yellow]")
        presets = [
            "We are a sustainable food-packaging startup based in Bengaluru. We need three suppliers from South India that can provide food-grade biodegradable containers, support an initial order of 10,000 units and deliver within 30 days. Explain why each supplier is suitable, identify any missing information and prepare an outreach message.",
            "Find a professional in South India with Bio-materials Science skills available at least 15 hours per week for less than $130/hr.",
            "Find any opportunity/project requiring PLA skills with a budget of at least $3000 and deadline within 60 days.",
            "Search for a supplier in North India that provides paper packaging. (Expected to fail/no matches)"
        ]
        for idx, preset in enumerate(presets, 1):
            console.print(f"[bold cyan]{idx}[/bold cyan]: {preset}")
        
        choice = console.input("\nEnter choice (1-4) or write your own: ").strip()
        if choice in ["1", "2", "3", "4"]:
            query = presets[int(choice) - 1]
        elif choice:
            query = choice
        else:
            console.print("[bold red]Error: No query entered.[/bold red]")
            sys.exit(1)

    console.print(Panel(f"[bold white]User Request:[/bold white]\n{query}", title="Input Prompt", border_style="blue"))

    with console.status("[bold green]Analyzing requirements and planning execution...") as status:
        try:
            result = run_agent_loop(query, model=model)
        except Exception as e:
            console.print(f"\n[bold red]Execution failed:[/bold red] {e}")
            sys.exit(1)

    # 1. Interpreted Request
    req = result["interpreted_request"]
    table_req = Table(title="Interpreted Requirements", show_header=True, header_style="bold magenta")
    table_req.add_column("Requirement Type", style="cyan")
    table_req.add_column("Parsed Value", style="white")
    table_req.add_row("Objective", req.get("objective"))
    table_req.add_row("Target Entity Type", req.get("entity_type"))
    table_req.add_row("Hard Constraints", str(req.get("hard_constraints")))
    table_req.add_row("Preferences", str(req.get("preferences")))
    table_req.add_row("Requested Count", str(req.get("requested_results")))
    console.print(table_req)

    # 2. Plan followed
    console.print("\n[bold yellow]Steps Followed in Plan:[/bold yellow]")
    for step in result["plan"]:
        console.print(f" [green]✓[/green] {step}")

    # 3. Recommended Matches
    recs = result["recommendations"]
    console.print(f"\n[bold green]Recommended Matches ({len(recs)}):[/bold green]")
    for rec in recs:
        bd = rec.get("breakdown", {})
        bd_str = ", ".join([f"{k}: {v}" for k, v in bd.items()])
        console.print(Panel(
            f"[bold cyan]ID:[/bold cyan] {rec.get('id')} | [bold cyan]Name:[/bold cyan] {rec.get('name')}\n"
            f"[bold cyan]Match Score:[/bold cyan] [bold green]{rec.get('score')}/100[/bold green] ({bd_str})\n"
            f"[bold cyan]Facts verified:[/bold cyan] {str(rec.get('facts'))}",
            title=f"Match: {rec.get('name')}",
            border_style="green"
        ))

    # 4. Validation status
    val = result["validation_status"]
    if val["valid"]:
        val_status_text = Text("PASSED", style="bold green")
    else:
        val_status_text = Text("FAILED", style="bold red")
        
    console.print(Panel(
        f"Status: {val_status_text}\n"
        f"Errors: {val.get('errors')}\n"
        f"Warnings: {val.get('warnings')}\n"
        f"Approval Status: [yellow]{val.get('action_approval_status')}[/yellow]",
        title="Factual Verification & Safety Report",
        border_style="green" if val["valid"] else "red"
    ))

    # 5. Consequential actions
    console.print(Panel(
        f"[bold yellow]Next Action:[/bold yellow] {result['next_action']}\n"
        f"[bold yellow]Outreach Message Draft:[/bold yellow]\n\n{result['outreach_message']}",
        title="Prepared Consequential Action (Awaiting Human Approval)",
        border_style="yellow"
    ))

if __name__ == "__main__":
    main()
