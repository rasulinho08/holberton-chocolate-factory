"""Şokolad zavodu Flask tətbiqi.

D4: autentifikasiya (Flask-Login), sessiya, CSRF və başlanğıc marşrutları.
C7: ümumi şablon dəyişənləri. D3: interaktiv zavod planı.
"""

from __future__ import annotations

import os
import secrets

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required

from . import models
from .auth import User, csrf_token, load_user

login_manager = LoginManager()


def _json_api_unauth():
    return jsonify({"success": False, "error": {"code": "UNAUTHORIZED", "message": "Autentifikasiya tələb olunur."}}), 401


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)

    # SECRET_KEY mühitdən oxunur. Test/lokal üçün açıq şəkildə ötürülə bilər.
    # Heç bir sabit, məlum production açarı istifadə olunmur.
    secret = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    default_db = (
        "/tmp/zavod.db"
        if os.environ.get("VERCEL")
        else str(models.DB_YOLU)
    )
    app.config.from_mapping(
        SECRET_KEY=secret,
        DB_PATH=os.environ.get("ZAVOD_DB") or default_db,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    # Vercel serverless mühitində /tmp/zavod.db yoxdursa avtomatik seed et
    if (
        not test_config
        and os.environ.get("VERCEL")
        and app.config["DB_PATH"] != ":memory:"
        and not os.path.exists(app.config["DB_PATH"])
    ):
        from seed import seed_database

        seed_database(app.config["DB_PATH"])

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Bu səhifəni görmək üçün daxil olun."
    login_manager.login_message_category = "info"
    login_manager.init_app(app)
    login_manager.user_loader(load_user)

    @login_manager.unauthorized_handler
    def _unauthorized():
        # /api/* üçün JSON 401; brauzer marşrutlarında mövcud login redirect davranışı saxlanır.
        if request.path.startswith("/api/") or request.path.startswith("/openapi/"):
            return _json_api_unauth()
        endpoint = request.endpoint or ""
        if endpoint.startswith("shifts.") and request.path.startswith("/api/"):
            return _json_api_unauth()
        from urllib.parse import quote

        next_url = request.path
        if request.query_string:
            next_url = request.full_path
            if next_url.endswith("?"):
                next_url = next_url[:-1]
        return redirect(url_for(login_manager.login_view or "auth.login") + "?next=" + quote(next_url, safe=""))

    # C7 login/logout formaları üçün sessiya əsaslı CSRF tokeni.
    app.jinja_env.globals["csrf_token"] = csrf_token

    # E1: növbə backend API
    from .shifts import bp as shifts_bp

    app.register_blueprint(shifts_bp)

    # C7: menyu, vəzifə adı və aktiv növbə nişanı üçün şablon dəyişənləri
    from . import sablon
    from .anbar import xeberdarliq_sayi, xeberdarliq_url
    from .novbe import aktiv_novbe_nisani

    # Nişan növbənin qrafikdəki yerini ən yaxın növbə dəyişməsinə görə yazır:
    # 06:55-də açılan növbə "07:00–15:00"-dır, "23:00–07:00" yox (E2).
    # 🔔: ANBARDAR və BAS_MUH minimumdan aşağı hissələrin sayını görür (E6).
    sablon.qos(app, aktiv_novbe=aktiv_novbe_nisani,
               xeberdarliq_sayi=xeberdarliq_sayi, xeberdarliq_url=xeberdarliq_url)

    # D3: zavod planı (/plan)
    from .plan import bp as plan_bp

    app.register_blueprint(plan_bp)

    from .struktur import bp as struktur_bp

    app.register_blueprint(struktur_bp)

    # E4: nasazlıq backend API
    from .faults import bp as faults_bp

    app.register_blueprint(faults_bp)

    # F1: AI oxşar nasazlıq axtarışı backend API
    from .f1 import bp as f1_bp

    app.register_blueprint(f1_bp)

    # F2: qayda əsaslı xəbərdarlıqlar (/api/alerts)
    from .f2 import bp as f2_bp

    app.register_blueprint(f2_bp)

    # E5, E6, F5: anbar API-si (/api/stock/...) və ekranları (/anbar/...)
    from .stock import bp as stock_bp
    from .anbar import bp as anbar_bp

    app.register_blueprint(stock_bp)
    app.register_blueprint(anbar_bp)

    # E4: nasazlıq ekranları (/nasazliq/...), məlumatı E4-ün API-sindən alır
    from .nasazliq import bp as nasazliq_bp

    app.register_blueprint(nasazliq_bp)

    # F3: növbə xülasəsi (LLM, seçimli): /api/shifts/summary; açar yoxdursa 503, düymə görünmür
    from .xulase import bp as xulase_bp

    app.register_blueprint(xulase_bp)

    # E2: növbə ekranları (/novbe/...), məlumatı E1-in API-sindən alır
    from .novbe import bp as novbe_bp

    app.register_blueprint(novbe_bp)

    # F4: idarə paneli (/idare, /api/dashboard)
    from .idare import bp as idare_bp

    app.register_blueprint(idare_bp)

    # D4: giriş və çıxış
    from .auth import bp as auth_bp

    app.register_blueprint(auth_bp)

    @app.route("/")
    @login_required
    def index():
        return render_template("index.html")

    @app.after_request
    def _kes_politikasi(response):
        """Autentifikasiya olunmuş səhifələr brauzer keşində saxlanmasın."""
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()
