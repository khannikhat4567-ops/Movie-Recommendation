import pandas as pd
import pickle
from tmdb import get_poster_url

movies = pd.read_csv("dataset/movie.csv")
similarity = pickle.load(open("dataset/similarity.pkl", "rb"))


def safe_genre(genre_val):
    """Convert genre to string, handling NaN/float values."""
    if pd.isna(genre_val):
        return "General"
    return str(genre_val)


def recommend(movie_name, n=6):
    movie = movies[movies["title"].str.lower() == movie_name.lower()]

    if movie.empty:
        return []

    idx = movie.index[0]

    distances = sorted(
        list(enumerate(similarity[idx])),
        key=lambda x: x[1],
        reverse=True
    )[1:n+1]

    result = []

    for i, score in distances:
        title = movies.iloc[i]["title"]
        poster = get_poster_url(title)

        result.append({
            "title": title,
            "genre": safe_genre(movies.iloc[i]["genre"]),
            "rating": movies.iloc[i]["rating"],
            "poster": poster,
            "score": round(score * 100, 2)
        })

    return result


def recommend_by_genre(genre_name, n=12):
    """Get top rated movies for a specific genre."""
    genre_lower = genre_name.lower()

    def genre_match(genre_str):
        return genre_lower in str(genre_str).lower()

    filtered = movies[movies["genre"].apply(genre_match)]
    filtered = filtered.sort_values(by="rating", ascending=False).head(n)

    result = []
    for _, row in filtered.iterrows():
        poster = get_poster_url(row["title"])
        result.append({
            "title": row["title"],
            "genre": safe_genre(row["genre"]),
            "rating": row["rating"],
            "poster": poster,
            "id": row["id"]
        })
    return result


def get_all_genres():
    """Extract all unique genres from the dataset."""
    all_genres = set()
    for genre_str in movies["genre"].dropna():
        for g in str(genre_str).split(","):
            g = g.strip()
            if g:
                all_genres.add(g)
    return sorted(all_genres)


def search_movies(query, n=8):
    """Search movies by title."""
    if not query:
        return []
    filtered = movies[movies["title"].str.contains(query, case=False, na=False)]
    return filtered["title"].head(n).tolist()


def get_top_movies(n=12):
    """Get top rated movies."""
    top = movies.sort_values(by="rating", ascending=False).head(n)
    result = []
    for _, row in top.iterrows():
        poster = get_poster_url(row["title"])
        result.append({
            "title": row["title"],
            "genre": safe_genre(row["genre"]),
            "rating": row["rating"],
            "poster": poster,
            "id": row["id"]
        })
    return result
