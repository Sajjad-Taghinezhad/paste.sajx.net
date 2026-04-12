import os

from dotenv import load_dotenv
from flask import Flask, render_template

load_dotenv()


def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")

    # Ensure required directories exist
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["DATA_FOLDER"], exist_ok=True)

    # DB teardown
    import db as _db
    _db.init_app(app)

    # CSRF token available in all templates
    import auth as _auth
    app.jinja_env.globals["csrf_token"] = _auth.generate_csrf_token

    # Security headers on every response
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self';"
        )
        return response

    # Blueprints
    from routes.admin import admin_bp
    from routes.paste import paste_bp

    app.register_blueprint(admin_bp)
    app.register_blueprint(paste_bp)

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template("404.html", message="File too large."), 413

    return app
