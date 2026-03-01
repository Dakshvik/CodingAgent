import requests
import html

def get_stack_overflow_fix(error_message, api_key, tags=None):
    search_url = "https://api.stackexchange.com/2.3/search/advanced"
    search_params = {
        "key": api_key,
        "site": "stackoverflow",
        "q": error_message,
        "accepted": "True",      
        "sort": "relevance",
        "order": "desc",
        # "tagged": tags        
    }
    
    if tags:
        search_params["tagged"] = tags

    print(f"Searching for: '{error_message}'...")
    
    try:
        search_response = requests.get(search_url, params=search_params)
        search_response.raise_for_status() 
        search_data = search_response.json()
    except Exception as e:
        return f"Step 1 Error: {e}"

    # Check if we found anything
    if not search_data.get("items"):
        return "No accepted solutions found for this error."

    # Grab the top result
    best_question = search_data["items"][0]
    accepted_answer_id = best_question.get("accepted_answer_id")
    
    if not accepted_answer_id:
        return f"Found a thread '{best_question['title']}' but it has no accepted answer ID."

    print(f"Found Solution in thread: {best_question['title']}")
    print(f"Fetching Answer ID: {accepted_answer_id}...\n")

    answer_url = f"https://api.stackexchange.com/2.3/answers/{accepted_answer_id}"
    answer_params = {
        "key": api_key,
        "site": "stackoverflow",
        "filter": "withbody" 
    }

    try:
        ans_response = requests.get(answer_url, params=answer_params)
        ans_response.raise_for_status()
        ans_data = ans_response.json()
    except Exception as e:
        return f"Step 2 Error: {e}"

    if ans_data.get("items"):
        answer_body_html = ans_data["items"][0]["body"]
        
        text_content = html.unescape(answer_body_html)
        text_content = text_content.replace("<p>", "").replace("</p>", "\n")
        text_content = text_content.replace("<pre><code>", "\nCODE:\n").replace("</code></pre>", "\n")
        text_content = text_content.replace("<code>", "`").replace("</code>", "`")
        
        return "--- SOLUTION ---\n" + text_content
    else:
        return "Error: Could not retrieve answer content."


