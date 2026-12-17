from contextlib import closing
from unicodedata import normalize

from flask import Blueprint, abort, current_app, render_template, request

from .models import connect
from .selahiyyet import selahiyyet_lazim


bp = Blueprint("struktur", __name__)


def fold(value):
    return (
        normalize("NFC", value)
        .casefold()
        .replace("i\u0307", "i")
        .replace("ı", "i")
    )


@bp.get("/struktur")
@selahiyyet_lazim("struktur")
def index():
    q = request.args.get("q", "").strip()

    with closing(connect(current_app.config["DB_PATH"])) as db:

        def one(sql, key):
            row = db.execute(sql, (key,)).fetchone()
            if row is None:
                abort(404)
            return row

        zone = machine = component = spare = None

        if q:
            catalog = db.execute("""
                SELECT kod AS code, ad, 'zona' AS kind FROM zones
                UNION ALL
                SELECT tag, ad, 'qurgu' FROM equipment
                UNION ALL
                SELECT tag, ad, 'komponent' FROM components
                ORDER BY code
            """)

            needle = fold(q)
            items = [
                row
                for row in catalog
                if needle in fold(row["code"]) or needle in fold(row["ad"])
            ]
        else:
            args = request.args

            if "komponent" in args:
                component = one(
                    "SELECT * FROM components WHERE tag = ?",
                    args["komponent"],
                )

                spare = db.execute(
                    """
                    SELECT
                        p.*,
                        COALESCE(
                            (
                                SELECT SUM(miqdar)
                                FROM stock_moves
                                WHERE ehtiyat_hisse_kodu = p.kod
                            ),
                            0
                        ) AS qaliq
                    FROM spare_parts AS p
                    WHERE p.kod = ?
                    """,
                    (component["ehtiyat_hisse_kodu"],),
                ).fetchone()

            if component or "qurgu" in args:
                machine = one(
                    "SELECT * FROM equipment WHERE tag = ?",
                    component["qurgu_tag"] if component else args["qurgu"],
                )

            if machine or "zona" in args:
                zone = one(
                    "SELECT * FROM zones WHERE kod = ?",
                    machine["zona_kodu"] if machine else args["zona"],
                )

            items = []

            if machine and not component:
                items = db.execute(
                    """
                    SELECT tag AS code, ad, 'komponent' AS kind
                    FROM components
                    WHERE qurgu_tag = ?
                    ORDER BY tag
                    """,
                    (machine["tag"],),
                ).fetchall()

            elif zone and not machine:
                items = db.execute(
                    """
                    SELECT tag AS code, ad, 'qurgu' AS kind
                    FROM equipment
                    WHERE zona_kodu = ?
                    ORDER BY tag
                    """,
                    (zone["kod"],),
                ).fetchall()

            elif not zone:
                items = db.execute(
                    """
                    SELECT kod AS code, ad, 'zona' AS kind
                    FROM zones
                    ORDER BY kod
                    """
                ).fetchall()

    return render_template(
        "struktur.html",
        q=q,
        zone=zone,
        machine=machine,
        component=component,
        spare=spare,
        items=items,
    )