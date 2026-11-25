import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import inspect, text
from database import engine
from models import SQLModel


def migrate_database():
    """
    Introspects existing PostgreSQL database tables and adds any missing columns
    defined in SQLModel metadata without destroying existing tables or data.
    """
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    with engine.begin() as connection:
        for table_name, table in SQLModel.metadata.tables.items():
            if table_name not in existing_tables:
                continue

            existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col in table.columns:
                if col.name not in existing_cols:
                    col_type = col.type.compile(dialect=engine.dialect)
                    print(f"Adding missing column: {table_name}.{col.name} ({col_type})")
                    connection.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {col.name} {col_type}")
                    )

    print("PostgreSQL database schema migration verified and up to date.")


if __name__ == "__main__":
    migrate_database()
