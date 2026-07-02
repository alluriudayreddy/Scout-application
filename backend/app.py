"""HireFlow AI — Flask application factory."""

import logging
import os

from flask import Flask, jsonify
from flask_cors import CORS
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException

from database.collections import ensure_indexes
from routes.home import home_bp
from routes.jobs import jobs_bp
from routes.candidates import candidates_bp
from routes.pipeline import pipeline_bp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> Flask:
    app = Flask(__name__)

    # Enable CORS for React frontend
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    CORS(app, resources={r"/parse-jd": {"origins": "*"}})
    CORS(app, resources={r"/screen-resume/*": {"origins": "*"}})
    CORS(app, resources={r"/generate-questions/*": {"origins": "*"}})

    # Register all blueprints
    app.register_blueprint(home_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(candidates_bp)
    app.register_blueprint(pipeline_bp)

    # Error handlers
    _register_error_handlers(app)

    # Ensure MongoDB indexes
    try:
        ensure_indexes()
        logger.info("MongoDB indexes ensured")
    except PyMongoError as exc:
        logger.warning("MongoDB index creation failed: %s", exc)

    # Ensure uploads directory
    os.makedirs("uploads", exist_ok=True)

    logger.info("HireFlow AI backend started successfully")
    return app


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(HTTPException)
    def handle_http(exc: HTTPException):
        return jsonify({"success": False, "error": exc.description}), exc.code

    @app.errorhandler(PyMongoError)
    def handle_mongo(exc: PyMongoError):
        return jsonify({"success": False, "error": f"Database error: {exc}"}), 503

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        app.logger.exception("Unhandled error", exc_info=exc)
        return jsonify({"success": False, "error": "Internal server error"}), 500


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
