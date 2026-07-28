import pandas as pd
import numpy as np
import ast
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import pickle
import os

print("Downloading TMDB 5000 Movies Dataset from HuggingFace...")
from datasets import load_dataset
ds = load_dataset('AiresPucrs/tmdb-5000-movies', split='train')
movies = ds.to_pandas()

print("Processing data...")
# Keep relevant columns
if 'movie_id' not in movies.columns and 'id' in movies.columns:
    movies.rename(columns={'id': 'movie_id'}, inplace=True)
elif 'id' not in movies.columns and 'movie_id' in movies.columns:
    pass

movies = movies[['movie_id', 'title', 'overview', 'genres', 'keywords', 'cast', 'crew', 'vote_average']]

def convert(text):
    L = []
    try:
        for i in ast.literal_eval(text):
            L.append(i['name'])
        return L
    except:
        return []

def convert3(text):
    L = []
    counter = 0
    try:
        for i in ast.literal_eval(text):
            if counter < 3:
                L.append(i['name'])
                counter+=1
            else:
                break
        return L
    except:
        return []

def fetch_director(text):
    L = []
    try:
        for i in ast.literal_eval(text):
            if i['job'] == 'Director':
                L.append(i['name'])
                break
        return L
    except:
        return []

movies['genres'] = movies['genres'].apply(convert)
movies['keywords'] = movies['keywords'].apply(convert)
movies['cast'] = movies['cast'].apply(convert3)
movies['crew'] = movies['crew'].apply(fetch_director)

movies['overview'] = movies['overview'].apply(lambda x: x.split() if isinstance(x, str) else [])

# Remove spaces to make unique tags
movies['genres'] = movies['genres'].apply(lambda x: [i.replace(" ", "") for i in x])
movies['keywords'] = movies['keywords'].apply(lambda x: [i.replace(" ", "") for i in x])
movies['cast'] = movies['cast'].apply(lambda x: [i.replace(" ", "") for i in x])
movies['crew'] = movies['crew'].apply(lambda x: [i.replace(" ", "") for i in x])

movies['tags'] = movies['overview'] + movies['genres'] + movies['keywords'] + movies['cast'] + movies['crew']

new_df = movies[['movie_id', 'title', 'tags', 'vote_average', 'overview', 'genres']]
new_df['tags'] = new_df['tags'].apply(lambda x: " ".join(x))
new_df['tags'] = new_df['tags'].apply(lambda x: x.lower())
new_df['overview'] = new_df['overview'].apply(lambda x: " ".join(x))
new_df['genres'] = new_df['genres'].apply(lambda x: ", ".join(x))

new_df.rename(columns={'movie_id': 'id', 'vote_average': 'rating', 'genres': 'genre'}, inplace=True)

print("Generating similarity matrix...")
cv = CountVectorizer(max_features=5000, stop_words='english')
vectors = cv.fit_transform(new_df['tags']).toarray()

similarity = cosine_similarity(vectors)

print("Saving models...")
os.makedirs("dataset", exist_ok=True)

# Keep the required columns for the UI
final_df = new_df[['id', 'title', 'genre', 'overview', 'rating']]
final_df.to_csv("dataset/movie.csv", index=False)

with open('dataset/similarity.pkl', 'wb') as f:
    pickle.dump(similarity, f)

print("Done! Dataset and similarity model generated successfully.")