from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from supabase_client import supabase

from jelajahi.detail import KOLOM_FOTO, FOTO_VALID, _bersih, _foto, _foto_utama, _kredit, _singkat, foto_kosong

router = APIRouter(prefix="/beranda", tags=["Beranda"])

Kategori = Literal["all", "budaya", "alam", "olahraga", "edukasi"]


@router.get("/populer")
def destinasi_populer(
    kategori: Kategori = Query("all", description="Filter kategori"),
):
    try:
        # 1. Ambil 6 wisata dengan rating tertinggi, yang punya foto asli didahulukan
        def teratas(hanya_id=None):
            # rating NULL harus dibuang: di Postgres NULL dianggap terbesar saat desc
            query = (
                supabase.table("Wisata-bali")
                .select("id, nama, kategori, kabupaten_kota, preferensi, rating")
                .not_.is_("rating", "null")
            )
            if kategori != "all":
                # ilike tanpa wildcard = cocok persis tapi tidak peka huruf besar/kecil
                query = query.ilike("kategori", kategori)
            if hanya_id:
                query = query.in_("id", hanya_id)
            return query.order("rating", desc=True).limit(6).execute().data

        # foto asli = yang punya nama fotografer
        berfoto = sorted({
            f["wisata_id"]
            for f in supabase.table("wisata_foto").select("wisata_id").not_.is_("fotografer", "null").execute().data
        })
        wisata = teratas(berfoto) if berfoto else []

        if len(wisata) < 6:  # kategori yang foto aslinya kurang dari 6 diisi wisata lain
            sudah = {w["id"] for w in wisata}
            wisata += [w for w in teratas() if w["id"] not in sudah][: 6 - len(wisata)]

        if not wisata:
            return {"kategori": kategori, "data": []}

        # 2. Ambil deskripsi dari wisata_detail untuk 6 wisata tadi
        ids = [w["id"] for w in wisata]
        detail = (
            supabase.table("wisata_detail")
            .select("wisata_id, deskripsi, photo_url_utama")
            .in_("wisata_id", ids)
            .execute()
            .data
        )
        deskripsi_map, utama_map = {}, {}
        for d in detail:
            deskripsi_map.setdefault(d["wisata_id"], _bersih(d["deskripsi"]))
            utama_map.setdefault(d["wisata_id"], _foto_utama(d["photo_url_utama"], d["wisata_id"]))

        # foto: yang is_primary dulu, cadangan photo_url_utama
        foto_rows = (
            supabase.table("wisata_foto")
            .select(KOLOM_FOTO)
            .in_("wisata_id", ids)
            .order("is_primary", desc=True)
            .order("urutan")
            .execute()
            .data
        )
        foto_map = {}
        for f in foto_rows:
            if _foto(f["photo_url"]):
                foto_map.setdefault(f["wisata_id"], f)

        # Prioritaskan kandidat baru yang benar-benar cocok dengan foto utama.
        for wid, url in utama_map.items():
            if url and FOTO_VALID.get(str(wid)) == url:
                cocok = next((f for f in foto_rows if f["wisata_id"] == wid and _bersih(f.get("photo_url")) == url), None)
                foto_map[wid] = cocok or {"photo_url": url}

        # 3. Gabungkan
        hasil = [
            {
                "id": w["id"],
                "nama": w["nama"],
                "rating": w["rating"],
                "foto": (foto_map[w["id"]]["photo_url"] if w["id"] in foto_map else utama_map.get(w["id"]))
                or foto_kosong(w["nama"]),
                "kredit_foto": _kredit(foto_map.get(w["id"])),
                "deskripsi": (deskripsi_map.get(w["id"]) and _singkat(deskripsi_map[w["id"]]))
                or f'{w["nama"]} termasuk {_bersih(w.get("preferensi")) or _bersih(w.get("kategori")) or "wisata"} di {_bersih(w.get("kabupaten_kota")) or "Bali"}.',
            }
            for w in wisata
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal mengambil destinasi populer: {e}")

    return {"kategori": kategori, "data": hasil}