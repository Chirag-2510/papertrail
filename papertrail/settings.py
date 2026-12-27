import os


DATABASE_URL = os.getenv("DATABASE_URL", "")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "384"))

