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
    production = (os.environ.get("CHOCOLATE_FACTORY_ENV") or "").lower() == "production"

    secret = os.environ.get("SECRET_KEY")
    if production and not secret:
        raise RuntimeError(
            "SECRET_KEY mühit dəyişəni production mühitində tələb olunur. "
            "PythonAnywhere web panelində Environment variables-də təyin edin."
        )
    if not secret:
        secret = secrets.token_hex(32)

    app.config.from_mapping(
        SECRET_KEY=secret,
        DB_PATH=os.environ.get("ZAVOD_DB") or str(models.DB_YOLU),
        DEBUG=not production,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
    )
    if test_config:
        app.config.update(test_config)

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

    # Admin: istifadəçi idarəetmə paneli (/admin/istifadeciler, /api/users/*)
    from .users import bp as users_bp

    app.register_blueprint(users_bp)

    # BAS_MUH: işçi heyəti monitorinqi (/api/directory/*)
    from .directory import bp as directory_bp

    app.register_blueprint(directory_bp)

    # BAS_MUH: növbə monitorinqi (/api/shifts/all, /api/shifts/<id>)
    from .shift_monitor import bp as shift_monitor_bp

    app.register_blueprint(shift_monitor_bp)

    # BAS_MUH: çeklist monitorinqi (/api/checklist/all, /api/checklist/post/<id>)
    from .checklist_monitor import bp as checklist_monitor_bp

    app.register_blueprint(checklist_monitor_bp)

    # BAS_MUH: istehsalat analitikası (/api/production/stats)
    from .production_stats import bp as production_stats_bp

    app.register_blueprint(production_stats_bp)

    # BAS_MUH: nasazlıq və qurğu analitikası (/api/faults/analytics)
    from .fault_analytics import bp as fault_analytics_bp

    app.register_blueprint(fault_analytics_bp)

    # BAS_MUH: anbar analitikası (/api/stock/analytics)
    from .stock_analytics import bp as stock_analytics_bp

    app.register_blueprint(stock_analytics_bp)

    # BAS_MUH: xəbərdarlıq mərkəzi (/api/alerts/center)
    from .alert_center import bp as alert_center_bp

    app.register_blueprint(alert_center_bp)

    # AI Zavod Köməkçisi, Executive Xülasə, Avtomatik PDF Hesabat və Pitch Demo Switcher
    from .ai_assistant import DEMO_ACCOUNTS, bp as ai_assistant_bp

    app.register_blueprint(ai_assistant_bp)
    # DEMO_MODE=1: production-da da 1-klik rol keçidi (yalnız hakaton/pitch üçün; real istifadədə söndürün)
    app.jinja_env.globals["demo_mode"] = (not production) or os.environ.get("DEMO_MODE") == "1"
    app.jinja_env.globals["demo_accounts"] = DEMO_ACCOUNTS

    # KakaoOS: Canlı TV / rəqəmsal əkiz, proqnozlaşdırıcı servis, ⌘K axtarış, AI nasazlıq bildirişi
    from .kakao import bp as kakao_bp

    app.register_blueprint(kakao_bp)

    # D4: giriş və çıxış
    from .auth import bp as auth_bp

    app.register_blueprint(auth_bp)

    @app.route("/")
    @login_required
    def index():
        stat = {"aciq_nasazliq": 0, "kritik_nasazliq": 0, "zona_sayi": 0, "qurgu_sayi": 0}
        try:
            conn = models.connect(app.config["DB_PATH"])
            try:
                stat["aciq_nasazliq"] = conn.execute(
                    "SELECT COUNT(*) FROM faults WHERE status <> 'baglandi'"
                ).fetchone()[0]
                stat["kritik_nasazliq"] = conn.execute(
                    """
                    SELECT COUNT(*) FROM faults f
                    JOIN equipment e ON e.tag = f.qurgu_tag
                    WHERE f.status <> 'baglandi' AND e.kritiklik = 'A'
                    """
                ).fetchone()[0]
                stat["zona_sayi"] = conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
                stat["qurgu_sayi"] = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
            finally:
                conn.close()
        except Exception:
            pass
        return render_template("index.html", stat=stat)

    @app.route("/healthz")
    def healthz():
        """Xəstəlik yoxlama endpointi.

        Giriş tələb etmir, həssas məlumat qaytarmır, DB-yə yazmır.
        DB faylı və cədvəllər əlçatan olduqda 200, əks halda 503 qaytarır.
        """
        import os
        import sqlite3

        from .models import DB_YOLU

        db_path = os.environ.get("ZAVOD_DB") or str(DB_YOLU)
        if not os.path.exists(db_path):
            return jsonify({"status": "unavailable", "reason": "database missing"}), 503
        try:
            conn = sqlite3.connect(db_path)
            try:
                conn.execute("SELECT 1 FROM users LIMIT 1")
            finally:
                conn.close()
        except sqlite3.Error:
            return jsonify({"status": "unavailable", "reason": "database error"}), 503
        return jsonify({"status": "ok"}), 200

    @app.after_request
    def _kes_politikasi(response):
        """Autentifikasiya olunmuş səhifələr brauzer keşində saxlanmasın."""
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()
