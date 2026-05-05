from flask import Flask, jsonify

from .config import Config
from .extensions import db, jwt


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    import os
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)

    from .models import user, category, website, promo  # noqa: F401  (register models)

    from .routes.auth import bp as auth_bp
    from .routes.users import bp as users_bp
    from .routes.categories import bp as categories_bp
    from .routes.websites import bp as websites_bp
    from .routes.promos import bp as promos_bp
    from .routes.scrape import bp as scrape_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(users_bp, url_prefix="/api/me")
    app.register_blueprint(categories_bp, url_prefix="/api/categories")
    app.register_blueprint(websites_bp, url_prefix="/api/websites")
    app.register_blueprint(promos_bp, url_prefix="/api/promos")
    app.register_blueprint(scrape_bp, url_prefix="/api/admin/scrape")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="not found"), 404

    @app.errorhandler(400)
    def bad_request(e):
        return jsonify(error=str(e.description) if hasattr(e, "description") else "bad request"), 400

    with app.app_context():
        db.create_all()

    return app
