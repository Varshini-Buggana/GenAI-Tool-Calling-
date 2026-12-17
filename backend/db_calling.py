
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy import create_engine, text
import os


# Load environment variables
load_dotenv(
    dotenv_path=os.path.join(
        os.path.dirname(__file__),
        "..",
        ".env"
    )
)


# Connect to Supabase PostgreSQL
database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise ValueError("DATABASE_URL is missing in .env")

database_url = database_url.replace(
    "postgresql://",
    "postgresql+psycopg://",
    1
)

engine = create_engine(
    database_url,
    connect_args={"sslmode": "require"}
)


# Initialize Gemini
model = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    api_key=os.getenv("GOOGLE_API_KEY")
)


# Database Calling Function
def search_database(query):

    # Generate SQL using LangChain
    prompt = f"""
    Convert the following question into a PostgreSQL SELECT query.

    Table name: public.students

    Columns:
    id, name, department, cgpa, year

    User Question: {query}

    Rules:
    1. Generate only SELECT queries.
    2. Use only the public.students table.
    3. Do not generate INSERT, UPDATE or DELETE queries.
    4. Do not generate DROP or ALTER queries.
    5. Return only SQL without explanations or markdown.
    6. Do not include a semicolon at the end of the SQL query.
    7. Generate exactly one SQL SELECT statement.

    SQL:
    """

    response = model.invoke(prompt)
    content = response.content
    if isinstance(content, list):
        sql_query = ""
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                sql_query += item.get("text", "")
            elif isinstance(item, str):
                sql_query += item
    else:
        sql_query = str(content)
    sql_query = sql_query.strip()

    # Remove markdown formatting if present
    sql_query = sql_query.replace("```sql", "")
    sql_query = sql_query.replace("```", "")
    sql_query = sql_query.strip()

    # Basic safety checks
    normalized_query = sql_query.lower()

    if not normalized_query.startswith("select "):
        raise ValueError("Only SELECT queries are allowed.")

    # Remove a trailing semicolon from the SQL query
    sql_query = sql_query.strip().rstrip(";").strip()

    if ";" in sql_query:
        raise ValueError("Multiple SQL statements are not allowed.")

    if "public.students" not in normalized_query:
        raise ValueError("Only the students table is allowed.")

    # Execute SQL query
    with engine.connect() as connection:

        result = connection.execute(
            text(sql_query)
        )

        rows = [dict(row) for row in result.mappings()]

    return {
        "sql_query": sql_query,
        "results": rows
    }
