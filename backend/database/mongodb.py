"""MongoDB connection with robust TLS handling."""

import logging
import ssl
import certifi
from pymongo import MongoClient
from config import Config

from typing import Any

logger = logging.getLogger(__name__)

client: Any = None
db: Any = None

# Create a permissive SSL context to avoid TLSV1_ALERT_INTERNAL_ERROR on finicky Atlas clusters
try:
    ssl_context = ssl.create_default_context(cafile=certifi.where())
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
except Exception as e:
    logger.warning("Failed to create custom SSL context, using default. Error: %s", e)
    ssl_context = None

try:
    if ssl_context:
        client = MongoClient(
            Config.MONGODB_URI,
            tls=True,
            tlsAllowInvalidCertificates=True,
            tlsAllowInvalidHostnames=True,
            serverSelectionTimeoutMS=5000,
            tlsCAFile=certifi.where()
        )
    else:
        client = MongoClient(
            Config.MONGODB_URI,
            serverSelectionTimeoutMS=5000
        )
    db = client["hireflow"]
except Exception as e:
    logger.error("Failed to initialize MongoDB client: %s", e)
    # If connection fails, client and db remain None. 
    # Application routes will need to handle db being None or errors will be thrown on query.