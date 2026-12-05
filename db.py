# db.py - one place that knows how to connect to Postgres
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

load_dotenv()   # reads your .env file so the password is never written in code


def get_engine():
    url = URL.create(
        'postgresql+psycopg2',
        username=os.getenv('POSTGRES_USER'),
        password=os.getenv('POSTGRES_PASSWORD'),
        host=os.getenv('POSTGRES_HOST', 'localhost'),
        port=int(os.getenv('POSTGRES_PORT', '5432')),
        database=os.getenv('POSTGRES_DB'),
    )
    return create_engine(url)