import os

# Isolate automated tests from the developer's live Supabase/external services
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["AUTO_CREATE_TABLES"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ["WEATHERAPI_KEY"] = ""
