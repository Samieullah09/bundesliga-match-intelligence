import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


def main():
    load_dotenv()  # read DATABASE_URL from .env
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.connect() as conn:
        print(conn.execute(text("SELECT version()")).scalar())


if __name__ == "__main__":
    main()