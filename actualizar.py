import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime

# Configuración
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
BASE_URL = "https://www.cinesa.es"
CARTELERA_URL = "https://www.cinesa.es/peliculas/"

def limpiar_titulo_gemini(titulo_sucio):
    """Limpia el título usando Gemini para quitar etiquetas comerciales"""
    if not GEMINI_API_KEY:
        return titulo_sucio
    
    prompt = f"""Limpia este título de película de Cinesa. 
Quita palabras como: VOSE, ATMOS, 4DX, IMAX, 3D, Digital, Subtitulada, Doblada, etc.
Devuelve SOLO el título limpio, nada más.

Título: {titulo_sucio}"""

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }
        r = requests.post(url, json=payload, timeout=15)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"Error Gemini: {e}")
        return titulo_sucio


def buscar_tmdb(titulo):
    """Busca la película en TMDB filtrando por España"""
    if not TMDB_API_KEY:
        return None
    
    url = "https://api.themoviedb.org/3/search/movie"
    params = {
        "api_key": TMDB_API_KEY,
        "query": titulo,
        "language": "es-ES",
        "region": "ES",
        "include_adult": False
    }
    
    try:
        r = requests.get(url, params=params, timeout=10)
        results = r.json().get("results", [])
        if results:
            return results[0]
    except Exception as e:
        print(f"Error TMDB: {e}")
    return None


def obtener_cartelera():
    """Extrae las películas de la cartelera de Cinesa"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    r = requests.get(CARTELERA_URL, headers=headers, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")
    
    peliculas = []
    # Nota: este selector puede necesitar ajuste si Cinesa cambia la web
    cards = soup.select("article, .movie-card, .film-item, a[href*='/peliculas/']")
    
    for card in cards:
        titulo_elem = card.select_one("h2, h3, .title, .movie-title")
        if not titulo_elem:
            continue
            
        titulo_sucio = titulo_elem.get_text(strip=True)
        if not titulo_sucio or len(titulo_sucio) < 2:
            continue
            
        titulo_limpio = limpiar_titulo_gemini(titulo_sucio)
        tmdb = buscar_tmdb(titulo_limpio)
        
        if tmdb:
            pelicula = {
                "id": f"tt{tmdb.get('id')}" if not str(tmdb.get('id')).startswith('tt') else str(tmdb.get('id')),
                "type": "movie",
                "name": tmdb.get("title") or titulo_limpio,
                "poster": f"https://image.tmdb.org/t/p/w500{tmdb['poster_path']}" if tmdb.get("poster_path") else None,
                "background": f"https://image.tmdb.org/t/p/original{tmdb['backdrop_path']}" if tmdb.get("backdrop_path") else None,
                "description": tmdb.get("overview"),
                "releaseInfo": str(tmdb.get("release_date", ""))[:4],
                "imdbRating": str(tmdb.get("vote_average", ""))
            }
            peliculas.append(pelicula)
            print(f"✓ {titulo_limpio}")
        else:
            print(f"✗ No encontrada en TMDB: {titulo_limpio}")
    
    # Eliminar duplicados
    vistos = set()
    unicas = []
    for p in peliculas:
        if p["name"] not in vistos:
            vistos.add(p["name"])
            unicas.append(p)
    
    return unicas


def generar_manifest(peliculas):
    """Genera el manifest.json compatible con Nuvio/Stremio"""
    manifest = {
        "id": "community.cinesa-espana",
        "version": "1.0.0",
        "name": "Cinesa España",
        "description": "Cartelera actual de Cinesa España (actualizado diariamente)",
        "logo": "https://www.cinesa.es/favicon.ico",
        "resources": ["catalog"],
        "types": ["movie"],
        "catalogs": [
            {
                "type": "movie",
                "id": "cinesa",
                "name": "Cinesa Ahora en Cines",
                "extra": []
            }
        ],
        "idPrefixes": ["tt"]
    }
    
    # Guardamos también el catálogo de metas
    catalog = {
        "metas": peliculas
    }
    
    return manifest, catalog


def main():
    print(f"Actualizando cartelera Cinesa - {datetime.now()}")
    peliculas = obtener_cartelera()
    print(f"\nTotal películas encontradas: {len(peliculas)}")
    
    manifest, catalog = generar_manifest(peliculas)
    
    with open("manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    
    with open("catalog.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
    
    print("Archivos generados: manifest.json y catalog.json")


if __name__ == "__main__":
    main()
