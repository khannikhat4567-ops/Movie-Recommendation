from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
import pandas as pd
import sqlite3
import os
import hashlib
from functools import wraps
from recommend import recommend, get_top_movies, recommend_by_genre, get_all_genres, search_movies
from tmdb import get_poster_url, get_backdrop_url, get_local_image_url
from chatgpt import chat

app = Flask(__name__)
app.secret_key = "cineai-secret-key-2026"

# Load dataset
movies = pd.read_csv("dataset/movie.csv")


# ============= AUTH HELPERS =============

def init_db():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            movie_title TEXT NOT NULL,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, movie_title)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            movie_title TEXT NOT NULL,
            viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


# ============= MAIN ROUTES =============

@app.route("/")
def home():
    top_movies = get_top_movies(12)
    all_genres = get_all_genres()
    return render_template("index.html", movies=top_movies, genres=all_genres)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password FROM users WHERE username = ? OR email = ?",
                       (username, username))
        user = cursor.fetchone()
        conn.close()

        if user and user[2] == hash_password(password):
            session["user_id"] = user[0]
            session["username"] = user[1]
            flash("Login successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()

        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("register.html")

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                           (username, email, hash_password(password)))
            conn.commit()
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username or email already exists.", "error")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]

    # Get favorites
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT movie_title FROM favorites WHERE user_id = ? ORDER BY added_at DESC LIMIT 10",
                   (user_id,))
    favorite_titles = [row[0] for row in cursor.fetchall()]

    cursor.execute("""
        SELECT movie_title, viewed_at FROM history 
        WHERE user_id = ? ORDER BY viewed_at DESC LIMIT 10
    """, (user_id,))
    history_rows = cursor.fetchall()
    conn.close()

    # Get movie details for favorites
    favorites = []
    for title in favorite_titles:
        movie_data = movies[movies["title"].str.lower() == title.lower()]
        if not movie_data.empty:
            row = movie_data.iloc[0]
            favorites.append({
                "title": row["title"],
                "genre": row["genre"],
                "rating": row["rating"],
                "poster": get_poster_url(row["title"])
            })

    # Get movie details for history
    history = []
    for title, viewed_at in history_rows:
        movie_data = movies[movies["title"].str.lower() == title.lower()]
        if not movie_data.empty:
            row = movie_data.iloc[0]
            history.append({
                "title": row["title"],
                "genre": row["genre"],
                "rating": row["rating"],
                "poster": get_poster_url(row["title"]),
                "viewed_at": viewed_at
            })

    return render_template("dashboard.html",
                           favorites=favorites,
                           history=history,
                           username=session.get("username"))


@app.route("/profile")
@login_required
def profile():
    user_id = session["user_id"]
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    cursor.execute("SELECT username, email, created_at FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()

    if not user:
        return redirect(url_for("logout"))

    return render_template("profile.html",
                           username=user[0],
                           email=user[1],
                           created_at=user[2])


@app.route("/favorite/<title>", methods=["POST"])
@login_required
def add_favorite(title):
    user_id = session["user_id"]
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT OR IGNORE INTO favorites (user_id, movie_title) VALUES (?, ?)",
                       (user_id, title))
        conn.commit()
        return jsonify({"success": True, "message": "Added to favorites!"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})
    finally:
        conn.close()


@app.route("/favorite/<title>", methods=["DELETE"])
@login_required
def remove_favorite(title):
    user_id = session["user_id"]
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM favorites WHERE user_id = ? AND movie_title = ?",
                   (user_id, title))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Removed from favorites!"})


@app.route("/history/<title>", methods=["POST"])
@login_required
def add_history(title):
    user_id = session["user_id"]
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history (user_id, movie_title) VALUES (?, ?)",
                   (user_id, title))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# ============= CHATBOT =============

@app.route("/chat", methods=["POST"])
def chatbot():
    data = request.get_json()
    message = data.get("message", "")
    result = chat(message)
    return jsonify(result)


# ============= SEARCH =============

@app.route("/search")
def search():
    query = request.args.get("query", "")
    result = search_movies(query)
    return jsonify(result)


# ============= RECOMMENDATION PAGE =============

@app.route("/recommendation", methods=["GET", "POST"])
def recommendation():
    recommendations = []
    selected_movie = ""

    if request.method == "POST":
        selected_movie = request.form.get("movie", "")
        recommendations = recommend(selected_movie)

    movie_titles = movies["title"].tolist()
    return render_template(
        "recommendation.html",
        movies=movie_titles,
        recommendations=recommendations,
        selected_movie=selected_movie
    )


@app.route("/recommend/<movie>")
def recommend_movie(movie):
    return jsonify(recommend(movie))


# ============= GENRES =============

@app.route("/genres")
def genres_api():
    all_genres = get_all_genres()
    return jsonify(all_genres)


@app.route("/genre/<genre_name>")
def genre_page(genre_name):
    genre_movies = recommend_by_genre(genre_name, 20)
    return render_template("genre.html", genre=genre_name, movies=genre_movies)


@app.route("/api/genre/<genre_name>")
def genre_api(genre_name):
    return jsonify(recommend_by_genre(genre_name, 20))


# ============= MOVIE DETAILS =============

@app.route("/movie/<title>")
def movie_page(title):
    movie = movies[movies["title"].str.lower() == title.lower()]

    if movie.empty:
        # Try partial match
        movie = movies[movies["title"].str.contains(title, case=False, na=False)]
        if movie.empty:
            return render_template("404.html", title=title), 404
        movie = movie.iloc[0]
    else:
        movie = movie.iloc[0]

    movie_dict = {
        "title": movie["title"],
        "genre": movie["genre"],
        "rating": movie["rating"],
        "overview": movie["overview"],
        "poster": get_poster_url(movie["title"]),
        "backdrop": get_backdrop_url(movie["title"])
    }

    # Record history if logged in
    if "user_id" in session:
        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO history (user_id, movie_title) VALUES (?, ?)",
                       (session["user_id"], movie["title"]))
        conn.commit()
        conn.close()

    recommendations = recommend(movie["title"])

    return render_template(
        "movie.html",
        movie=movie_dict,
        recommendations=recommendations
    )


# ============= INIT =============

if __name__ == "__main__":
    init_db()
    app.run(debug=True)

