"""
Poster CSV Generator
-------------------
Bulk-fetches poster URLs for ALL movies from Wikipedia and caches them.
Creates dataset/posters.csv mapping every movie title to its poster URL.

Run: python generate_posters_csv.py
"""

import pandas as pd
import os
import hashlib
import requests
import time
import argparse
from urllib.parse import quote

# Paths
MOVIE_CSV = "dataset/movie.csv"
POSTER_CSV = "dataset/posters.csv"
POSTER_CACHE_DIR = os.path.join("static", "images", "posters")

# Local static images for popular movies
LOCAL_IMAGES = {
    "interstellar": "/static/images/interstellar.jpg",
    "inception": "/static/images/inception.jpg",
    "the dark knight": "/static/images/darkknight.jpg",
    "the dark knight rises": "/static/images/darkknight.jpg",
    "dune": "/static/images/dune.jpg",
}

DEFAULT_POSTER = "/static/images/poster-placeholder.svg"

# Wikipedia API endpoint
WIKI_API_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"

# User agent for Wikipedia requests
HEADERS = {"User-Agent": "CineAI/1.0 (movie recommendation app; poster generator)"}

# Rate limiting - be nice to Wikipedia
REQUEST_DELAY = 0.5  # seconds between requests

# Timeouts
CONNECT_TIMEOUT = 5
READ_TIMEOUT = 8


def get_cached_poster_path(title):
    """Return the file path and URL for a cached poster."""
    digest = hashlib.sha256(title.strip().lower().encode("utf-8")).hexdigest()
    filename = f"{digest}.jpg"
    filepath = os.path.join(POSTER_CACHE_DIR, filename)
    url = f"/static/images/posters/{filename}"
    return filepath, url


def get_local_image_url(title):
    """Check if a movie has a local static image."""
    key = title.lower().strip()
    if key in LOCAL_IMAGES:
        return LOCAL_IMAGES[key]
    for movie_key, image_url in LOCAL_IMAGES.items():
        if movie_key in key or key in movie_key:
            return image_url
    return None


def fetch_wikipedia_image(title):
    """
    Fetch a movie poster image from Wikipedia.
    Returns the cached URL if successful, or None.
    """
    filepath, url = get_cached_poster_path(title)

    # Already cached and valid?
    if os.path.isfile(filepath) and os.path.getsize(filepath) > 1024:
        return url

    try:
        # Fetch page summary from Wikipedia
        safe_title = quote(title.strip().replace(" ", "_"), safe="_()'")
        response = requests.get(
            WIKI_API_URL + safe_title,
            headers=HEADERS,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
        )
        response.raise_for_status()
        summary = response.json()

        # Get image URL from response
        artwork_url = None
        if "originalimage" in summary and summary["originalimage"]:
            artwork_url = summary["originalimage"].get("source")
        if not artwork_url and "thumbnail" in summary and summary["thumbnail"]:
            artwork_url = summary["thumbnail"].get("source")
        if not artwork_url:
            return None

        # Download the image
        img_response = requests.get(
            artwork_url,
            headers=HEADERS,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
        )
        img_response.raise_for_status()

        # Validate it's an image and has content
        content_type = img_response.headers.get("content-type", "")
        if not content_type.startswith("image/") or len(img_response.content) <= 1024:
            return None

        # Save to cache
        os.makedirs(POSTER_CACHE_DIR, exist_ok=True)
        temp_path = f"{filepath}.tmp"
        with open(temp_path, "wb") as f:
            f.write(img_response.content)
        os.replace(temp_path, filepath)

        return url

    except requests.exceptions.RequestException:
        return None
    except Exception:
        return None


def main(offline=False):
    print("=" * 60)
    print("Poster CSV Generator")
    print("=" * 60)

    # Load movies
    print("\n📂 Loading movies from", MOVIE_CSV)
    movies = pd.read_csv(MOVIE_CSV)
    total_movies = len(movies)
    print(f"   Found {total_movies} movies")

    # Check existing cache
    os.makedirs(POSTER_CACHE_DIR, exist_ok=True)
    cached_files = set(os.listdir(POSTER_CACHE_DIR)) if os.path.isdir(POSTER_CACHE_DIR) else set()

    # Prepare results
    results = []
    local_count = 0
    cached_count = 0
    fetched_count = 0
    fallback_count = 0

    print(f"\n🖼️  Processing {total_movies} movies...\n")

    start_time = time.time()

    for idx, row in movies.iterrows():
        movie_id = row["id"]
        title = row["title"]
        poster_url = None

        # 1. Check local static images
        local_url = get_local_image_url(title)
        if local_url:
            poster_url = local_url
            local_count += 1
        else:
            # 2. Check cached poster directory
            filepath, cached_url = get_cached_poster_path(title)
            _, filename = os.path.split(filepath)
            if filename in cached_files and os.path.isfile(filepath) and os.path.getsize(filepath) > 1024:
                poster_url = cached_url
                cached_count += 1
            elif offline:
                # Keep every record renderable even when this machine has no
                # internet access.  The app will use this local asset instead
                # of attempting a network request for every page view.
                poster_url = DEFAULT_POSTER
                fallback_count += 1
            else:
                # 3. Try to fetch from Wikipedia
                print(f"   ⬇️  Fetching poster for: {title[:50]:50s} ... ", end="", flush=True)
                wiki_url = fetch_wikipedia_image(title)
                if wiki_url:
                    poster_url = wiki_url
                    fetched_count += 1
                    print("✅")
                else:
                    poster_url = DEFAULT_POSTER
                    fallback_count += 1
                    print("⚠️  (fallback)")

                # Rate limiting
                time.sleep(REQUEST_DELAY)

        results.append({
            "id": movie_id,
            "title": title,
            "poster_url": poster_url,
        })

        # Progress update
        if (idx + 1) % 100 == 0:
            elapsed = time.time() - start_time
            rate = (idx + 1) / elapsed if elapsed > 0 else 0
            print(f"\n   📊 Progress: {idx + 1}/{total_movies} "
                  f"({(idx + 1) / total_movies * 100:.1f}%) "
                  f"@ {rate:.1f} movies/sec")

    # Save CSV
    print(f"\n💾 Saving poster mappings to {POSTER_CSV} ...")
    df = pd.DataFrame(results)
    df.to_csv(POSTER_CSV, index=False)

    # Summary
    elapsed = time.time() - start_time
    print("\n" + "=" * 60)
    print("✅ COMPLETE!")
    print("=" * 60)
    print(f"   Total movies:    {total_movies}")
    print(f"   Local images:    {local_count}")
    print(f"   Cache hits:      {cached_count}")
    print(f"   Downloaded:      {fetched_count}")
    print(f"   Fallback:        {fallback_count}")
    print(f"   Time taken:      {elapsed:.1f}s")
    print(f"   Avg speed:       {total_movies / elapsed:.1f} movies/sec")
    print(f"\n📁 Output: {POSTER_CSV}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create the movie poster mapping CSV.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use cached posters and the local fallback only; do not make network requests.",
    )
    args = parser.parse_args()
    main(offline=args.offline)

