"""
Google Custom Search Integration

Optional advanced search using Google Custom Search API.
Requires GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_ENGINE_ID environment variables.
"""
import os
import requests
from typing import Optional, List, Dict
from flask import current_app


def is_google_search_enabled() -> bool:
    """Check if Google search is configured."""
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    engine_id = os.getenv("GOOGLE_SEARCH_ENGINE_ID")
    return bool(api_key and engine_id)


def search_google(query: str, num_results: int = 5) -> Optional[List[Dict]]:
    """
    Search Google Custom Search API for external resources.
    
    Args:
        query: Search query string
        num_results: Maximum number of results to return
    
    Returns:
        List of result dicts with keys: title, link, snippet, or None if not configured
    """
    if not is_google_search_enabled():
        return None
    
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    engine_id = os.getenv("GOOGLE_SEARCH_ENGINE_ID")
    
    # Add site filter for IU-related results if desired
    # query = f"site:iu.edu {query}"
    
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": api_key,
        "cx": engine_id,
        "q": query,
        "num": min(num_results, 10),  # Google API max is 10 per request
    }
    
    try:
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        results = []
        for item in data.get("items", [])[:num_results]:
            results.append({
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "snippet": item.get("snippet", ""),
            })
        
        return results
    
    except requests.RequestException as e:
        current_app.logger.warning(f"Google search API error: {e}")
        return None
    except Exception as e:
        current_app.logger.error(f"Unexpected error in Google search: {e}")
        return None


def enrich_search_results(internal_results: List, query: str, 
                          include_external: bool = True) -> Dict:
    """
    Combine internal search results with external Google results.
    
    Args:
        internal_results: List of internal Resource objects
        query: Original search query
        include_external: Whether to include external results
    
    Returns:
        dict with keys: internal, external
    """
    result = {
        "internal": internal_results,
        "external": None,
    }
    
    if include_external and is_google_search_enabled():
        external = search_google(query, num_results=5)
        result["external"] = external
    
    return result

