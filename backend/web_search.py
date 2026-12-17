from ddgs import DDGS
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
import os

load_dotenv()

# LangChain Web Search Tool
@tool
def web_search_tool(query: str) -> str:
    """Search the web for information."""

    results = DDGS().text(
        query,
        max_results=5
    )

    if not results:
        return "No search results found."

    search_results = ""
    for result in results:
        search_results += f"""
        Title: {result.get('title')}
        Link: {result.get('href')}
        Description: {result.get('body')}
        """
    return search_results

# Process search results using Gemini
def search_web(query):
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing in .env")

    # Initialize Gemini
    model = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key
    )

    # Call LangChain tool
    results = web_search_tool.invoke({
        "query": query
    })

    # Prepare prompt
    prompt = f"""
    Answer the user's question based on the following
    web search results.
    User Question: {query}
    Search Results:
    {results}
    Provide a clear and simple answer.
    Do not invent facts or sources.
    """

    # Get AI response
    response = model.invoke(prompt)
    return {
        "answer": response.content,
        "sources": results
    }