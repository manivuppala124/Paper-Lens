import requests
import time

def fetch_papers(query, retries=5, delay=5):
    """
    Fetches research papers from the Semantic Scholar API based on the query.
    Retries on rate-limiting errors (HTTP 429).
    """
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "fields": "title,abstract,authors,url,year",
        "limit": 20,  # Fetch up to 20 papers
    }

    for attempt in range(retries):
        response = requests.get(url, params=params)
        if response.status_code == 200:
            data = response.json()
            papers = []
            for paper in data.get("data", []):
                papers.append({
                    "title": paper.get("title"),
                    "abstract": paper.get("abstract"),
                    "authors": ", ".join([author["name"] for author in paper.get("authors", [])]),
                    "year": paper.get("year"),
                    "url": paper.get("url"),
                })
            return papers
        elif response.status_code == 429:
            print(f"Rate limited. Retrying in {delay} seconds...")
            time.sleep(delay)
            delay *= 2  # Exponential backoff
        else:
            raise Exception(f"Error fetching papers: {response.status_code}")

    raise Exception("Failed to fetch papers after retries")