# train_model.py
"""
Train the Gender Classifier Model using NLTK names corpus
Run this once before starting the app: python train_model.py
"""
import nltk
import random
import os
import joblib
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

print("=" * 50)
print("  Training Gender Classifier Model")
print("=" * 50)

# Download NLTK names corpus
print("\n[1/5] Downloading NLTK data...")
nltk.download('names', quiet=True)
from nltk.corpus import names

# Build dataset
print("[2/5] Building dataset...")
male_names   = [(name, 1) for name in names.words('male.txt')]
female_names = [(name, 0) for name in names.words('female.txt')]
all_names = male_names + female_names
random.shuffle(all_names)

df = pd.DataFrame(all_names, columns=['name', 'gender'])
df['name_lower'] = df['name'].str.lower()
print(f"      Total names: {len(df)} ({len(male_names)} male, {len(female_names)} female)")

# Train/test split
print("[3/5] Splitting data...")
X = df['name_lower']
y = df['gender']
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Vectorize (character n-grams)
print("[4/5] Vectorizing and training...")
cv = CountVectorizer(analyzer='char_wb', ngram_range=(2, 3))
X_train_cv = cv.fit_transform(X_train)
X_test_cv  = cv.transform(X_test)

# Train model
clf = MultinomialNB()
clf.fit(X_train_cv, y_train)

# Evaluate
y_pred = clf.predict(X_test_cv)
acc = accuracy_score(y_test, y_pred)
print(f"\n      Model Accuracy: {acc:.4f} ({acc*100:.2f}%)")
print(classification_report(y_test, y_pred, target_names=['Female', 'Male']))

# Save models
print("[5/5] Saving models...")
os.makedirs('models', exist_ok=True)
joblib.dump(cv,  'models/gender_vectorizer.pkl')
joblib.dump(clf, 'models/naivebayesgendermodel.pkl')

print("\n✓ Models saved to models/ directory!")
print("  - models/gender_vectorizer.pkl")
print("  - models/naivebayesgendermodel.pkl")
print("\n✓ Ready! Run: streamlit run app.py")
print("=" * 50)
