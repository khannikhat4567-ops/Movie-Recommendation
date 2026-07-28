import pandas as pd
import pickle

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

movies = pd.read_csv("dataset/movie.csv")

# Fill missing values safely
for column in ["title", "genre", "overview"]:
    if column not in movies.columns:
        movies[column] = ""
    movies[column] = movies[column].fillna("")

# Combine text features
movies["tags"] = (
    movies["genre"] + " " + movies["overview"]
)

vectorizer = TfidfVectorizer(stop_words="english")

matrix = vectorizer.fit_transform(movies["tags"])

similarity = cosine_similarity(matrix)

pickle.dump(similarity, open("dataset/similarity.pkl", "wb"))

print("Similarity matrix created successfully!")