import logging

import certifi
from pymongo import MongoClient

from config import Config

logger = logging.getLogger(__name__)

client = None
db = None

try:
    client = MongoClient(
        Config.MONGODB_URI,
        tls=True,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=5000,
    )

    db = client["hireflow"]

    logger.info("MongoDB connected successfully.")

except Exception as e:
    logger.error(f"Failed to initialize MongoDB client: {e}")