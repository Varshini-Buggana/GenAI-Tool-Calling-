from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from backend.web_search import search_web
from backend.db_calling import search_database
from backend.db_calling import search_database, get_database_overview

app = FastAPI()

# Request Model
class SearchRequest(BaseModel):
    query: str

# Home Route
@app.get("/")
def home():
    return {
        "message": "AI Search Backend is running"
    }

@app.get("/db-overview")
def db_overview():
    try:
        return get_database_overview()
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# Web Search API
@app.post("/web-search")
def web_search(request: SearchRequest):
    try:
        result = search_web(request.query)
        return result
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# DB Calling API
@app.post("/db-search")
def db_search(request: SearchRequest):
    try:
        result = search_database(request.query)
        return result

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )