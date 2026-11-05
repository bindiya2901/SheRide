from sqlalchemy import inspect, text

from database import engine


def migrate_database():
    inspector = inspect(engine)

    if "users" not in inspector.get_table_names():
        print("Users table not found. Run init_db.py first.")
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("users")
    }

    if "password_hash" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE users "
                    "ADD COLUMN password_hash VARCHAR"
                )
            )
        print("Added password_hash column.")
    else:
        print("password_hash column already exists.")

    print("Database migration completed.")


if __name__ == "__main__":
    migrate_database()
