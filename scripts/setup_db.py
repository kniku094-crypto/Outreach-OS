"""Initialize Outreach OS storage from a plain Python script."""

from outreach_os.services.bootstrap import initialize_project


if __name__ == "__main__":
    initialize_project()
    print("Database and config initialized.")
