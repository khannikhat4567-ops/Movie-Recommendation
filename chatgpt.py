"""
AI Chatbot Module - Provides rule-based movie recommendations.
Can optionally use Google Gemini API if configured.
"""
import pandas as pd
import re

GEMINI_API_KEY = "PASTE_YOUR_GEMINI_API_KEY_HERE"

# Genre keywords for rule-based matching
GENRE_KEYWORDS = {
    "action": "Action",
    "adventure": "Adventure",
    "sci-fi": "ScienceFiction",
    "science fiction": "ScienceFiction",
    "comedy": "Comedy",
    "romance": "Romance",
    "drama": "Drama",
    "horror": "Horror",
    "thriller": "Thriller",
    "fantasy": "Fantasy",
    "crime": "Crime",
    "animation": "Animation",
    "family": "Family",
    "mystery": "Mystery",
    "war": "War",
    "history": "History",
    "music": "Music",
    "documentary": "Documentary",
    "western": "Western",
}


def safe_genre_str(genre_val):
    """Convert genre to string, handling NaN/float values."""
    if pd.isna(genre_val):
        return "General"
    return str(genre_val)


def extract_genre_from_query(query):
    """Extract genre from natural language query."""
    query_lower = query.lower()
    for keyword, genre in GENRE_KEYWORDS.items():
        if keyword in query_lower:
            return genre
    return None


def get_genre_based_recommendations(genre_column_name, n=5):
    """Get movies matching a genre column name."""
    try:
        movies = pd.read_csv("dataset/movie.csv")
        matches = movies[movies["genre"].str.contains(genre_column_name, case=False, na=False)]
        matches = matches.sort_values(by="rating", ascending=False).head(n)

        from tmdb import get_poster_url
        result = []
        for _, row in matches.iterrows():
            poster = get_poster_url(row["title"])
            result.append({
                "title": row["title"],
                "genre": safe_genre_str(row["genre"]),
                "rating": row["rating"],
                "poster": poster,
                "score": "AI Match"
            })
        return result
    except Exception:
        return []


def get_query_based_recommendations(query, n=5):
    """Get recommendations based on query keywords."""
    try:
        movies = pd.read_csv("dataset/movie.csv")

        # Check for mood keywords
        mood_keywords = {
            "happy": ["Comedy", "Romance", "Family", "Animation"],
            "funny": ["Comedy"],
            "sad": ["Drama", "Romance"],
            "scary": ["Horror", "Thriller", "Mystery"],
            "exciting": ["Action", "Adventure", "Thriller"],
            "romantic": ["Romance", "Drama"],
            "thoughtful": ["Drama", "Mystery", "ScienceFiction"],
            "boring": ["Action", "Adventure", "Thriller"],
            "fun": ["Comedy", "Animation", "Adventure", "Family"],
            "serious": ["Drama", "Crime", "History"],
        }

        query_lower = query.lower()

        # Check mood-based
        for mood, genres in mood_keywords.items():
            if mood in query_lower:
                genre_pattern = "|".join(genres)
                matches = movies[movies["genre"].str.contains(genre_pattern, case=False, na=False)]
                matches = matches.sort_values(by="rating", ascending=False).head(n)

                from tmdb import get_poster_url
                result = []
                for _, row in matches.iterrows():
                    poster = get_poster_url(row["title"])
                    result.append({
                        "title": row["title"],
                        "genre": safe_genre_str(row["genre"]),
                        "rating": row["rating"],
                        "poster": poster,
                        "score": "AI Match"
                    })
                return result

        # Check for specific genre
        genre = extract_genre_from_query(query)
        if genre:
            return get_genre_based_recommendations(genre, n)

        # Check for movie title in query
        all_titles = movies["title"].tolist()
        for title in all_titles:
            if title.lower() in query_lower:
                from recommend import recommend
                recs = recommend(title, n)
                for r in recs:
                    r["score"] = "AI Match"
                return recs

        # Check for "popular", "top", "best" keywords
        if any(kw in query_lower for kw in ["popular", "top", "best", "recommend", "suggest"]):
            top = movies.sort_values(by="rating", ascending=False).head(n)
            from tmdb import get_poster_url
            result = []
            for _, row in top.iterrows():
                poster = get_poster_url(row["title"])
                result.append({
                    "title": row["title"],
                    "genre": safe_genre_str(row["genre"]),
                    "rating": row["rating"],
                    "poster": poster,
                    "score": "Top Rated"
                })
            return result

        return []

    except Exception:
        return []


def chat(query):
    """
    Main chat function. Returns movie recommendations based on the query.
    Uses Gemini API if configured, otherwise falls back to rule-based.
    """
    if GEMINI_API_KEY and GEMINI_API_KEY != "PASTE_YOUR_GEMINI_API_KEY_HERE":
        try:
            import google.generativeai as genai
            import json

            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-1.5-flash')

            prompt = f"""You are a movie recommendation assistant. 
            The user says: '{query}'.
            Provide a list of up to 5 recommended movie titles in a valid JSON array format.
            Output ONLY the JSON array, for example: ["Inception", "Interstellar"]."""

            response = model.generate_content(prompt)
            text = response.text.strip()
            if text.startswith("```"):
                text = "\n".join(text.split("\n")[1:-1])

            titles = json.loads(text)
            movies = pd.read_csv("dataset/movie.csv")
            from tmdb import get_poster_url

            result = []
            for title in titles:
                movie = movies[movies["title"].str.lower() == title.lower()]
                if not movie.empty:
                    idx = movie.index[0]
                    poster = get_poster_url(title)
                    result.append({
                        "title": movies.iloc[idx]["title"],
                        "genre": safe_genre_str(movies.iloc[idx]["genre"]),
                        "rating": movies.iloc[idx]["rating"],
                        "poster": poster,
                        "score": "AI Match"
                    })
            return result
        except Exception as e:
            print("Gemini API error:", e)

    # Rule-based fallback
    return get_query_based_recommendations(query)
