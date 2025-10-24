import requests
import json
from typing import Dict, Any
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

# Initialize Rich console for pretty output
console = Console()

def test_company_research(company: str, objective: str) -> Dict[Any, Any]:
    """
    Test the company research API endpoint.
    
    Args:
        company: Name of the company to research
        objective: What information to find about the company
        
    Returns:
        Dict containing the API response
    """
    url = "http://localhost:8000/research"
    
    payload = {
        "company": company,
        "objective": objective
    }
    
    try:
        console.print(f"\n[yellow]Testing API with:[/yellow]")
        console.print(Panel(json.dumps(payload, indent=2), title="Request"))
        
        response = requests.post(url, json=payload)
        response.raise_for_status()  # Raise exception for non-200 status codes
        
        result = response.json()
        
        # Create a pretty table for the results
        table = Table(title=f"Results for {company}", show_header=True)
        table.add_column("Field", style="cyan")
        table.add_column("Value", style="green")
        
        # Add basic info
        table.add_row("Company", company)
        table.add_row("Objective", objective)
        
        # Add the data from response
        if isinstance(result.get('data'), dict):
            for key, value in result['data'].items():
                table.add_row(
                    str(key),
                    str(value) if not isinstance(value, (dict, list)) else json.dumps(value, indent=2)
                )
        
        console.print("\n[green]✓ API Test Successful[/green]")
        console.print(table)
        
        return result
        
    except requests.exceptions.ConnectionError:
        console.print("\n[red]Error: Could not connect to the API. Make sure the server is running.[/red]")
        console.print("[yellow]Hint: Run 'python company_agent.py --api' to start the server[/yellow]")
        return None
        
    except requests.exceptions.HTTPError as e:
        console.print(f"\n[red]Error: API returned status code {e.response.status_code}[/red]")
        console.print(Panel(e.response.text, title="Error Details"))
        return None
        
    except Exception as e:
        console.print(f"\n[red]Error: An unexpected error occurred: {str(e)}[/red]")
        return None

def run_tests():
    """Run a series of test cases"""
    test_cases = [
        {
            "company": "Tesla",
            "objective": "latest quarterly financial results"
        },
        {
            "company": "Microsoft",
            "objective": "recent acquisitions and partnerships"
        },
        {
            "company": "Apple",
            "objective": "current product lineup and pricing"
        }
    ]
    
    console.print("[bold blue]Starting API Tests[/bold blue]")
    console.print("[yellow]Make sure the API server is running (python company_agent.py --api)[/yellow]\n")
    
    for test_case in test_cases:
        test_company_research(test_case["company"], test_case["objective"])
        console.print("\n" + "-" * 80 + "\n")

if __name__ == "__main__":
    run_tests()
