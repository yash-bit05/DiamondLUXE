import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def get_connection():
    try:
        connection = psycopg2.connect(DATABASE_URL)
        return connection
    except Exception as e:
        print("Neon DB Connection Error:", e)
        return None


def get_dict_cursor(connection):
    return connection.cursor(cursor_factory=RealDictCursor)


if __name__ == "__main__":
    db = get_connection()
    if db:
        print("Neon DB Connected Successfully!")
        db.close()
        print("Connection Closed Successfully!")