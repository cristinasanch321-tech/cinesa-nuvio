import requests
import json
import os
from datetime import datetime

# Configuración (el secret TMDB_API_KEY se configura en el repo:
# Settings > Secrets and variables > Actions)
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_BASE = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p"

# NOTA IMPORTANTE: ya NO se intenta scrapear www.cinesa.es porque Cloudflare
# bloquea las peticiones sin navegador ("Just a moment...") desde GitHub
# Actions. Usamos la lista "Ahora en cines" de TMDB para España, que es la
# cartelera real de las salas españolas (Cinesa incluida) y además devuelve
# títulos limpios, sin etiquetas comerciales, por lo que Gemini deja de ser
# necesario.


def obtener_estrenos_es():
    """Películas ahora en cines en España (TMDB 'now_playing', región ES)."""
    peliculas = []
    for page in (1, 2):
        r = requests.get(
            f"{TMDB_BASE}/movie/now_playing",
            params={
                "api_key": TMDB_API_KEY,
                "language": "es-ES",
                "region": "ES",
                "page": page,
            },
            timeout=15,
        )
        r.raise_for_status()
        peliculas += r.json().get("results", [])
    return peliculas


def obtener_imdb_id(tmdb_id):
    """Convierte el ID de TMDB en el ID real de IMDb (tt...)."""
    r = requests.get(
        f"{TMDB_BASE}/movie/{tmdb_id}/external_ids",
        params={"api_key": TMDB_API_KEY},
        timeout=10,
    )
    r.raise_for_status()
    return r.json().get("imdb_id")


def main():
    print(f"Actualizando cartelera Cinesa - {datetime.now()}")
    if not TMDB_API_KEY:
        raise SystemExit("Falta el secret TMDB_API_KEY en el repositorio")

    hoy = datetime.now().strftime("%Y%m%d")
    metas = []
    vistos = set()

    for peli in obtener_estrenos_es():
        tmdb_id = peli.get("id")
        if not tmdb_id or tmdb_id in vistos:
            continue
        vistos.add(tmdb_id)

        try:
            imdb = obtener_imdb_id(tmdb_id)
        except Exception as e:
            print(f"Error IMDb para TMDB {tmdb_id}: {e}")
            continue
        if not imdb:
            continue

        meta = {
            "id": imdb,
            "type": "movie",
            "name": peli.get("title") or peli.get("original_title"),
            "poster": f"{IMG}/w500{peli['poster_path']}" if peli.get("poster_path") else None,
            "background": f"{IMG}/original{peli['backdrop_path']}" if peli.get("backdrop_path") else None,
            "description": peli.get("overview"),
            "releaseInfo": str(peli.get("release_date", ""))[:4],
            "imdbRating": str(peli.get("vote_average", "")),
        }
        metas.append(meta)
        print(f"OK  {meta['name']} ({imdb})")

    manifest = {
        "id": "community.cinesa-espana",
        # La versión cambia cada día para que Nuvio refresque la caché del catálogo
        "version": f"1.0.{hoy}",
        "name": "Cinesa España",
        "description": f"Cartelera actual de Cinesa España (actualizada el {hoy[:4]}-{hoy[4:6]}-{hoy[6:]})",
        "logo": "https://www.cinesa.es/favicon.ico",
        "resources": ["catalog"],
        "types": ["movie"],
        "catalogs": [
            {
                "type": "movie",
                "id": "cinesa",
                "name": "Cinesa Ahora en Cines",
                "extra": [],
            }
        ],
        "idPrefixes": ["tt"],
    }
    catalog = {"metas": metas}

    with open("manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open("catalog.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    print(f"\nTotal peliculas: {len(metas)}")
    if not metas:
        raise SystemExit("El catalogo salio vacio: revisa la clave de TMDB")


if __name__ == "__main__":
    main()
