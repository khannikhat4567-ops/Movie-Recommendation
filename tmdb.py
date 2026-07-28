"""TMDB API Module - Fallback to local images when no API key is present"""
import os
import hashlib
import csv
from functools import lru_cache
from urllib.parse import quote

# Local static images for popular movies (used as fallback)
LOCAL_IMAGES = {
    "interstellar": "interstellar.jpg",
    "inception": "inception.jpg",
    "the dark knight": "darkknight.jpg",
    "the dark knight rises": "darkknight.jpg",
    "dune": "dune.jpg",
}

DEFAULT_POSTER = "/static/images/poster-placeholder.svg"
DEFAULT_BACKDROP = "/static/images/hero-local.jpg"
POSTER_CACHE_DIR = os.path.join(os.path.dirname(__file__), "static", "images", "posters")
POSTER_CSV = os.path.join(os.path.dirname(__file__), "dataset", "posters.csv")

# Try to import requests, if not available we rely purely on local images
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

API_KEY = ""  # No API key by default, uses local images


@lru_cache(maxsize=1)
def _poster_map():
    """Load the pre-generated poster mapping once per application process."""
    if not os.path.isfile(POSTER_CSV):
        return {}
    try:
        with open(POSTER_CSV, newline="", encoding="utf-8") as poster_file:
            return {
                row["title"].strip().casefold(): row["poster_url"]
                for row in csv.DictReader(poster_file)
                if row.get("title") and row.get("poster_url")
            }
    except (OSError, csv.Error):
        return {}


def get_local_image_path(title):
    """Get local static image filename for a movie title, or None."""
    key = title.lower().strip()
    if key in LOCAL_IMAGES:
        return LOCAL_IMAGES[key]
    # Also check partial matches
    for movie_key, filename in LOCAL_IMAGES.items():
        if movie_key in key or key in movie_key:
            return filename
    return None


def get_local_image_url(title):
    """Get URL for a local static image, or None."""
    filename = get_local_image_path(title)
    image_path = os.path.join(os.path.dirname(__file__), "static", "images", filename) if filename else None
    if image_path and os.path.isfile(image_path) and os.path.getsize(image_path) > 0:
        return f"/static/images/{filename}"
    return None


def _poster_cache_url(title):
    """Return the project URL and filesystem path for a cached poster."""
    digest = hashlib.sha256(title.strip().lower().encode("utf-8")).hexdigest()
    filename = f"{digest}.jpg"
    return f"/static/images/posters/{filename}", os.path.join(POSTER_CACHE_DIR, filename)


@lru_cache(maxsize=2048)
def get_catalog_poster_url(title):
    """Fetch a real movie poster from Wikipedia and cache it locally."""
    cached_url, cached_path = _poster_cache_url(title)
    if os.path.isfile(cached_path) and os.path.getsize(cached_path) > 1024:
        return cached_url

    if not REQUESTS_AVAILABLE:
        return None

    try:
        response = requests.get(
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + quote(title.strip().replace(" ", "_"), safe="_()'"),
            headers={"User-Agent": "CineAI/1.0 (local movie recommendation app)"},
            timeout=4,
        )
        response.raise_for_status()
        summary = response.json()
        artwork_url = (summary.get("originalimage") or summary.get("thumbnail") or {}).get("source")
        if not artwork_url:
            return None

        image_response = requests.get(
            artwork_url,
            headers={"User-Agent": "CineAI/1.0 (local movie recommendation app)"},
            timeout=6,
        )
        image_response.raise_for_status()
        if not image_response.headers.get("content-type", "").startswith("image/") or len(image_response.content) <= 1024:
            return None

        os.makedirs(POSTER_CACHE_DIR, exist_ok=True)
        temporary_path = f"{cached_path}.tmp"
        with open(temporary_path, "wb") as image_file:
            image_file.write(image_response.content)
        os.replace(temporary_path, cached_path)
        return cached_url
    except Exception:
        return None


def search_movie(movie_name):
    """
    Search for a movie. Returns a dict with poster_path and backdrop_path.
    Falls back to None if no API key.
    """
    if not API_KEY or API_KEY == "PASTE_YOUR_TMDB_API_KEY_HERE" or not REQUESTS_AVAILABLE:
        # Use local image fallback
        local_img = get_local_image_url(movie_name)
        if local_img:
            return {
                "poster_path": local_img,
                "backdrop_path": local_img,
                "id": None,
                "title": movie_name,
                "local": True
            }
        return None

    try:
        url = "https://api.themoviedb.org/3/search/movie"
        params = {"api_key": API_KEY, "query": movie_name}
        response = requests.get(url, params=params, timeout=5)
        if response.status_code != 200:
            return None
        data = response.json()
        if "results" not in data or len(data["results"]) == 0:
            return None
        result = data["results"][0]
        result["local"] = False
        return result
    except Exception:
        return None


def movie_details(movie_id):
    """Get movie details. Returns empty dict if TMDB fails."""
    if not movie_id or not API_KEY or API_KEY == "PASTE_YOUR_TMDB_API_KEY_HERE" or not REQUESTS_AVAILABLE:
        return {}
    try:
        url = f"https://api.themoviedb.org/3/movie/{movie_id}"
        params = {"api_key": API_KEY}
        response = requests.get(url, params=params, timeout=5)
        if response.status_code != 200:
            return {}
        return response.json()
    except Exception:
        return {}


def movie_videos(movie_id):
    """Get movie videos. Returns empty dict if TMDB fails."""
    if not movie_id or not API_KEY or API_KEY == "PASTE_YOUR_TMDB_API_KEY_HERE" or not REQUESTS_AVAILABLE:
        return {"results": []}
    try:
        url = f"https://api.themoviedb.org/3/movie/{movie_id}/videos"
        params = {"api_key": API_KEY}
        response = requests.get(url, params=params, timeout=5)
        if response.status_code != 200:
            return {"results": []}
        return response.json()
    except Exception:
        return {"results": []}


def get_poster_url(title):
    """Get a poster URL from the pre-generated mapping or a guaranteed fallback."""
    # Try local first
    local_url = get_local_image_url(title)
    if local_url:
        return local_url

    mapped_url = _poster_map().get(str(title).strip().casefold())
    if mapped_url:
        return mapped_url

    # API lookups are retained only for projects configured with a TMDB key.
    # Without a key this path never performs a live Wikipedia request, which
    # avoids broken or slow images during normal page rendering.
    tmdb_data = search_movie(title)
    if tmdb_data and tmdb_data.get("poster_path") and not tmdb_data.get("local", False):
        return f"https://image.tmdb.org/t/p/w500{tmdb_data['poster_path']}"

    return DEFAULT_POSTER


def get_backdrop_url(title):
    """Get backdrop URL for a movie."""
    local_url = get_local_image_url(title)
    if local_url:
        return local_url

    tmdb_data = search_movie(title)
    if tmdb_data and tmdb_data.get("backdrop_path") and not tmdb_data.get("local", False):
        return f"https://image.tmdb.org/t/p/original{tmdb_data['backdrop_path']}"

    return DEFAULT_BACKDROP

