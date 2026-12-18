
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy import create_engine, text
import sqlglot
from sqlglot import exp
import os


# --------------------------------
# 1. Load Environment Variables
# --------------------------------

load_dotenv(
    dotenv_path=os.path.join(
        os.path.dirname(__file__),
        "..",
        ".env"
    )
)


# --------------------------------
# 2. Connect to Supabase
# --------------------------------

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


# --------------------------------
# 3. Initialize Gemini
# --------------------------------

model = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    api_key=os.getenv("GOOGLE_API_KEY")
)


# --------------------------------
# 4. Get Database Schema
# --------------------------------

def get_database_schema():

    overview = get_database_overview()

    schema = ""

    for table in overview["tables"]:

        schema += f"\nTable: public.{table['name']}\n"

        for column in table["columns"]:

            schema += (
                f"- {column['name']} "
                f"({column['type']})\n"
            )

    return schema


# --------------------------------
# 5. Generate SQL Using Gemini
# --------------------------------

def generate_sql(query):

    schema = get_database_schema()

    prompt = f"""
    You are a PostgreSQL SQL query generator.

    Convert the user's question into one PostgreSQL SELECT query.

    AVAILABLE DATABASE TABLES AND COLUMNS:

    {schema}

    USER QUESTION:
    {query}

    RULES:

    1. Use only the tables and columns provided above.
    2. You can use multiple tables with JOINs when necessary.
    3. Use correct JOIN conditions based on available columns.
    4. Generate only SELECT queries.
    5. Never generate INSERT, UPDATE, DELETE, DROP,
       ALTER, TRUNCATE, CREATE or other modification queries.
    6. Never access tables outside the public schema.
    7. Do not invent table names or column names.
    8. Return only one SQL query.
    9. Do not include explanations or Markdown.
    10. Do not include a trailing semicolon.
    11. If the question cannot be answered using the
        available schema, return exactly:
        CANNOT_ANSWER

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

    sql_query = sql_query.replace("```sql", "")
    sql_query = sql_query.replace("```", "")
    sql_query = sql_query.strip()

    if sql_query == "CANNOT_ANSWER":
        raise ValueError(
            "This question cannot be answered using the available database tables."
        )

    return sql_query


# --------------------------------
# 6. Validate Generated SQL
# --------------------------------

def validate_sql(sql_query):

    # Get currently available public tables
    overview = get_database_overview()

    allowed_tables = {
        table["name"].lower()
        for table in overview["tables"]
    }

    # Parse SQL using SQLGlot
    try:
        statements = sqlglot.parse(
            sql_query,
            read="postgres"
        )

    except Exception:
        raise ValueError("Invalid SQL query generated.")

    # Exactly one statement is allowed
    if len(statements) != 1 or statements[0] is None:
        raise ValueError(
            "Only one SQL statement is allowed."
        )

    parsed = statements[0]

    # Only SELECT queries are allowed
    if not isinstance(parsed, exp.Select):
        raise ValueError(
            "Only SELECT queries are allowed."
        )

    # Reject SELECT INTO
    if parsed.args.get("into") is not None:
        raise ValueError(
            "SELECT INTO is not allowed."
        )

    # Identify CTE names
    cte_names = {
        cte.alias_or_name.lower()
        for cte in parsed.find_all(exp.CTE)
    }

    # Validate every referenced table
    for table in parsed.find_all(exp.Table):

        table_name = table.name.lower()
        schema_name = (table.db or "").lower()
        catalog_name = (table.catalog or "").lower()

        if catalog_name:
            raise ValueError(
                "External database references are not allowed."
            )

        if schema_name not in ("", "public"):
            raise ValueError(
                "Only public schema tables are allowed."
            )

        # Ignore references to declared CTEs
        if table_name in cte_names and not schema_name:
            continue

        if table_name not in allowed_tables:
            raise ValueError(
                f"Table '{table_name}' is not available."
            )

    # Limit the number of returned rows
    if parsed.args.get("limit") is None:

        parsed = parsed.limit(100)

    return parsed.sql(dialect="postgres")


# --------------------------------
# 7. Search Database
# --------------------------------

def search_database(query):

    if not query or not query.strip():
        raise ValueError("Please enter a valid question.")

    # Generate SQL
    sql_query = generate_sql(query)

    # Validate SQL
    sql_query = validate_sql(sql_query)

    # Execute SQL in read-only transaction
    with engine.connect() as connection:

        with connection.begin():

            connection.execute(
                text("SET TRANSACTION READ ONLY")
            )

            connection.execute(
                text("SET LOCAL statement_timeout = '10s'")
            )

            result = connection.execute(
                text(sql_query)
            )

            rows = [
                dict(row)
                for row in result.mappings()
            ]

    return {
        "sql_query": sql_query,
        "results": rows
    }


# --------------------------------
# 8. Database Overview
# --------------------------------

def get_database_overview():

    with engine.connect() as connection:

        tables_query = text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """)

        table_results = connection.execute(
            tables_query
        ).mappings().all()

        tables = []

        for table in table_results:

            table_name = table["table_name"]

            columns_query = text("""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'public'
                AND table_name = :table_name
                ORDER BY ordinal_position
            """)

            column_results = connection.execute(
                columns_query,
                {"table_name": table_name}
            ).mappings().all()

            columns = [
                {
                    "name": column["column_name"],
                    "type": column["data_type"]
                }
                for column in column_results
            ]

            quoted_table = (
                engine.dialect.identifier_preparer.quote(
                    table_name
                )
            )

            count_query = text(
                f"SELECT COUNT(*) FROM public.{quoted_table}"
            )

            record_count = connection.execute(
                count_query
            ).scalar_one()

            tables.append({
                "name": table_name,
                "record_count": record_count,
                "columns": columns
            })

    return {
        "total_tables": len(tables),
        "total_records": sum(
            table["record_count"]
            for table in tables
        ),
        "tables": tables
    }
