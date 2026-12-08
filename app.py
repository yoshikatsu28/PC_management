
import csv
import io
import sqlite3
import os

from flask import Flask, render_template, request, redirect, url_for, abort, send_file

app = Flask(__name__)

DATABASE = os.path.join(app.root_path, "pc_management.db")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def get_pcs(keyword=""):
    conn = get_db()

    if keyword:
        search_pattern = f"%{keyword}%"
        pcs = conn.execute("""
            SELECT * FROM pcs
            WHERE LOWER(name) LIKE LOWER(?)
               OR LOWER(manufacturer) LIKE LOWER(?)
               OR LOWER(model) LIKE LOWER(?)
               OR LOWER(location) LIKE LOWER(?)
               OR LOWER(ip_address) LIKE LOWER(?)
               OR LOWER(purchase_date) LIKE LOWER(?)
            ORDER BY id
        """, (
            search_pattern, search_pattern, search_pattern,
            search_pattern, search_pattern, search_pattern
        )).fetchall()
    else:
        pcs = conn.execute(
            "SELECT * FROM pcs ORDER BY id"
        ).fetchall()

    conn.close()
    return pcs


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS pcs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            manufacturer TEXT NOT NULL,
            model TEXT NOT NULL,
            user TEXT,
            status TEXT NOT NULL,
            location TEXT,
            ip_address TEXT,
            purchase_date TEXT
        )
    """)

    existing_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(pcs)").fetchall()
    }
    optional_columns = {
        "location": "TEXT",
        "ip_address": "TEXT",
        "purchase_date": "TEXT",
    }
    for column_name, column_type in optional_columns.items():
        if column_name not in existing_columns:
            conn.execute(
                f"ALTER TABLE pcs ADD COLUMN {column_name} {column_type}"
            )

    count = conn.execute(
        "SELECT COUNT(*) FROM pcs"
    ).fetchone()[0]

    if count == 0:
        sample_pcs = [
            ("営業部PC-001", "Dell", "Latitude 5440", "山田 太郎", "使用中"),
            ("総務部PC-002", "HP", "ProBook 450", "佐藤 花子", "使用中"),
            ("会議室PC-003", "Lenovo", "ThinkPad E14", "未割当", "保管中")
        ]

        conn.executemany("""
            INSERT INTO pcs (name, manufacturer, model, user, status)
            VALUES (?, ?, ?, ?, ?)
        """, sample_pcs)

    conn.commit()
    conn.close()


@app.route("/")
def index():
    keyword = request.args.get("q", "").strip()
    pcs = get_pcs(keyword)

    return render_template(
        "index.html", pcs=pcs, total=len(pcs), keyword=keyword
    )


@app.route("/export/csv")
def export_csv():
    keyword = request.args.get("q", "").strip()
    pcs = get_pcs(keyword)

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "PC名", "メーカー", "型番", "利用者", "状態",
        "設置場所", "IPアドレス", "購入日"
    ])
    for pc in pcs:
        writer.writerow([
            pc["name"], pc["manufacturer"], pc["model"],
            pc["user"], pc["status"], pc["location"],
            pc["ip_address"], pc["purchase_date"]
        ])

    csv_data = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    return send_file(
        csv_data,
        mimetype="text/csv",
        as_attachment=True,
        download_name="PC一覧.csv"
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        manufacturer = request.form.get("manufacturer", "").strip()
        model = request.form.get("model", "").strip()
        user = request.form.get("user", "").strip()
        status = request.form.get("status", "")
        location = request.form.get("location", "").strip()
        ip_address = request.form.get("ip_address", "").strip()
        purchase_date = request.form.get("purchase_date", "").strip()

        if not name or not manufacturer or not model:
            return "PC名・メーカー・型番は必須です。", 400

        if status not in ["使用中", "保管中"]:
            return "状態の指定が正しくありません。", 400

        conn = get_db()

        conn.execute("""
            INSERT INTO pcs (
                name, manufacturer, model, user, status,
                location, ip_address, purchase_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name, manufacturer, model, user or "未割当", status,
            location or None, ip_address or None, purchase_date or None
        ))

        conn.commit()
        conn.close()

        return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/edit/<int:pc_id>", methods=["GET", "POST"])
def edit(pc_id):
    conn = get_db()

    pc = conn.execute(
        "SELECT * FROM pcs WHERE id = ?",
        (pc_id,)
    ).fetchone()

    if pc is None:
        conn.close()
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        manufacturer = request.form.get("manufacturer", "").strip()
        model = request.form.get("model", "").strip()
        user = request.form.get("user", "").strip()
        status = request.form.get("status", "")
        location = request.form.get("location", "").strip()
        ip_address = request.form.get("ip_address", "").strip()
        purchase_date = request.form.get("purchase_date", "").strip()

        if not name or not manufacturer or not model:
            conn.close()
            return "PC名・メーカー・型番は必須です。", 400

        if status not in ["使用中", "保管中"]:
            conn.close()
            return "状態の指定が正しくありません。", 400

        conn.execute("""
            UPDATE pcs
            SET name = ?, manufacturer = ?, model = ?, user = ?, status = ?,
                location = ?, ip_address = ?, purchase_date = ?
            WHERE id = ?
        """, (
            name, manufacturer, model, user or "未割当", status,
            location or None, ip_address or None, purchase_date or None, pc_id
        ))

        conn.commit()
        conn.close()

        return redirect(url_for("index"))

    conn.close()
    return render_template("edit.html", pc=pc)


@app.route("/delete/<int:pc_id>", methods=["POST"])
def delete(pc_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM pcs WHERE id = ?",
        (pc_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
