
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "ganti_dengan_secret_key_milikmu"

DATABASE = "campuscare.db"

# AKUN SUPERADMIN AWAL
# Ganti username dan password ini sebelum menjalankan aplikasi.
SUPERADMIN_USERNAME = "superadmin"
SUPERADMIN_PASSWORD = "CampusCare2026!"


# =========================
# KONEKSI DATABASE
# =========================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'mahasiswa',
            aktif INTEGER DEFAULT 1,
            tanggal_daftar TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kategori (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT UNIQUE NOT NULL,
            aktif INTEGER DEFAULT 1
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS laporan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            judul TEXT NOT NULL,
            kategori_id INTEGER NOT NULL,
            lokasi TEXT NOT NULL,
            deskripsi TEXT NOT NULL,
            status TEXT DEFAULT 'Menunggu',
            catatan_admin TEXT DEFAULT '',
            tanggal_dibuat TEXT,
            tanggal_update TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(kategori_id) REFERENCES kategori(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS aktivitas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            keterangan TEXT NOT NULL,
            waktu TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    # Membuat Superadmin hanya jika belum ada.
    superadmin = cursor.execute(
        "SELECT id FROM users WHERE role = 'superadmin' LIMIT 1"
    ).fetchone()

    if not superadmin:
        cursor.execute("""
            INSERT INTO users
            (nama, username, password_hash, role, aktif, tanggal_daftar)
            VALUES (?, ?, ?, 'superadmin', 1, ?)
        """, (
            "Pembuat CampusCare",
            SUPERADMIN_USERNAME,
            generate_password_hash(SUPERADMIN_PASSWORD),
            datetime.now().strftime("%d-%m-%Y %H:%M")
        ))

    # Kategori awal
    kategori_awal = [
        "Ruang Kelas",
        "Laboratorium",
        "WiFi",
        "Proyektor",
        "AC / Kipas",
        "Toilet",
        "Lampu / Listrik",
        "Stop Kontak",
        "Perpustakaan",
        "Area Umum",
        "Parkir",
        "Kebersihan",
        "Mushola"
    ]

    for nama in kategori_awal:
        cursor.execute(
            "INSERT OR IGNORE INTO kategori (nama, aktif) VALUES (?, 1)",
            (nama,)
        )

    conn.commit()
    conn.close()


# =========================
# FUNGSI BANTUAN
# =========================

def catat_aktivitas(keterangan):
    if "user_id" not in session:
        return

    conn = get_db()
    conn.execute("""
        INSERT INTO aktivitas (user_id, keterangan, waktu)
        VALUES (?, ?, ?)
    """, (
        session["user_id"],
        keterangan,
        datetime.now().strftime("%d-%m-%Y %H:%M")
    ))
    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") not in roles:
                flash("Kamu tidak memiliki akses ke halaman tersebut.", "danger")
                return redirect(url_for("dashboard"))

            return f(*args, **kwargs)
        return decorated_function
    return decorator


def waktu_sekarang():
    return datetime.now().strftime("%d-%m-%Y %H:%M")


# =========================
# HALAMAN UTAMA
# =========================

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# =========================
# REGISTRASI MAHASISWA
# =========================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not nama or not username or not password:
            flash("Semua kolom wajib diisi.", "warning")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password minimal 8 karakter.", "warning")
            return redirect(url_for("register"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users
                (nama, username, password_hash, role, aktif, tanggal_daftar)
                VALUES (?, ?, ?, 'mahasiswa', 1, ?)
            """, (
                nama,
                username,
                generate_password_hash(password),
                waktu_sekarang()
            ))

            conn.commit()
            flash("Registrasi berhasil. Silakan login.", "success")

        except sqlite3.IntegrityError:
            flash("Username sudah digunakan.", "danger")

        finally:
            conn.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# =========================
# LOGIN
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            if user["aktif"] != 1:
                flash("Akun ini sedang dinonaktifkan.", "danger")
                return redirect(url_for("login"))

            session.clear()
            session["user_id"] = user["id"]
            session["nama"] = user["nama"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            catat_aktivitas("Login ke CampusCare")

            return redirect(url_for("dashboard"))

        flash("Username atau password salah.", "danger")

    return render_template("login.html")


# =========================
# LOGOUT
# =========================

@app.route("/logout")
@login_required
def logout():
    catat_aktivitas("Logout dari CampusCare")
    session.clear()
    flash("Kamu berhasil logout.", "success")
    return redirect(url_for("login"))


# =========================
# DASHBOARD
# =========================

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()

    role = session["role"]
    user_id = session["user_id"]

    if role in ["superadmin", "admin"]:
        total = conn.execute(
            "SELECT COUNT(*) FROM laporan"
        ).fetchone()[0]

        menunggu = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE status = 'Menunggu'"
        ).fetchone()[0]

        diverifikasi = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE status = 'Diverifikasi'"
        ).fetchone()[0]

        diproses = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE status = 'Diproses'"
        ).fetchone()[0]

        selesai = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE status = 'Selesai'"
        ).fetchone()[0]

        ditolak = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE status = 'Ditolak'"
        ).fetchone()[0]

        laporan = conn.execute("""
            SELECT laporan.*, users.nama AS nama_pelapor,
                   kategori.nama AS nama_kategori
            FROM laporan
            JOIN users ON laporan.user_id = users.id
            JOIN kategori ON laporan.kategori_id = kategori.id
            ORDER BY laporan.id DESC
            LIMIT 10
        """).fetchall()

    else:
        total = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ?",
            (user_id,)
        ).fetchone()[0]

        menunggu = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ? AND status = 'Menunggu'",
            (user_id,)
        ).fetchone()[0]

        diverifikasi = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ? AND status = 'Diverifikasi'",
            (user_id,)
        ).fetchone()[0]

        diproses = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ? AND status = 'Diproses'",
            (user_id,)
        ).fetchone()[0]

        selesai = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ? AND status = 'Selesai'",
            (user_id,)
        ).fetchone()[0]

        ditolak = conn.execute(
            "SELECT COUNT(*) FROM laporan WHERE user_id = ? AND status = 'Ditolak'",
            (user_id,)
        ).fetchone()[0]

        laporan = conn.execute("""
            SELECT laporan.*, users.nama AS nama_pelapor,
                   kategori.nama AS nama_kategori
            FROM laporan
            JOIN users ON laporan.user_id = users.id
            JOIN kategori ON laporan.kategori_id = kategori.id
            WHERE laporan.user_id = ?
            ORDER BY laporan.id DESC
            LIMIT 10
        """, (user_id,)).fetchall()

    aktivitas = []

    if role == "superadmin":
        aktivitas = conn.execute("""
            SELECT aktivitas.*, users.nama AS nama_pengguna
            FROM aktivitas
            LEFT JOIN users ON aktivitas.user_id = users.id
            ORDER BY aktivitas.id DESC
            LIMIT 8
        """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total=total,
        menunggu=menunggu,
        diverifikasi=diverifikasi,
        diproses=diproses,
        selesai=selesai,
        ditolak=ditolak,
        laporan=laporan,
        aktivitas=aktivitas
    )


# =========================
# MEMBUAT LAPORAN
# =========================

@app.route("/laporan/tambah", methods=["GET", "POST"])
@login_required
@role_required("mahasiswa")
def tambah_laporan():
    conn = get_db()

    kategori = conn.execute("""
        SELECT * FROM kategori
        WHERE aktif = 1
        ORDER BY nama
    """).fetchall()

    if request.method == "POST":
        judul = request.form.get("judul", "").strip()
        kategori_id = request.form.get("kategori_id", "")
        lokasi = request.form.get("lokasi", "").strip()
        deskripsi = request.form.get("deskripsi", "").strip()

        if not judul or not kategori_id or not lokasi or not deskripsi:
            flash("Semua kolom wajib diisi.", "warning")
            conn.close()
            return redirect(url_for("tambah_laporan"))

        kategori_valid = conn.execute(
            "SELECT id FROM kategori WHERE id = ? AND aktif = 1",
            (kategori_id,)
        ).fetchone()

        if not kategori_valid:
            flash("Kategori tidak valid.", "danger")
            conn.close()
            return redirect(url_for("tambah_laporan"))

        conn.execute("""
            INSERT INTO laporan
            (user_id, judul, kategori_id, lokasi, deskripsi,
             status, tanggal_dibuat, tanggal_update)
            VALUES (?, ?, ?, ?, ?, 'Menunggu', ?, ?)
        """, (
            session["user_id"],
            judul,
            kategori_id,
            lokasi,
            deskripsi,
            waktu_sekarang(),
            waktu_sekarang()
        ))

        conn.commit()
        conn.close()

        catat_aktivitas("Mengirim laporan fasilitas: " + judul)
        flash("Laporan berhasil dikirim.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("laporan_form.html", kategori=kategori)


# =========================
# DETAIL LAPORAN
# =========================

@app.route("/laporan/<int:laporan_id>")
@login_required
def detail_laporan(laporan_id):
    conn = get_db()

    laporan = conn.execute("""
        SELECT laporan.*, users.nama AS nama_pelapor,
               kategori.nama AS nama_kategori
        FROM laporan
        JOIN users ON laporan.user_id = users.id
        JOIN kategori ON laporan.kategori_id = kategori.id
        WHERE laporan.id = ?
    """, (laporan_id,)).fetchone()

    conn.close()

    if not laporan:
        flash("Laporan tidak ditemukan.", "danger")
        return redirect(url_for("dashboard"))

    # Mahasiswa hanya dapat melihat laporannya sendiri.
    if session["role"] == "mahasiswa":
        if laporan["user_id"] != session["user_id"]:
            flash("Kamu tidak dapat melihat laporan milik pengguna lain.", "danger")
            return redirect(url_for("dashboard"))

    return render_template("detail_laporan.html", laporan=laporan)


# =========================
# VERIFIKASI DAN UPDATE LAPORAN
# =========================

@app.route("/laporan/<int:laporan_id>/update", methods=["POST"])
@login_required
@role_required("admin", "superadmin")
def update_laporan(laporan_id):
    status = request.form.get("status")
    catatan = request.form.get("catatan", "").strip()

    status_valid = [
        "Menunggu",
        "Diverifikasi",
        "Diproses",
        "Selesai",
        "Ditolak"
    ]

    if status not in status_valid:
        flash("Status laporan tidak valid.", "danger")
        return redirect(url_for("detail_laporan", laporan_id=laporan_id))

    conn = get_db()

    laporan = conn.execute(
        "SELECT id FROM laporan WHERE id = ?",
        (laporan_id,)
    ).fetchone()

    if not laporan:
        conn.close()
        flash("Laporan tidak ditemukan.", "danger")
        return redirect(url_for("dashboard"))

    conn.execute("""
        UPDATE laporan
        SET status = ?, catatan_admin = ?, tanggal_update = ?
        WHERE id = ?
    """, (status, catatan, waktu_sekarang(), laporan_id))

    conn.commit()
    conn.close()

    catat_aktivitas(
        f"Mengubah status laporan #{laporan_id} menjadi {status}"
    )

    flash("Perubahan laporan berhasil disimpan.", "success")
    return redirect(url_for("detail_laporan", laporan_id=laporan_id))


# =========================
# KELOLA PENGGUNA
# KHUSUS SUPERADMIN
# =========================

@app.route("/pengguna", methods=["GET", "POST"])
@login_required
@role_required("superadmin")
def kelola_pengguna():
    conn = get_db()

    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not nama or not username or not password:
            flash("Semua kolom wajib diisi.", "warning")
        elif len(password) < 8:
            flash("Password minimal 8 karakter.", "warning")
        else:
            try:
                conn.execute("""
                    INSERT INTO users
                    (nama, username, password_hash, role, aktif, tanggal_daftar)
                    VALUES (?, ?, ?, 'admin', 1, ?)
                """, (
                    nama,
                    username,
                    generate_password_hash(password),
                    waktu_sekarang()
                ))

                conn.commit()
                conn.close()

                catat_aktivitas("Membuat akun Admin: " + username)
                flash("Akun Admin berhasil dibuat.", "success")
                return redirect(url_for("kelola_pengguna"))

            except sqlite3.IntegrityError:
                flash("Username sudah digunakan.", "danger")

    pengguna = conn.execute("""
        SELECT id, nama, username, role, aktif, tanggal_daftar
        FROM users
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template("kelola_pengguna.html", pengguna=pengguna)


@app.route("/pengguna/<int:user_id>/toggle", methods=["POST"])
@login_required
@role_required("superadmin")
def toggle_pengguna(user_id):
    if user_id == session["user_id"]:
        flash("Kamu tidak dapat menonaktifkan akun sendiri.", "warning")
        return redirect(url_for("kelola_pengguna"))

    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if not user or user["role"] == "superadmin":
        conn.close()
        flash("Pengguna tidak dapat diubah.", "danger")
        return redirect(url_for("kelola_pengguna"))

    status_baru = 0 if user["aktif"] == 1 else 1

    conn.execute(
        "UPDATE users SET aktif = ? WHERE id = ?",
        (status_baru, user_id)
    )

    conn.commit()
    conn.close()

    catat_aktivitas(
        f"Mengubah status akun {user['username']}"
    )

    flash("Status akun berhasil diperbarui.", "success")
    return redirect(url_for("kelola_pengguna"))


# =========================
# KELOLA KATEGORI
# KHUSUS SUPERADMIN
# =========================

@app.route("/kategori", methods=["GET", "POST"])
@login_required
@role_required("superadmin")
def kelola_kategori():
    conn = get_db()

    if request.method == "POST":
        nama = request.form.get("nama", "").strip()

        if not nama:
            flash("Nama kategori tidak boleh kosong.", "warning")
        else:
            try:
                conn.execute(
                    "INSERT INTO kategori (nama, aktif) VALUES (?, 1)",
                    (nama,)
                )
                conn.commit()
                conn.close()

                catat_aktivitas("Menambahkan kategori: " + nama)
                flash("Kategori berhasil ditambahkan.", "success")
                return redirect(url_for("kelola_kategori"))

            except sqlite3.IntegrityError:
                flash("Kategori tersebut sudah tersedia.", "danger")

    kategori = conn.execute(
        "SELECT * FROM kategori ORDER BY nama"
    ).fetchall()

    conn.close()

    return render_template("kelola_kategori.html", kategori=kategori)


@app.route("/kategori/<int:kategori_id>/toggle", methods=["POST"])
@login_required
@role_required("superadmin")
def toggle_kategori(kategori_id):
    conn = get_db()

    kategori = conn.execute(
        "SELECT * FROM kategori WHERE id = ?",
        (kategori_id,)
    ).fetchone()

    if not kategori:
        conn.close()
        flash("Kategori tidak ditemukan.", "danger")
        return redirect(url_for("kelola_kategori"))

    status_baru = 0 if kategori["aktif"] == 1 else 1

    conn.execute(
        "UPDATE kategori SET aktif = ? WHERE id = ?",
        (status_baru, kategori_id)
    )

    conn.commit()
    conn.close()

    catat_aktivitas(
        f"Mengubah status kategori {kategori['nama']}"
    )

    flash("Status kategori berhasil diperbarui.", "success")
    return redirect(url_for("kelola_kategori"))


# =========================
# MENJALANKAN APLIKASI
# =========================

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
