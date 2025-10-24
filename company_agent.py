import os
import json
import time
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from openai import OpenAI
from serpapi.google_search import GoogleSearch

# ANSI color codes
class Colors:
    CYAN = '\033[96m'
    YELLOW = '\033[93m'
    GREEN = '\033[92m'
    RED = '\033[91m'
    MAGENTA = '\033[95m'
    BLUE = '\033[94m'
    RESET = '\033[0m'

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(title="Company Research API")

# Initialize clients
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
firecrawl_api_key = os.getenv("FIRECRAWL_API_KEY")
serp_api_key = os.getenv("SERP_API_KEY")

# Pydantic models
class CompanyRequest(BaseModel):
    company: str
    objective: str

class CompanyResponse(BaseModel):
    company: str
    objective: str
    data: dict | None

def search_google(query):
    """Search Google using SerpAPI and return top results."""
    print(f"{Colors.YELLOW}Searching Google for '{query}'...{Colors.RESET}")
    search = GoogleSearch({"q": query, "api_key": serp_api_key})
    return search.get_dict().get("organic_results", [])

def select_urls_with_r1(company, objective, serp_results):
    """
    Use R1's approach with gpt-4o-mini to select URLs from SERP results.
    Returns a list of URLs.
    """
    try:
        # Prepare the data for gpt-4o-mini (keeping R1's structure)
        serp_data = [{"title": r.get("title"), "link": r.get("link"), "snippet": r.get("snippet")} 
                     for r in serp_results if r.get("link")]

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a URL selector that always responds with valid JSON. You select URLs from the SERP results relevant to the company and objective. Your response must be a JSON object with a 'selected_urls' array property containing strings."
                },
                {
                    "role": "user",
                    "content": (
                        f"Company: {company}\n"
                        f"Objective: {objective}\n"
                        f"SERP Results: {json.dumps(serp_data)}\n\n"
                        "Return a JSON object with a property 'selected_urls' that contains an array "
                        "of URLs most likely to help meet the objective. Add a /* to the end of the URL if you think it should search all of the pages in the site. Do not return any social media links. For example: {\"selected_urls\": [\"https://example.com\", \"https://example2.com\"]}"
                    )
                }
            ]
        )

        try:
            # First try to parse as JSON
            result = json.loads(response.choices[0].message.content)
            if isinstance(result, dict) and "selected_urls" in result:
                urls = result["selected_urls"]
            else:
                # If JSON doesn't have the expected structure, fall back to text parsing
                response_text = response.choices[0].message.content
                urls = [line.strip() for line in response_text.split('\n') 
                       if line.strip().startswith(('http://', 'https://'))]
        except json.JSONDecodeError:
            # If JSON parsing fails, fall back to text parsing
            response_text = response.choices[0].message.content
            urls = [line.strip() for line in response_text.split('\n') 
                   if line.strip().startswith(('http://', 'https://'))]

        # Clean up URLs - remove wildcards and trailing slashes
        cleaned_urls = [url.replace('/*', '').rstrip('/') for url in urls]
        cleaned_urls = [url for url in cleaned_urls if url]

        if not cleaned_urls:
            print(f"{Colors.YELLOW}No valid URLs found.{Colors.RESET}")
            return []

        print(f"{Colors.CYAN}Selected URLs for extraction:{Colors.RESET}")
        for url in cleaned_urls:
            print(f"- {url}")

        return cleaned_urls

    except Exception as e:
        print(f"{Colors.RED}Error selecting URLs: {e}{Colors.RESET}")
        return []

def extract_company_info(urls, prompt, company, api_key):
    """Use requests to call Firecrawl's extract endpoint with selected URLs."""
    print(f"{Colors.YELLOW}Extracting structured data from the provided URLs using Firecrawl...{Colors.RESET}")
    
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}'
    }
    
    payload = {
        "urls": urls,
        "prompt": prompt + " for " + company,
        "enableWebSearch": True
    }
    
    try:
        response = requests.post(
            "https://api.firecrawl.dev/v1/extract",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        data = response.json()
        
        if not data.get('success'):
            print(f"{Colors.RED}API returned error: {data.get('error', 'No error message')}{Colors.RESET}")
            return None
        
        extraction_id = data.get('id')
        if not extraction_id:
            print(f"{Colors.RED}No extraction ID found in response.{Colors.RESET}")
            return None

        return poll_firecrawl_result(extraction_id, api_key)

    except requests.exceptions.RequestException as e:
        print(f"{Colors.RED}Request failed: {e}{Colors.RESET}")
        return None
    except json.JSONDecodeError as e:
        print(f"{Colors.RED}Failed to parse response: {e}{Colors.RESET}")
        return None
    except Exception as e:
        print(f"{Colors.RED}Failed to extract data: {e}{Colors.RESET}")
        return None

def poll_firecrawl_result(extraction_id, api_key, interval=5, max_attempts=36):
    """Poll Firecrawl API to get the extraction result."""
    url = f"https://api.firecrawl.dev/v1/extract/{extraction_id}"
    headers = {
        'Authorization': f'Bearer {api_key}'
    }

    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()

            if data.get('success') and data.get('data'):
                print(f"{Colors.GREEN}Data successfully extracted:{Colors.RESET}")
                print(json.dumps(data['data'], indent=2))
                return data['data']
            elif data.get('success') and not data.get('data'):
                time.sleep(interval)
            else:
                print(f"{Colors.RED}API Error: {data.get('error', 'No error message provided')}{Colors.RESET}")
                return None

        except requests.exceptions.RequestException:
            return None
        except json.JSONDecodeError:
            return None
        except Exception:
            return None

    print(f"{Colors.RED}Max polling attempts reached. Extraction did not complete in time.{Colors.RESET}")
    return None

@app.post("/research", response_model=CompanyResponse)
async def research_company(request: CompanyRequest):
    """
    Research a company based on provided objective.
    """
    try:
        # Search for company information
        serp_results = search_google(request.company)
        if not serp_results:
            raise HTTPException(status_code=404, detail="No search results found")
        
        # Select relevant URLs
        selected_urls = select_urls_with_r1(request.company, request.objective, serp_results)
        if not selected_urls:
            raise HTTPException(status_code=404, detail="No relevant URLs found")
        
        # Extract company information
        data = extract_company_info(selected_urls, request.objective, request.company, firecrawl_api_key)
        if not data:
            raise HTTPException(
                status_code=500,
                detail="Failed to extract information. Try refining your objective or choosing a different company."
            )
        
        return CompanyResponse(
            company=request.company,
            objective=request.objective,
            data=data
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def cli_mode():
    """Run the application in CLI mode with user input"""
    print(f"{Colors.BLUE}=== Company Research Tool ==={Colors.RESET}")
    print(f"{Colors.CYAN}Enter 'quit' at any prompt to exit{Colors.RESET}\n")
    
    while True:
        # Get company name
        company = input(f"{Colors.BLUE}Enter the company name: {Colors.RESET}").strip()
        if company.lower() == 'quit':
            break
            
        # Get objective
        objective = input(f"{Colors.BLUE}What would you like to know about {company}? {Colors.RESET}").strip()
        if objective.lower() == 'quit':
            break
            
        print(f"\n{Colors.YELLOW}Researching {company}...{Colors.RESET}")
        
        try:
            # Create request object
            request = CompanyRequest(company=company, objective=objective)
            
            # Use the same logic as the API endpoint
            result = research_company(request)
            
            # Print results
            print(f"\n{Colors.GREEN}Results for {company}:{Colors.RESET}")
            print(json.dumps(result.data, indent=2))
            
        except HTTPException as e:
            print(f"\n{Colors.RED}Error: {e.detail}{Colors.RESET}")
        except Exception as e:
            print(f"\n{Colors.RED}An unexpected error occurred: {str(e)}{Colors.RESET}")
            
        print("\n" + "-"*50 + "\n")

def process_single_query(company: str, objective: str) -> None:
    """Process a single company research query"""
    print(f"\n{Colors.YELLOW}Researching {company}...{Colors.RESET}")
    
    try:
        # Create request object
        request = CompanyRequest(company=company, objective=objective)
        
        # Use the same logic as the API endpoint
        result = research_company(request)
        
        # Print results
        print(f"\n{Colors.GREEN}Results for {company}:{Colors.RESET}")
        print(json.dumps(result.data, indent=2))
        
    except HTTPException as e:
        print(f"\n{Colors.RED}Error: {e.detail}{Colors.RESET}")
        sys.exit(1)
    except Exception as e:
        print(f"\n{Colors.RED}An unexpected error occurred: {str(e)}{Colors.RESET}")
        sys.exit(1)

if __name__ == "__main__":
    import sys
    import argparse
    
    # Create argument parser
    parser = argparse.ArgumentParser(
        description="Company Research Tool",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    # Add arguments
    parser.add_argument(
        "--api",
        action="store_true",
        help="Run as API server"
    )
    
    parser.add_argument(
        "-c", "--company",
        help="Company name to research"
    )
    
    parser.add_argument(
        "-o", "--objective",
        help="What you want to know about the company"
    )
    
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Run in interactive CLI mode"
    )
    
    # Parse arguments
    args = parser.parse_args()
    
    # Determine mode of operation
    if args.api:
        # Run as API server
        import uvicorn
        print(f"{Colors.GREEN}Starting API server...{Colors.RESET}")
        uvicorn.run(app, host="0.0.0.0", port=8000)
    elif args.interactive:
        # Run in interactive CLI mode
        cli_mode()
    elif args.company and args.objective:
        # Process single query
        process_single_query(args.company, args.objective)
    else:
        # Show help if no valid combination of arguments
        if len(sys.argv) > 1:  # Only show error if arguments were actually provided
            print(f"{Colors.RED}Error: Please provide both --company and --objective, or use --interactive or --api mode{Colors.RESET}")
        parser.print_help()
        sys.exit(1)