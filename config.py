import os
from dotenv import load_dotenv
import mysql.connector

# Load .env variables
load_dotenv()

DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME")

MAX_CONCURRENCY = int(os.getenv("MAX_CONCURRENCY", "3"))
WORKER_COUNT = int(os.getenv("WORKER_COUNT", "4"))

def get_connection():
    return mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        port=DB_PORT
    )
