import os

from dotenv import load_dotenv

load_dotenv()


APP_NAME = "Shramii Voice AI Agent"

APP_VERSION = "1.0.0"

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api").rstrip("/")

REQUEST_TIMEOUT = 15.0

SIMULATION_TIMEOUT = 600.0
