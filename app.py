"""
BeamStruct Studio - Evaluasi Kapasitas Momen Lentur Balok Beton Bertulang (SNI 2847:2019)
Satuan: mm, MPa, N, kNm

Catatan: fungsi evaluasi(), data_valid(), dan gambar_diagram_teknik_svg() TIDAK diubah
dari versi awal. Yang diubah hanya tampilan/antarmuka.
"""
import math
import streamlit as st

try:
    import plotly.graph_objects as go
    ADA_PLOTLY = True
except ImportError:
    ADA_PLOTLY = False


class ErrorEvaluasi(Exception):
    """Dipakai untuk menghentikan program bila terjadi error di fungsi evaluasi."""
    pass


# ===============================================================
# INTI PERHITUNGAN (tidak diubah)
# ===============================================================
def evaluasi(h, n, data):
    b, dm, ds, sv = data["b"], data["dm"], data["ds"], data["sv"]
    dagg, kondisi = data["dagg"], data["kondisi"]
    fc, fy, Mu = data["fc"], data["fy"], data["Mu"]
    Es = 200000.0  # Tetapan SNI 2847:2019 Pasal 20.2.2.2 (MPa)
    peringatan = []

    # Langkah 5: selimut beton cc (Tabel 20.6.1.3.1)
    if kondisi == 1:
        cc = 75
    elif kondisi == 2:
        cc = 50 if dm >= 19 else 40
    else:
        cc = 40

    # Langkah 6: jarak bersih minimum
    s = max(25, dm, (4 / 3) * dagg)

    # Langkah 7: lebar bersih penampang
    b_bersih = b - 2 * cc - 2 * ds

    # Langkah 8-10: jumlah tulangan maksimum per lapis
    n_maks = math.floor((b_bersih + s) / (dm + s))
    if n_maks < 1:
        raise ErrorEvaluasi("Tulangan terlalu banyak/besar sehingga tidak muat di dalam lebar balok.")

    # Langkah 11-15: pembagian tulangan ke dalam lapis
    sisa = n
    daftar_lapis = []
    while sisa > 0:
        n_i = min(n_maks, sisa)
        daftar_lapis.append(n_i)
        sisa = sisa - n_i

    # Langkah 16: luas tulangan
    Ab = (math.pi / 4) * dm ** 2
    As = n * Ab

    # Langkah 17: posisi tiap lapis dari serat tarik terluar
    y = [cc + ds + dm / 2]                      # y1
    for _ in range(1, len(daftar_lapis)):
        y.append(y[-1] + dm + sv)               # yi = y(i-1) + dm + sv
    y_t = y[0]

    # Langkah 18-20: titik berat tulangan, d, dt
    y_bar = sum(ni * yi for ni, yi in zip(daftar_lapis, y)) / sum(daftar_lapis)
    d = h - y_bar
    dt = h - y_t
    if d <= 0:
        raise ErrorEvaluasi("Tinggi balok terlalu tipis untuk susunan tulangan ini.")

    # Langkah 21-23: rasio tulangan dan peringatan
    rho = As / (b * d)
    rho_min = max(math.sqrt(fc) / (4 * fy), 1.4 / fy)
    if rho < rho_min:
        peringatan.append(
            "Jumlah besi tulangan terlalu sedikit dibanding ukuran betonnya (kurang dari syarat minimum SNI), "
            "sehingga balok berisiko retak/patah mendadak tanpa tanda-tanda melendut terlebih dahulu."
        )

    # Langkah 24: faktor beta1
    if fc <= 28:
        beta1 = 0.85
    elif fc < 55:
        beta1 = 0.85 - 0.05 * (fc - 28) / 7
    else:
        beta1 = 0.65

    # Langkah 25: tinggi blok tekan a dan garis netral c
    a = (As * fy) / (0.85 * fc * b)
    c = a / beta1

    # Langkah 26: pemeriksaan leleh tiap lapis
    ey = fy / Es
    for ni, yi in zip(daftar_lapis, y):
        di = h - yi
        esi = 0.003 * (di - c) / c
        if esi < ey:
            peringatan.append(
                "Ada lapisan besi tulangan yang belum meregang maksimal (belum leleh) saat beton hampir hancur."
            )
            break

    # Langkah 27: regangan tarik netto dan faktor reduksi phi
    et = 0.003 * ((dt - c) / c)
    if et >= 0.005:
        phi = 0.90
    elif et <= ey:
        phi = 0.65
    else:
        phi = 0.65 + 0.25 * (et - ey) / (0.005 - ey)

    # Langkah 28: momen nominal (kNm)
    Mn = As * fy * (d - a / 2) / 10 ** 6

    # Langkah 29: momen desain dan rasio
    phi_Mn = phi * Mn
    rasio = Mu / phi_Mn

    # Langkah 30: status keamanan
    if phi_Mn >= Mu and et >= 0.004:
        status = "AMAN"
    else:
        status = "TIDAK AMAN"

    detail = {
        "cc": cc,
        "s": s,
        "n_maks": n_maks,
        "daftar_lapis": daftar_lapis,
        "As": As,
        "d": d,
        "dt": dt,
        "a": a,
        "c": c,
        "beta1": beta1,
        "phi": phi,
        "Mn": Mn,
        "y": y,
        "rho": rho,
        "rho_min": rho_min,
    }
    return phi_Mn, et, rasio, status, peringatan, detail


def data_valid(data):
    if not all(v > 0 for v in data.values()):
        return False
    if data["n"] != int(data["n"]) or data["kondisi"] not in (1, 2, 3):
        return False
    if data["sv"] < 25 or data["fc"] < 17:
        return False
    return True


# ===============================================================
# DIAGRAM SVG (tidak diubah)
# ===============================================================
def gambar_diagram_teknik_svg(b, h, dm, ds, fc, fy, detail, et):
    max_w, max_h = 180, 270
    skala = min(max_w / b, max_h / h)
    w_px = b * skala
    h_px = h * skala

    pad_top = 42
    pad_left = 48
    svg_w = 640
    svg_h = h_px + pad_top + 48

    cc_px = detail["cc"] * skala
    ds_px = max(2.0, ds * skala)
    r_px = max(3.5, (dm / 2) * skala)
    a_px = min(h_px, detail["a"] * skala)
    c_px = min(h_px, detail["c"] * skala)
    d_px = min(h_px, detail["d"] * skala)

    elemen = [
        f'<svg width="100%" viewBox="0 0 {svg_w} {svg_h:.0f}" xmlns="http://www.w3.org/2000/svg" '
        f'style="background-color:#FFFFFF; border-radius:12px; border:1px solid #CBD5E1;">',
    ]

    # === BAGIAN 1: PENAMPANG MELINTANG BALOK (KIRI) ===
    x0 = pad_left
    y0 = pad_top
    elemen.extend([
        f'<text x="{x0 + w_px/2:.1f}" y="22" font-family="sans-serif" font-size="12" fill="#0F172A" text-anchor="middle" font-weight="bold">1. PENAMPANG BALOK</text>',
        f'<rect x="{x0}" y="{y0}" width="{w_px:.1f}" height="{h_px:.1f}" rx="4" fill="#E2E8F0" stroke="#1E293B" stroke-width="2.2"/>',
        f'<rect x="{x0 + 1.2}" y="{y0 + 1.2}" width="{w_px - 2.4:.1f}" height="{max(2, a_px):.1f}" fill="#3B82F6" fill-opacity="0.32"/>',
        f'<rect x="{x0 + cc_px:.1f}" y="{y0 + cc_px:.1f}" width="{max(8, w_px - 2*cc_px):.1f}" height="{max(8, h_px - 2*cc_px):.1f}" rx="5" fill="none" stroke="#1D4ED8" stroke-width="{ds_px:.1f}" stroke-dasharray="4,2.5"/>',
    ])

    for jml_batang, y_pos in zip(detail["daftar_lapis"], detail["y"]):
        cy = y0 + h_px - (y_pos * skala)
        x_kiri = x0 + cc_px + ds_px + r_px
        x_kanan = x0 + w_px - cc_px - ds_px - r_px
        if jml_batang == 1:
            posisi_x = [(x_kiri + x_kanan) / 2]
        else:
            jarak = (x_kanan - x_kiri) / (jml_batang - 1)
            posisi_x = [x_kiri + i * jarak for i in range(jml_batang)]
        for cx in posisi_x:
            elemen.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}" fill="#DC2626" stroke="#7F1D1D" stroke-width="1.2"/>'
            )

    # Label b dan h
    elemen.extend([
        f'<text x="{x0 + w_px/2:.1f}" y="{y0 + h_px + 22:.1f}" font-family="sans-serif" font-size="11.5" fill="#0F172A" text-anchor="middle" font-weight="bold">b = {b:.0f} mm</text>',
        f'<text x="{x0 - 14:.1f}" y="{y0 + h_px/2:.1f}" font-family="sans-serif" font-size="11.5" fill="#0F172A" text-anchor="middle" font-weight="bold" transform="rotate(-90, {x0 - 14:.1f}, {y0 + h_px/2:.1f})">h = {h:.0f} mm</text>',
    ])

    # Garis bantu putus-putus horizontal (atas, garis netral c, pusat tulangan d, bawah)
    x_end = 590
    y_c = y0 + c_px
    y_d = y0 + d_px
    for y_line in [y0, y_c, y_d, y0 + h_px]:
        elemen.append(
            f'<line x1="{x0 + w_px:.1f}" y1="{y_line:.1f}" x2="{x_end}" y2="{y_line:.1f}" stroke="#CBD5E1" stroke-width="1" stroke-dasharray="3,3"/>'
        )

    # === BAGIAN 2: DIAGRAM REGANGAN (TENGAH) ===
    x_reg = 325
    lebar_ec = 45
    lebar_et = min(75, max(25, (et / 0.005) * 55))
    elemen.extend([
        f'<text x="{x_reg}" y="22" font-family="sans-serif" font-size="12" fill="#0F172A" text-anchor="middle" font-weight="bold">2. DIAGRAM REGANGAN</text>',
        f'<line x1="{x_reg}" y1="{y0}" x2="{x_reg}" y2="{y0 + h_px:.1f}" stroke="#475569" stroke-width="1.5"/>',
        f'<polygon points="{x_reg},{y0} {x_reg - lebar_ec},{y0} {x_reg},{y_c:.1f}" fill="#93C5FD" fill-opacity="0.5" stroke="#2563EB" stroke-width="1.5"/>',
        f'<polygon points="{x_reg},{y_c:.1f} {x_reg},{y_d:.1f} {x_reg + lebar_et:.1f},{y_d:.1f}" fill="#FCA5A5" fill-opacity="0.5" stroke="#DC2626" stroke-width="1.5"/>',
        f'<text x="{x_reg - lebar_ec - 4}" y="{y0 + 11}" font-family="sans-serif" font-size="10.5" fill="#1E40AF" text-anchor="end" font-weight="bold">εc = 0.003</text>',
        f'<text x="{x_reg + lebar_et + 5:.1f}" y="{y_d + 4:.1f}" font-family="sans-serif" font-size="10.5" fill="#991B1B" text-anchor="start" font-weight="bold">εt = {et:.5f}</text>',
        f'<text x="{x_reg - 6}" y="{y_c - 4:.1f}" font-family="sans-serif" font-size="10" fill="#475569" text-anchor="end">c = {detail["c"]:.1f} mm</text>',
    ])

    # === BAGIAN 3: BLOK TEGANGAN WHITNEY & GAYA (KANAN) ===
    x_blk = 490
    w_blk = 52
    y_cc_force = y0 + a_px / 2
    elemen.extend([
        f'<text x="{x_blk + 25}" y="22" font-family="sans-serif" font-size="12" fill="#0F172A" text-anchor="middle" font-weight="bold">3. BLOK TEGANGAN SNI</text>',
        f'<line x1="{x_blk}" y1="{y0}" x2="{x_blk}" y2="{y0 + h_px:.1f}" stroke="#475569" stroke-width="1.5"/>',
        f'<rect x="{x_blk}" y="{y0}" width="{w_blk}" height="{max(3, a_px):.1f}" fill="#2563EB" fill-opacity="0.28" stroke="#1D4ED8" stroke-width="1.8"/>',
        f'<text x="{x_blk + w_blk + 6}" y="{y_cc_force + 4:.1f}" font-family="sans-serif" font-size="10.5" fill="#1E40AF" font-weight="bold">0.85·f\'c (a={detail["a"]:.1f}mm)</text>',
        f'<line x1="{x_blk}" y1="{y_d:.1f}" x2="{x_blk + 65}" y2="{y_d:.1f}" stroke="#DC2626" stroke-width="2.5"/>',
        f'<polygon points="{x_blk + 65},{y_d - 4:.1f} {x_blk + 73},{y_d:.1f} {x_blk + 65},{y_d + 4:.1f}" fill="#DC2626"/>',
        f'<text x="{x_blk + 6}" y="{y_d - 7:.1f}" font-family="sans-serif" font-size="10.5" fill="#991B1B" font-weight="bold">T = As·fy</text>',
    ])

    elemen.append("</svg>")
    return "\n".join(elemen)


# ===============================================================
# DATA, PRESET, DAN STATE
# ===============================================================
MENU = [
    "🏠 Dashboard",
    "📥 Input Parameter",
    "📐 Analisis & Diagram",
    "📈 Simulasi What-If",
    "📑 Rincian Perhitungan",
    "📖 Panduan",
]

PRESET = {
    "Balok standar 300×500": dict(b=300.0, h=500.0, n=4, dm=19.0, ds=10.0, sv=25.0, dagg=20.0,
                                  kondisi=3, fc=25.0, fy=420.0, Mu=150.0),
    "Balok bentang panjang 400×700": dict(b=400.0, h=700.0, n=6, dm=22.0, ds=10.0, sv=25.0, dagg=20.0,
                                          kondisi=3, fc=30.0, fy=420.0, Mu=450.0),
    "Sloof 250×400": dict(b=250.0, h=400.0, n=3, dm=16.0, ds=8.0, sv=25.0, dagg=20.0,
                          kondisi=1, fc=20.0, fy=420.0, Mu=40.0),
    "Contoh tidak aman 250×400": dict(b=250.0, h=400.0, n=2, dm=16.0, ds=10.0, sv=25.0, dagg=20.0,
                                      kondisi=3, fc=25.0, fy=420.0, Mu=150.0),
}
PRESET_AWAL = "Balok standar 300×500"

NAMA_KONDISI = {
    1: "1 — Kontak tanah permanen (Sloof)",
    2: "2 — Terpapar cuaca luar ruangan",
    3: "3 — Terlindung di dalam ruangan",
}


def inisialisasi():
    if "params" not in st.session_state:
        st.session_state.params = dict(PRESET[PRESET_AWAL])
    if "ver" not in st.session_state:
        st.session_state.ver = 0
    if "halaman" not in st.session_state:
        st.session_state.halaman = MENU[0]


def pindah(halaman):
    st.session_state.halaman = halaman


def terapkan_preset(nama):
    st.session_state.params = dict(PRESET[nama])
    st.session_state.ver += 1


def sinkron(k, wkey):
    st.session_state.params[k] = st.session_state[wkey]


def ambil_data():
    p = st.session_state.params
    return {
        "b": float(p["b"]), "h": float(p["h"]), "n": int(p["n"]), "dm": float(p["dm"]),
        "ds": float(p["ds"]), "sv": float(p["sv"]), "dagg": float(p["dagg"]),
        "kondisi": int(p["kondisi"]), "fc": float(p["fc"]), "fy": float(p["fy"]), "Mu": float(p["Mu"]),
    }


def hitung(data):
    if not data_valid(data):
        return {"ok": False, "galat": "Parameter tidak memenuhi batas minimum: semua nilai harus > 0, "
                                       "sv ≥ 25 mm, dan f'c ≥ 17 MPa."}
    try:
        phi_Mn, et, rasio, status, peringatan, detail = evaluasi(data["h"], data["n"], data)
    except ErrorEvaluasi as e:
        return {"ok": False, "galat": str(e)}
    return {"ok": True, "phi_Mn": phi_Mn, "et": et, "rasio": rasio, "status": status,
            "peringatan": peringatan, "detail": detail}


def cari_solusi(data, et_awal):
    """Rekomendasi otomatis: tambah tulangan dulu, kalau gagal perbesar tinggi balok."""
    h0, n0 = data["h"], data["n"]
    if et_awal >= 0.004:
        n_uji = n0
        for _ in range(10):
            n_uji += 1
            try:
                r = evaluasi(h0, n_uji, data)
            except ErrorEvaluasi:
                break
            if r[1] < 0.004:
                break
            if r[3] == "AMAN":
                return ("n", n_uji, r)
    h_uji = h0
    for _ in range(10):
        h_uji += 25
        try:
            r = evaluasi(h_uji, n0, data)
        except ErrorEvaluasi:
            break
        if r[3] == "AMAN":
            return ("h", h_uji, r)
    return None


def simulasi(data, variasi, daftar_nilai):
    baris = []
    for v in daftar_nilai:
        n_, h_ = (v, data["h"]) if variasi == "n" else (data["n"], v)
        try:
            pmn, et, ras, stat, _, det = evaluasi(h_, n_, data)
            baris.append({"nilai": v, "lapis": str(det["daftar_lapis"]), "pmn": pmn, "et": et,
                          "rasio": ras * 100, "status": stat})
        except ErrorEvaluasi:
            baris.append({"nilai": v, "lapis": "-", "pmn": None, "et": None,
                          "rasio": None, "status": "TIDAK MUAT"})
    return baris


# ===============================================================
# KOMPONEN TAMPILAN
# ===============================================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.stApp { font-family: 'Inter', sans-serif; background: #F1F5F9; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1240px; }

/* Sidebar */
[data-testid="stSidebar"] { background: #0F172A; }
[data-testid="stSidebar"] * { color: #E2E8F0; }
[data-testid="stSidebar"] div[role="radiogroup"] { gap: .35rem; }
[data-testid="stSidebar"] div[role="radiogroup"] label {
    background: rgba(255,255,255,.06); padding: .55rem .9rem; border-radius: 10px; width: 100%;
    transition: background .15s;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(59,130,246,.28); }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { background: #1D4ED8; }
.brand { font-size: 1.35rem; font-weight: 800; color: #FFFFFF !important; margin: .2rem 0 0 0; }
.brand-sub { font-size: .8rem; color: #94A3B8 !important; margin-bottom: 1.1rem; }
.side-status { border-radius: 10px; padding: .7rem .9rem; font-size: .82rem; margin: .8rem 0; line-height: 1.45; }
.side-status.ok { background: rgba(22,163,74,.16); border: 1px solid rgba(74,222,128,.5); }
.side-status.bad { background: rgba(220,38,38,.16); border: 1px solid rgba(248,113,113,.55); }
.side-status.wait { background: rgba(217,119,6,.16); border: 1px solid rgba(251,191,36,.5); }

/* Kartu */
div[class*="st-key-card"] {
    background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px;
    padding: 1.1rem 1.3rem; box-shadow: 0 2px 10px rgba(15,23,42,.05);
}
[data-testid="stMetric"] {
    background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px;
    padding: .8rem 1rem; box-shadow: 0 2px 10px rgba(15,23,42,.05);
}

/* Hero & header halaman */
.hero {
    background: linear-gradient(125deg, #0B1120 0%, #1E3A8A 62%, #1D4ED8 100%);
    padding: 2rem 2.2rem; border-radius: 16px; margin-bottom: 1.2rem;
    box-shadow: 0 10px 25px -8px rgba(15,23,42,.35);
}
.hero-badge { display: inline-block; background: rgba(255,255,255,.16); color: #BFDBFE !important;
    font-size: .76rem; font-weight: 600; padding: .22rem .75rem; border-radius: 999px; margin-bottom: .7rem; }
.hero-title { font-size: 1.9rem; font-weight: 800; color: #FFFFFF !important; margin: 0 0 .3rem 0; }
.hero-desc { font-size: .98rem; color: #E2E8F0 !important; margin: 0; max-width: 780px; }
.page-title { font-size: 1.55rem; font-weight: 800; color: #0F172A; margin: 0; }
.page-sub { font-size: .92rem; color: #64748B; margin: .15rem 0 1.1rem 0; }

/* Kartu tahap */
.step { background: #FFFFFF; border: 1px solid #E2E8F0; border-left: 5px solid var(--c);
    border-radius: 12px; padding: 1rem 1.2rem; min-height: 128px; box-shadow: 0 2px 10px rgba(15,23,42,.05); }
.step-no { font-size: .74rem; font-weight: 700; color: var(--c); letter-spacing: .04em; }
.step-t { font-size: 1.25rem; font-weight: 800; color: #0F172A; margin: .15rem 0 .25rem 0; }
.step-d { font-size: .84rem; color: #64748B; }

/* Banner status */
.status-banner { display: flex; align-items: center; gap: 1rem; padding: 1.1rem 1.5rem;
    border-radius: 14px; margin-bottom: 1rem; box-shadow: 0 8px 20px -10px rgba(15,23,42,.4); }
.status-banner.ok { background: linear-gradient(120deg, #166534, #16A34A); }
.status-banner.bad { background: linear-gradient(120deg, #991B1B, #DC2626); }
.sb-ico { font-size: 2rem; }
.sb-title { font-size: 1.3rem; font-weight: 800; color: #FFFFFF !important; }
.sb-sub { font-size: .9rem; color: #F1F5F9 !important; }

.pill-aman, .pill-bahaya { display: inline-block; color: #FFFFFF !important; font-weight: 700;
    padding: .3rem .9rem; border-radius: 999px; font-size: .85rem; }
.pill-aman { background: #15803D; }
.pill-bahaya { background: #B91C1C; }
</style>
"""


def kartu(nama):
    return st.container(key=f"card_{nama}")


def penuh(fn, *args, **kwargs):
    """Lebarkan elemen penuh; kompatibel dengan versi Streamlit lama maupun baru."""
    try:
        return fn(*args, width="stretch", **kwargs)
    except TypeError:
        return fn(*args, use_container_width=True, **kwargs)


def judul_halaman(ikon, judul, sub):
    st.markdown(f'<div class="page-title">{ikon} {judul}</div><div class="page-sub">{sub}</div>',
                unsafe_allow_html=True)


def banner_status(res, Mu):
    aman = res["status"] == "AMAN"
    if aman:
        judul = "AMAN & MEMENUHI SNI 2847:2019"
        sub = (f"φ·Mn = {res['phi_Mn']:.2f} kNm ≥ Mu = {Mu:.2f} kNm &nbsp;•&nbsp; "
               f"εt = {res['et']:.5f} &nbsp;•&nbsp; kapasitas terpakai {res['rasio']*100:.1f}%")
    else:
        judul = "TIDAK AMAN — PERLU REVISI"
        if res["phi_Mn"] < Mu:
            sub = (f"φ·Mn = {res['phi_Mn']:.2f} kNm < Mu = {Mu:.2f} kNm &nbsp;•&nbsp; "
                   f"kekurangan {Mu - res['phi_Mn']:.2f} kNm")
        else:
            sub = f"Regangan tarik εt = {res['et']:.5f} di bawah batas minimum 0.00400"
    st.markdown(
        f'<div class="status-banner {"ok" if aman else "bad"}"><div class="sb-ico">{"✅" if aman else "⚠️"}</div>'
        f'<div><div class="sb-title">{judul}</div><div class="sb-sub">{sub}</div></div></div>',
        unsafe_allow_html=True,
    )


def tampil_galat(res):
    st.error(f"**Kendala pada data/penampang:** {res['galat']}")
    st.button("📥 Perbaiki di Input Parameter", on_click=pindah, args=("📥 Input Parameter",))


def kategori(b, Mu):
    """Kelompokkan hasil simulasi: aman / regangan / kapasitas / tidak muat."""
    if b["status"] == "TIDAK MUAT":
        return "muat"
    if b["status"] == "AMAN":
        return "aman"
    if b["pmn"] < Mu:
        return "kapasitas"
    return "regangan"


def warna_batang(b, Mu):
    return {"aman": "#16A34A", "regangan": "#F59E0B", "kapasitas": "#DC2626", "muat": "#94A3B8"}[kategori(b, Mu)]


def alasan(b, Mu):
    k = kategori(b, Mu)
    if k == "aman":
        return "Memenuhi kedua syarat"
    if k == "muat":
        return "Tidak muat di lebar balok"
    if k == "kapasitas":
        return "φ·Mn < Mu" + (" dan εt < 0.004" if b["et"] < 0.004 else "")
    return "εt < 0.004 (terlalu banyak besi)"


def penjelasan_syarat():
    st.info(
        "**Balok dinyatakan AMAN bila memenuhi dua syarat sekaligus:**  \n"
        "1. Kapasitas **φ·Mn ≥ Mu** (batang melewati garis beban).  \n"
        "2. Regangan tarik **εt ≥ 0.004** (besi leleh lebih dulu sebelum beton hancur, agar tidak patah mendadak).  \n\n"
        "🟩 Aman &nbsp; 🟧 Kapasitas cukup tapi εt < 0.004 (terlalu banyak besi) &nbsp; "
        "🟥 Kapasitas kurang dari Mu &nbsp; ⬜ Tidak muat"
    )


def grafik_kapasitas(baris, label_x, Mu):
    xs = [str(b["nilai"]) for b in baris]
    ys = [b["pmn"] if b["pmn"] is not None else 0 for b in baris]
    warna = [warna_batang(b, Mu) for b in baris]
    if ADA_PLOTLY:
        fig = go.Figure(go.Bar(x=xs, y=ys, marker_color=warna, text=[f"{y:.0f}" for y in ys],
                               textposition="outside", hovertemplate="%{x}: %{y:.2f} kNm<extra></extra>"))
        fig.add_hline(y=Mu, line_dash="dash", line_color="#0F172A",
                      annotation_text=f"Mu = {Mu:.1f} kNm", annotation_position="top left")
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white",
                          paper_bgcolor="rgba(0,0,0,0)", yaxis_title="φ·Mn (kNm)", xaxis_title=label_x,
                          showlegend=False)
        fig.update_yaxes(gridcolor="#E2E8F0")
        penuh(st.plotly_chart, fig)
    else:
        import pandas as pd  # sudah terpasang bersama Streamlit
        angka_x = [float(x) for x in xs]
        st.bar_chart(pd.DataFrame({"φ·Mn (kNm)": ys}, index=angka_x), height=340)
        st.caption("Pasang `plotly` untuk grafik dengan garis beban Mu dan warna aman/tidak aman.")


def tabel_simulasi(baris, label_nilai, Mu):
    isi = [{
        label_nilai: b["nilai"], "Susunan lapis": b["lapis"],
        "φ·Mn (kNm)": None if b["pmn"] is None else round(b["pmn"], 2),
        "εt": None if b["et"] is None else round(b["et"], 5),
        "Rasio (%)": None if b["rasio"] is None else round(b["rasio"], 1),
        "Status": {"AMAN": "✅ AMAN", "TIDAK AMAN": "❌ TIDAK AMAN"}.get(b["status"], "⚠️ Tidak muat"),
        "Keterangan": alasan(b, Mu),
    } for b in baris]
    penuh(st.dataframe, isi, hide_index=True, column_config={
        "Rasio (%)": st.column_config.ProgressColumn("Rasio (%)", format="%.1f%%", min_value=0, max_value=150),
    })


# ===============================================================
# HALAMAN
# ===============================================================
def halaman_dashboard(res, data):
    st.markdown(
        """<div class="hero">
        <div class="hero-badge">SNI 2847:2019 • EVALUASI BETON BERTULANG</div>
        <div class="hero-title">Dashboard Evaluasi Momen Lentur Balok</div>
        <p class="hero-desc">Cek kapasitas lentur penampang balok beton bertulang, lihat diagram regangan–tegangan,
        dan dapatkan rekomendasi perbaikan otomatis bila balok tidak aman.</p></div>""",
        unsafe_allow_html=True,
    )

    tahap = [
        ("TAHAP 1", "Geometri", "Dimensi b dan h, selimut beton, serta kondisi paparan.", "#2563EB"),
        ("TAHAP 2", "Tulangan", "Jumlah, diameter, dan susunan lapis besi tulangan.", "#0D9488"),
        ("TAHAP 3", "Analisis Lentur", "Blok tekan a, garis netral c, εt, φ, dan kapasitas φ·Mn.", "#7C3AED"),
        ("TAHAP 4", "Status Keamanan", "AMAN / TIDAK AMAN beserta solusi otomatis.", "#EA580C"),
    ]
    for kol, (no, t, d, warna) in zip(st.columns(4, gap="medium"), tahap):
        kol.markdown(f'<div class="step" style="--c:{warna}"><div class="step-no">{no}</div>'
                     f'<div class="step-t">{t}</div><div class="step-d">{d}</div></div>', unsafe_allow_html=True)
    st.write("")

    kiri, kanan = st.columns([1.5, 1], gap="large")
    with kiri:
        with kartu("tentang"):
            st.subheader("💡 Cara Memulai")
            st.markdown(
                "1. Buka **📥 Input Parameter**, isi sendiri atau pilih *preset* contoh.\n"
                "2. Lihat hasilnya di **📐 Analisis & Diagram**.\n"
                "3. Bandingkan variasi jumlah besi dan tinggi balok di **📈 Simulasi What-If**.\n"
                "4. Telusuri rumus dan angka tiap langkah di **📑 Rincian Perhitungan**."
            )
            c1, c2 = st.columns(2)
            c1.button("📥 Mulai isi parameter", on_click=pindah, args=("📥 Input Parameter",), type="primary")
            c2.button("📐 Lihat analisis", on_click=pindah, args=("📐 Analisis & Diagram",))
    with kanan:
        with kartu("ringkas"):
            st.subheader("🧱 Balok Aktif")
            st.markdown(
                f"**Penampang:** {data['b']:.0f} × {data['h']:.0f} mm  \n"
                f"**Tulangan:** {data['n']} D{data['dm']:.0f}, begel Ø{data['ds']:.0f}  \n"
                f"**Mutu:** f'c {data['fc']:.0f} MPa, fy {data['fy']:.0f} MPa  \n"
                f"**Beban Mu:** {data['Mu']:.1f} kNm"
            )
            if res["ok"]:
                st.markdown(f'<span class="{"pill-aman" if res["status"] == "AMAN" else "pill-bahaya"}">'
                            f'{res["status"]} • terpakai {res["rasio"]*100:.1f}%</span>', unsafe_allow_html=True)
            else:
                st.warning("Data belum valid, cek halaman Input Parameter.")


def halaman_input(res):
    judul_halaman("📥", "Input Parameter", "Ubah angka di bawah. Hasil langsung dihitung ulang di semua halaman.")

    with kartu("preset"):
        c1, c2, c3 = st.columns([3, 1.1, 0.9], gap="medium")
        pilihan = c1.selectbox("Mulai dari contoh data (preset)", list(PRESET), key="preset_pilih")
        c2.write("")
        penuh(c2.button, "Terapkan preset", on_click=terapkan_preset, args=(pilihan,), type="primary")
        c3.write("")
        penuh(c3.button, "Reset", on_click=terapkan_preset, args=(PRESET_AWAL,))

    ver = st.session_state.ver
    p = st.session_state.params

    def angka(label, k, **kw):
        wkey = f"in_{k}_{ver}"
        st.number_input(label, value=(int(p[k]) if k == "n" else float(p[k])), key=wkey,
                        on_change=sinkron, args=(k, wkey), **kw)

    k1, k2, k3 = st.columns(3, gap="medium")
    with k1:
        with kartu("dimensi"):
            st.markdown("##### 📏 1. Dimensi Penampang")
            angka("Lebar balok b (mm)", "b", min_value=1.0, step=10.0,
                  help="Lebar penampang balok (300 mm = 30 cm).")
            angka("Tinggi total balok h (mm)", "h", min_value=1.0, step=10.0,
                  help="Tinggi balok dari sisi bawah ke atas (500 mm = 50 cm).")
            angka("Ukuran maks. kerikil dagg (mm)", "dagg", min_value=1.0, step=1.0,
                  help="Ukuran batu split terbesar dalam adukan beton.")
    with k2:
        with kartu("tulangan"):
            st.markdown("##### 🔩 2. Besi Tulangan")
            angka("Jumlah besi utama n (batang)", "n", min_value=1, step=1,
                  help="Banyak batang besi memanjang di sisi bawah balok.")
            angka("Diameter besi utama dm (mm)", "dm", min_value=1.0, step=1.0,
                  help="Diameter satu batang besi utama (D16, D19, dst).")
            angka("Diameter begel ds (mm)", "ds", min_value=1.0, step=1.0,
                  help="Diameter sengkang (umumnya 8 atau 10 mm).")
            angka("Jarak antar lapis sv (mm)", "sv", min_value=25.0, step=5.0,
                  help="Celah vertikal antar lapis besi (minimal 25 mm).")
    with k3:
        with kartu("mutu"):
            st.markdown("##### 🏗️ 3. Lingkungan, Mutu & Beban")
            wk = f"in_kondisi_{ver}"
            st.selectbox("Kondisi paparan beton", [1, 2, 3], index=[1, 2, 3].index(int(p["kondisi"])),
                         format_func=lambda x: NAMA_KONDISI[x], key=wk, on_change=sinkron,
                         args=("kondisi", wk), help="Menentukan tebal selimut beton pelindung besi.")
            angka("Mutu beton f'c (MPa)", "fc", min_value=17.0, step=1.0,
                  help="Kuat tekan beton (minimal 17 MPa, umumnya 25–30 MPa).")
            angka("Mutu baja fy (MPa)", "fy", min_value=1.0, step=10.0,
                  help="Kuat leleh baja tulangan (baja ulir umumnya 420 MPa).")
            angka("Beban momen rencana Mu (kNm)", "Mu", min_value=0.1, step=5.0,
                  help="Momen lentur akibat beban yang harus ditahan balok.")

    st.write("")
    if res["ok"]:
        banner_status(res, st.session_state.params["Mu"])
    else:
        st.error(res["galat"])
    st.button("📐 Lihat analisis lengkap", on_click=pindah, args=("📐 Analisis & Diagram",), type="primary")


def halaman_analisis(res, data):
    judul_halaman("📐", "Analisis & Diagram", f"Penampang {data['b']:.0f}×{data['h']:.0f} mm dengan {data['n']} D{data['dm']:.0f}.")
    if not res["ok"]:
        tampil_galat(res)
        return

    detail, et, phi_Mn, rasio, status, Mu = res["detail"], res["et"], res["phi_Mn"], res["rasio"], res["status"], data["Mu"]
    banner_status(res, Mu)

    if res["peringatan"]:
        with st.expander(f"⚠️ {len(res['peringatan'])} peringatan standar SNI", expanded=True):
            for pr in res["peringatan"]:
                st.warning(pr)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Kapasitas φ·Mn", f"{phi_Mn:.2f} kNm", delta=f"{phi_Mn - Mu:+.2f} kNm vs beban")
    m2.metric("Beban rencana Mu", f"{Mu:.2f} kNm")
    m3.metric("Rasio pembebanan", f"{rasio * 100:.1f}%", delta="Batas maks 100%", delta_color="off")
    m4.metric("Regangan tarik εt", f"{et:.5f}", delta="Min. 0.00400", delta_color="off")
    st.write("")

    col_diag, col_hasil = st.columns([1.45, 1.05], gap="large")
    with col_diag:
        with kartu("diagram"):
            st.subheader("🖼️ Gambar Kerja & Distribusi Tegangan")
            st.markdown(gambar_diagram_teknik_svg(data["b"], data["h"], data["dm"], data["ds"], data["fc"],
                                                 data["fy"], detail, et), unsafe_allow_html=True)
            st.caption(
                f"Selimut beton {detail['cc']} mm. {data['n']} batang D{data['dm']:.0f} tersusun dalam "
                f"{len(detail['daftar_lapis'])} lapis ({detail['daftar_lapis']} batang/lapis). "
                f"Tinggi blok tekan a = {detail['a']:.1f} mm, garis netral c = {detail['c']:.1f} mm."
            )

    with col_hasil:
        with kartu("hasil"):
            st.subheader("📋 Kesimpulan")
            st.write(f"**Keterpakaian kapasitas:** {rasio * 100:.1f}%")
            st.progress(min(1.0, max(0.0, rasio)))

            if status == "AMAN":
                st.markdown(
                    f"Balok **kuat menahan beban {Mu:.2f} kNm** karena kapasitasnya {phi_Mn:.2f} kNm "
                    f"(cadangan **{phi_Mn - Mu:.2f} kNm**). Regangan tarik **{et:.5f} ≥ 0.004** "
                    f"menandakan besi melendut lebih dulu sebelum beton rusak."
                )
            else:
                if phi_Mn < Mu:
                    st.markdown(f"**Penyebab:** kapasitas ({phi_Mn:.2f} kNm) lebih kecil dari beban "
                                f"({Mu:.2f} kNm), kurang **{Mu - phi_Mn:.2f} kNm**.")
                else:
                    st.markdown(f"**Penyebab:** kekuatan cukup, tetapi regangan baja ({et:.5f}) di bawah "
                                f"syarat 0.00400, berisiko patah getas.")
                st.divider()
                st.markdown("#### 🛠️ Rekomendasi Otomatis")
                sol = cari_solusi(data, et)
                if sol is None:
                    st.warning("Tidak ditemukan solusi dalam 10 iterasi. Coba perlebar balok (b), perbesar "
                               "diameter tulangan (dm), atau naikkan mutu beton (f'c).")
                else:
                    jenis, nilai, r = sol
                    if jenis == "n":
                        st.info(f"**Prioritas 1 — Tambah jumlah besi**\n\nDari **{data['n']}** menjadi **{nilai} batang** "
                                f"(ukuran {data['b']:.0f}×{data['h']:.0f} mm tetap).\n"
                                f"- Kapasitas baru: **{r[0]:.2f} kNm** (terpakai {r[2]*100:.1f}%)\n"
                                f"- Regangan tarik: **{r[1]:.5f}**")
                    else:
                        st.info(f"**Prioritas 2 — Perbesar tinggi balok**\n\nDari **{data['h']:.0f} mm** menjadi "
                                f"**{nilai:.0f} mm** (besi tetap {data['n']} batang).\n"
                                f"- Kapasitas baru: **{r[0]:.2f} kNm** (terpakai {r[2]*100:.1f}%)\n"
                                f"- Regangan tarik: **{r[1]:.5f}**")

            laporan = (
                "LAPORAN EVALUASI BALOK BETON BERTULANG (SNI 2847:2019)\n"
                "========================================================\n"
                f"Dimensi Balok   : b = {data['b']:.0f} mm, h = {data['h']:.0f} mm\n"
                f"Tulangan Utama  : {data['n']} D{data['dm']:.0f} (As = {detail['As']:.2f} mm2)\n"
                f"Susunan Lapis   : {detail['daftar_lapis']}\n"
                f"Begel & Selimut : ds = {data['ds']:.0f} mm, cc = {detail['cc']} mm\n"
                f"Mutu Bahan      : f'c = {data['fc']:.1f} MPa, fy = {data['fy']:.1f} MPa\n"
                f"Beban Rencana   : Mu = {Mu:.2f} kNm\n"
                "--------------------------------------------------------\n"
                f"d = {detail['d']:.2f} mm, a = {detail['a']:.2f} mm, c = {detail['c']:.2f} mm, phi = {detail['phi']:.3f}\n"
                f"Kapasitas Desain: phi.Mn = {phi_Mn:.2f} kNm\n"
                f"Regangan Tarik  : et = {et:.5f}\n"
                f"Rasio Beban     : Mu / phi.Mn = {rasio:.4f} ({rasio*100:.1f}%)\n"
                f"Status Akhir    : {status}\n"
                + "".join(f"Peringatan      : {x}\n" for x in res["peringatan"])
            )
            st.write("")
            penuh(st.download_button, "📥 Unduh laporan perhitungan (.txt)", laporan,
                  file_name=f"Evaluasi_Balok_{data['b']:.0f}x{data['h']:.0f}_SNI.txt", mime="text/plain")


def halaman_simulasi(res, data):
    judul_halaman("📈", "Simulasi What-If", "Lihat bagaimana kapasitas berubah jika jumlah besi atau tinggi balok divariasikan.")
    if not data_valid(data):
        tampil_galat(res)
        return
    Mu = data["Mu"]
    penjelasan_syarat()
    tab_n, tab_h = st.tabs(["🔩 Variasi jumlah besi (n)", "📏 Variasi tinggi balok (h)"])

    with tab_n:
        st.markdown(f"Balok **{data['b']:.0f}×{data['h']:.0f} mm**, jumlah besi **2–10 batang**. "
                    f"Batang harus melewati garis beban **Mu = {Mu:.2f} kNm** dan εt ≥ 0.004.")
        baris = simulasi(data, "n", range(2, 11))
        kg, kt = st.columns([1.1, 1.3], gap="large")
        with kg:
            with kartu("grafik_n"):
                grafik_kapasitas(baris, "Jumlah besi (batang)", Mu)
        with kt:
            with kartu("tabel_n"):
                tabel_simulasi([{**b, "nilai": f"{b['nilai']} batang"} for b in baris], "Jumlah besi", Mu)

    with tab_h:
        st.markdown(f"Dengan **{data['n']} D{data['dm']:.0f}** tetap, tinggi balok divariasikan "
                    f"±200 mm dari **{data['h']:.0f} mm** (langkah 50 mm).")
        daftar_h = [data["h"] + k * 50 for k in range(-4, 5) if data["h"] + k * 50 >= 150]
        baris = simulasi(data, "h", daftar_h)
        kg, kt = st.columns([1.1, 1.3], gap="large")
        with kg:
            with kartu("grafik_h"):
                grafik_kapasitas([{**b, "nilai": f"{b['nilai']:.0f}"} for b in baris], "Tinggi balok h (mm)", Mu)
        with kt:
            with kartu("tabel_h"):
                tabel_simulasi([{**b, "nilai": f"{b['nilai']:.0f}"} for b in baris], "Tinggi h (mm)", Mu)


def halaman_rincian(res, data):
    judul_halaman("📑", "Rincian Perhitungan", "Rumus SNI 2847:2019 beserta angka yang dipakai pada balok ini.")
    if not res["ok"]:
        tampil_galat(res)
        return
    d = res["detail"]
    b, h, n, dm, ds, dagg, fc, fy, Mu = (data[k] for k in ("b", "h", "n", "dm", "ds", "dagg", "fc", "fy", "Mu"))
    cc = d["cc"]
    b_bersih = b - 2 * cc - 2 * ds
    Ab = math.pi / 4 * dm ** 2
    y_bar = sum(ni * yi for ni, yi in zip(d["daftar_lapis"], d["y"])) / n
    ey = fy / 200000.0

    with st.expander("1. Selimut beton, jarak bersih, dan susunan lapis", expanded=True):
        st.latex(rf"c_c = {cc}\ \text{{mm}}")
        st.latex(rf"s = \max\left(25,\ d_m,\ \tfrac{{4}}{{3}}d_{{agg}}\right) = \max(25,\ {dm:.0f},\ {4/3*dagg:.2f}) = {d['s']:.2f}\ \text{{mm}}")
        st.latex(rf"b_{{bersih}} = b - 2c_c - 2d_s = {b:.0f} - 2({cc}) - 2({ds:.0f}) = {b_bersih:.0f}\ \text{{mm}}")
        st.latex(rf"n_{{maks}} = \left\lfloor \frac{{b_{{bersih}} + s}}{{d_m + s}} \right\rfloor = {d['n_maks']}\ \text{{batang per lapis}}")
        st.write(f"Susunan lapis: **{d['daftar_lapis']}** batang (dari bawah ke atas).")

    with st.expander("2. Luas tulangan dan tinggi efektif"):
        st.latex(rf"A_s = n\,\frac{{\pi}}{{4}}d_m^2 = {n} \times {Ab:.2f} = {d['As']:.2f}\ \text{{mm}}^2")
        st.latex(rf"\bar{{y}} = \frac{{\sum n_i y_i}}{{\sum n_i}} = {y_bar:.2f}\ \text{{mm}}")
        st.latex(rf"d = h - \bar{{y}} = {h:.0f} - {y_bar:.2f} = {d['d']:.2f}\ \text{{mm}}")
        st.latex(rf"d_t = h - y_1 = {d['dt']:.2f}\ \text{{mm}}")

    with st.expander("3. Rasio tulangan minimum"):
        st.latex(rf"\rho = \frac{{A_s}}{{b\,d}} = {d['rho']:.5f}")
        st.latex(rf"\rho_{{min}} = \max\left(\frac{{\sqrt{{f'_c}}}}{{4f_y}},\ \frac{{1.4}}{{f_y}}\right) = {d['rho_min']:.5f}")
        if d["rho"] >= d["rho_min"]:
            st.success("ρ ≥ ρmin → memenuhi syarat tulangan minimum.")
        else:
            st.error("ρ < ρmin → tulangan kurang dari syarat minimum.")

    with st.expander("4. Blok tegangan tekan"):
        st.latex(rf"\beta_1 = {d['beta1']:.3f}")
        st.latex(rf"a = \frac{{A_s f_y}}{{0.85 f'_c b}} = \frac{{{d['As']:.1f} \times {fy:.0f}}}{{0.85 \times {fc:.0f} \times {b:.0f}}} = {d['a']:.2f}\ \text{{mm}}")
        st.latex(rf"c = \frac{{a}}{{\beta_1}} = {d['c']:.2f}\ \text{{mm}}")

    with st.expander("5. Regangan tarik netto dan faktor reduksi"):
        st.latex(rf"\varepsilon_t = 0.003\,\frac{{d_t - c}}{{c}} = 0.003 \times \frac{{{d['dt']:.2f} - {d['c']:.2f}}}{{{d['c']:.2f}}} = {res['et']:.5f}")
        st.latex(rf"\varepsilon_y = \frac{{f_y}}{{E_s}} = \frac{{{fy:.0f}}}{{200000}} = {ey:.5f}")
        st.latex(rf"\phi = {d['phi']:.3f}")

    with st.expander("6. Kapasitas dan status"):
        st.latex(rf"M_n = A_s f_y \left(d - \frac{{a}}{{2}}\right) = {d['Mn']:.2f}\ \text{{kNm}}")
        st.latex(rf"\phi M_n = {d['phi']:.3f} \times {d['Mn']:.2f} = {res['phi_Mn']:.2f}\ \text{{kNm}}")
        st.latex(rf"\frac{{M_u}}{{\phi M_n}} = \frac{{{Mu:.2f}}}{{{res['phi_Mn']:.2f}}} = {res['rasio']:.3f}")
        banner_status(res, Mu)


def halaman_panduan():
    judul_halaman("📖", "Panduan", "Penjelasan istilah dengan bahasa sehari-hari.")
    with kartu("panduan"):
        with st.expander("Mengapa beton harus dipasangi besi?", expanded=True):
            st.markdown("Beton kuat menahan tekanan tetapi rapuh jika ditarik. Besi dipasang di bagian bawah "
                        "balok untuk menahan gaya tarik.")
        with st.expander("Apa itu selimut beton (cc)?"):
            st.markdown("Lapisan beton terluar yang membungkus besi agar tidak terkena air dan kelembapan "
                        "yang memicu karat. Makin ekstrem lingkungannya, makin tebal selimutnya.")
        with st.expander("Apa arti regangan tarik εt ≥ 0.004?"):
            st.markdown("Ukuran kelenturan besi. Jika cukup besar, besi melar perlahan saat kelebihan beban "
                        "sehingga balok melendut memberi peringatan sebelum rusak.")
        with st.expander("Apa itu rasio pembebanan?"):
            st.markdown("Perbandingan beban Mu terhadap kapasitas φ·Mn. Di bawah 100% berarti kapasitas masih cukup; "
                        "di atas 100% berarti balok tidak sanggup.")
        with st.expander("Cara membaca diagram"):
            st.markdown("- **Kiri:** penampang, lingkaran merah adalah besi utama, area biru muda adalah zona tekan.\n"
                        "- **Tengah:** diagram regangan, segitiga biru (tekan) dan merah (tarik).\n"
                        "- **Kanan:** blok tegangan beton 0.85·f'c setinggi a, dan gaya tarik baja T = As·fy.")
    st.info("Aplikasi ini hanya alat bantu hitung. Hasilnya wajib diverifikasi oleh ahli struktur sebelum dipakai "
            "untuk perencanaan atau pelaksanaan.")


# ===============================================================
# MAIN
# ===============================================================
def main():
    st.set_page_config(page_title="BeamStruct Studio | Evaluasi Balok SNI 2847:2019", page_icon="🏛️",
                       layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)
    inisialisasi()

    data = ambil_data()
    res = hitung(data)

    with st.sidebar:
        st.markdown('<div class="brand">🏛️ BeamStruct Studio</div>'
                    '<div class="brand-sub">Evaluasi balok beton bertulang • SNI 2847:2019</div>',
                    unsafe_allow_html=True)
        st.radio("Menu", MENU, key="halaman", label_visibility="collapsed")
        if res["ok"]:
            aman = res["status"] == "AMAN"
            st.markdown(f'<div class="side-status {"ok" if aman else "bad"}"><b>{res["status"]}</b><br>'
                        f'Balok {data["b"]:.0f}×{data["h"]:.0f} mm • terpakai {res["rasio"]*100:.1f}%</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<div class="side-status wait"><b>Data belum valid</b><br>Cek halaman Input Parameter.</div>',
                        unsafe_allow_html=True)
        st.caption("Alat bantu hitung. Verifikasi oleh ahli struktur tetap diperlukan.")

    halaman = st.session_state.halaman
    if halaman == MENU[0]:
        halaman_dashboard(res, data)
    elif halaman == MENU[1]:
        halaman_input(res)
    elif halaman == MENU[2]:
        halaman_analisis(res, data)
    elif halaman == MENU[3]:
        halaman_simulasi(res, data)
    elif halaman == MENU[4]:
        halaman_rincian(res, data)
    else:
        halaman_panduan()


if __name__ == "__main__":
    main()