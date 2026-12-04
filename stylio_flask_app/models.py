import json
import sqlite3

from flask_login import UserMixin
from sklearn.model_selection import train_test_split
from db import get_db
from datetime import date
import nltk
nltk.download('punkt_tab')
nltk.download('averaged_perceptron_tagger_eng')
import textstat
import pandas as pd
from transformers import pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import MinMaxScaler
import joblib


class User(UserMixin):
    def __init__(self, user_id, email, password_hash):
        self.id = user_id
        self.email = email
        self.password_hash = password_hash

    def get_byid(user_id):
        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,)
            ).fetchone()
        if user is None: return None

        return User(user_id=user['user_id'], email=user['email'], password_hash=user['password_hash'])

    def get_byemail(email):
        with get_db() as conn:
                user = conn.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,)
                ).fetchone()
        if user is None: return None
        return User(user_id=user['user_id'], email=user['email'], password_hash=user['password_hash'])

class WritingProfile:
    def __init__(self, profile_id, user_id, name, job_id, adapter_path, base_model, status, created_at):
        self.profile_id = profile_id
        self.user_id = user_id
        self.name = name
        self.job_id = job_id
        self.adapter_path = adapter_path
        self.base_model = base_model
        self.status = status
        self.created_at = created_at


    def get_forDashboard(uid):
        conn = get_db()
        profiles= conn.execute("SELECT profile_id, user_id, name, status, created_at FROM writing_profiles WHERE user_id = ?", (uid, )).fetchall()

        return [WritingProfile(profile_id=p[0], user_id=p[1], name=p[2], job_id=None, adapter_path=None, base_model=None, status=p[3], created_at=p[4],) for p in profiles]

    def get_status(uid, profileID):
        with get_db() as conn:
            status = conn.execute("SELECT status FROM writing_profiles WHERE user_id = ? AND profile_id = ?", (uid, profileID, )).fetchone()

        return status[0] if status else None

    def get_profileName(uid, profileID):
        with get_db() as conn:
            profileName = conn.execute("SELECT name FROM writing_profiles WHERE user_id = ? AND profile_id = ?", (uid, profileID, )).fetchone()

        return profileName[0] if profileName else None

class Generated:
    def __init__(self, generation_id, user_id, profile_id, prompt, generated_path, status, created_at, evaluation_result):
        self.generation_id = generation_id
        self.user_id = user_id        
        self.profile_id = profile_id
        self.prompt = prompt
        self.generated_path = generated_path
        self.status = status
        self.created_at = created_at
        self.evaluation_result = evaluation_result

    def get_forDashboard(uid):
        conn = get_db()
        items = conn.execute("SELECT generation_id, user_id, profile_id, prompt, status, created_at, evaluation_result FROM generated WHERE user_id = ?", (uid, )).fetchall()

        return [Generated(generation_id=g[0], user_id=g[1], profile_id=g[2], prompt=g[3], generated_path=None, status=g[4], created_at=g[5], evaluation_result=g[6]) for g in items]

    def get_byID(genID, uid):
        conn = get_db()
        row = conn.execute("SELECT generation_id, user_id, profile_id, prompt, generated, status, created_at, evaluation_result FROM generated WHERE generation_id = ? AND user_id = ?", (genID, uid, )).fetchone()
        if not row: return None

        return Generated(row['generation_id'], row['user_id'], row['profile_id'], row['prompt'], row['generated'], row['status'], row['created_at'], row['evaluation_result'])
        
    def get_generatedText(self):
        if self.generated_path is None:
            return None
        
        with open(self.generated_path, 'r', encoding="utf-8") as f:
            return f.read()

    def get_status(uid, genID):
        with get_db() as conn:
            status = conn.execute("SELECT status FROM generated WHERE user_id = ? AND generation_id = ?", (uid, genID, )).fetchone()

        return status[0] if status else None
        



class Evaluator:
    stopWordsSet = None
    functionWordsSet = None

    @classmethod
    def shared_resources(cls):
        try:
            if cls.stopWordsSet is None:
                with open("eval_resources/StopWords_Generic.txt", "r",encoding="utf-8") as file:
                    Evaluator.stopWordsSet = set(w.lower() for w in file.read().split())
        except Exception as e:
            print(e)
            cls.stopWordsSet = set()

        try:
            if cls.functionWordsSet is None:
                with open('eval_resources/functionWords.txt', "r", encoding="utf-8") as file:
                    cls.functionWordsSet = set(file.read().lower().split())
        except Exception as e:
            print(e)
            cls.functionWordsSet = set()



    def __init__(self, random_state=42):
        self.random_state = random_state
        self.shared_resources()
        self.sentiment_classifier =  pipeline("sentiment-analysis", model="textattack/bert-base-uncased-SST-2")
        self.sentiment_classifier.model.config.id2label # {0: Negative, 1: Positive}
        self.scaler = StandardScaler()
        self.minMaxScaler = MinMaxScaler()


    # extracts features and converts text to feature dataframe
    def to_df(self, data):
        
        features = []
        for sample in data:
            text = sample["completion"]
            f = self.extract_features(text)
            if f:
                features.append(f.values())
                names = f.keys()

        if not features:
            raise ValueError("No valid features extracted")

        return pd.DataFrame(features, columns=names)


    # evaluates the similarity between user samples and the generated text, and saves the result in the generated table
    def evaluate(self, generated_text, profile_id, generated_id, db_path=None):
        # load fitted model
        loaded = joblib.load(f"evaluation_results/gmm_{profile_id}")
        self.gmm = loaded["gmm"]
        threshold = loaded["threshold"]
        scaler = loaded["scaler"]
        pca_scaler = loaded["pca"]
        mm_scaler = loaded["minmax"]

        if not hasattr(self, "gmm") or self.gmm is None:
            raise RuntimeError("Evaluator model has not been fitted.")

        gen_features = self.extract_features(generated_text)
        generated_df = pd.DataFrame([gen_features], columns=loaded["df_columns"])

        # cosine similarity
        generated_scaled_mm = mm_scaler.transform(generated_df)

        similarities = cosine_similarity(loaded["mm_scaled"], generated_scaled_mm)
        cosine_score = similarities.mean()

        # gmm
        X_generated_scaled = scaler.transform(generated_df)
        X_generated_pca = pca_scaler.transform(X_generated_scaled)

        probability = self.gmm.predict_proba(X_generated_pca)
        label = self.gmm.predict(X_generated_pca)
        log_likelihood_score = self.gmm.score_samples(X_generated_pca)

        result = {
                "cosine_similarity" : float(cosine_score), 
                "log_likelihood_score" : float(log_likelihood_score[0]), 
                "below_threshold" : bool(log_likelihood_score[0] < threshold),  # True -> outlier, False -> generated text belongs to the user's distribution
                "cluster label" : int(label[0]),
                "cluster_probabilities" : probability[0].tolist(),
            }
        

        # Save evaluation result
        conn = sqlite3.connect(db_path, timeout=30) if db_path else get_db()

        try:
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE generated
                SET evaluation_result = ?
                WHERE generation_id = ?
            """, (json.dumps(result), generated_id))

            if cursor.rowcount == 0:
                raise ValueError(f"Generation {generated_id} not found")

            conn.commit()

        except sqlite3.Error as e:
            print(f"Database error: {e}")
            raise

        finally:
            conn.close()


        return result

    

    def fit_profile(self, feature_df, profile_id, covariance_type="tied", db_path=None):
        if feature_df is None or len(feature_df) < 2:
            raise ValueError("Insufficient data.")

        # split training set into training and validate
        train, validate = train_test_split(feature_df, test_size=0.2, random_state=42, shuffle=True)

        X_train_scaled = self.scaler.fit_transform(train)
        X_validate_scaled = self.scaler.fit_transform(validate)

        self.pca = PCA(n_components=0.95)

        X_train = self.pca.fit_transform(X_train_scaled) # with PCA 
        X_validate = self.pca.transform(X_validate_scaled)

        # determine n_components
        bic = np.inf # smaller bic the better
        if (len(X_train) >= 2):
            for c in range(2, len(X_train) + 1):
                gmm = GaussianMixture(n_components=c, covariance_type=covariance_type, random_state=self.random_state, reg_covar=1e-5)
                gmm.fit(X_train)
                bic_temp = gmm.bic(X_train)
                if bic > bic_temp:
                    bic = bic_temp
                    self.n_components = c
        else:
            self.n_components = 1
            print("Provide more samples")

        
        gmm = GaussianMixture(n_components=self.n_components, covariance_type=covariance_type, random_state=self.random_state, reg_covar=1e-5)
        gmm.fit(X_train)

        # determine the threshold using validate set
        score = gmm.score_samples(X_validate)
        threshold = np.percentile(score, 5)

        # fit for cosine similarity
        mmScaler = self.minMaxScaler.fit(feature_df)
        mmScaled = mmScaler.transform(feature_df)

        # save the fitted model 
        filepath = f"evaluation_results/gmm_{profile_id}"
        joblib.dump(
            {
                "gmm":gmm,
                "threshold" : threshold,
                "scaler" : self.scaler,
                "pca" : self.pca,
                "minmax" : mmScaler,
                "mm_scaled" : mmScaled,
                "df_columns" : feature_df.columns.tolist(),
            }, filepath)

        
        # Save evaluation result
        conn = sqlite3.connect(db_path, timeout=30) if db_path else get_db()

        try:
            cursor = conn.cursor()

            cursor.execute("""
                UPDATE writing_profiles
                SET evaluation = ?
                WHERE profile_id = ?
            """, (f"gmm_{profile_id}", profile_id))

            conn.commit()

            if cursor.rowcount == 0:
                raise ValueError(f"Profile {profile_id} not found")

        except sqlite3.Error as e:
            print(f"Database error: {e}")
            raise

        finally:
            conn.close()

        return filepath
        


    # helper methods used in extract_features()
    
    def sentence_count(sentences):
        return len(nltk.sent_tokenize(sentences))

    #per sentence
    def word_count_perSentence(sentences):
        sentenceList = nltk.sent_tokenize(sentences)
        temp = [len(s.split()) for s in sentenceList]
        return temp

    def avg_sentence_length(self, sentences):
        wordCountsList = self.word_count_perSentence(sentences)
        return np.mean(wordCountsList) if wordCountsList else 0


    def type_token_ratio(self, sentences):
        wordsList = [word.lower() for word in nltk.word_tokenize(sentences)]
        if not wordsList: return 0
        unique = set(wordsList)
        return len(unique) / len(wordsList)


    def stddev_sentence_length(self, sentences):
        sentenceList = nltk.sent_tokenize(sentences)
        temp = [len(s.split()) for s in sentenceList]
        return np.std(temp)

    def stop_words_ratio(self, sentences):
        wordsList = [word.lower() for word in nltk.word_tokenize(sentences)]
        count = sum(1 for word in wordsList if word in Evaluator.stopWordsSet)
        return count / len(wordsList)

    def function_words_ratio(self, text):
        wordsList = nltk.word_tokenize(text)
        count = sum(1 for w in wordsList if w.lower() in Evaluator.functionWordsSet)
        return count / len(wordsList)

    #average number of unique POS tags in a sentence
    def avg_pos(self, sentences):
        sent = nltk.sent_tokenize(sentences)

        count = []
        for s in sent:
            words = nltk.word_tokenize(s)
            words =  [w for w in words if w.isalnum()]
            tagged = nltk.pos_tag(words)
            count.append(len(set([tag for _,tag in tagged])))

        return np.mean(count) 


    def pos_features(self, text):
        words = nltk.word_tokenize(text)
        words =  [w for w in words if w.isalnum()]
        length = len(words)
        tagged = nltk.pos_tag(words)

        freqdict = nltk.FreqDist(tag for (word, tag) in tagged)
        groups = {
                "noun": {'NN', 'NNS', 'NNP', 'NNPS'},
                "adjective": {'JJ', 'JJR', 'JJS'},
                "preposition": {"IN"},
                "article": {'PDT', 'DT', 'WDT'},
                "pronoun": {'PRP', 'PRP$', 'WP', 'WP$'},
                "adverb": {'RB', 'RBR', 'RBS', 'WRB'},
                "verb": {'VB', 'VBD', 'VBG', 'VBN', 'VBP', 'VBZ'},
                "interj": {"UH"},
                "conjunction": {'CC'},
                "modal": {'MD'},
            }

        features = {}

        for name, tag in groups.items():
            temp = [freqdict.get(t, 0) for t in tag]
            features[f"{name}_ratio"] = sum(temp) / length  

        formal = (features["noun_ratio"] + features["adjective_ratio"] + features["preposition_ratio"] + features["article_ratio"])
        informal = (features["pronoun_ratio"] + features["verb_ratio"] + features["adverb_ratio"] + features["interj_ratio"] + features["modal_ratio"])

        features["formality_score"] = ((formal-informal)*100+100)/2

        return features 

    def sentiment_score(self,text):
        split = nltk.sent_tokenize(text)
        result = self.sentiment_classifier(split)
        total = sum(r['score'] if r['label'] == 'LABEL_1' else -r['score'] for r in result)
            
        return total / len(split) if split else 0


    # extracts features from a text string
    def extract_features(self, text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing or empty input")

        sentenceCount = len(nltk.sent_tokenize(text))
        words = [w.lower() for w in nltk.word_tokenize(text) if w.isalpha()]
        wordCount = len(words)

        features = {
            "avg_word_length" : np.mean([len(w) for w in words]),
            "avg_sentence_length" : wordCount/sentenceCount,
            "stddev_sentence_length" : self.stddev_sentence_length(text),
            "type_token_ratio" : self.type_token_ratio(text),
            "stop_words_ratio" : self.stop_words_ratio(text),
            "function_words_ratio" : self.function_words_ratio(text),
            "avg_postags_per_sentence" : self.avg_pos(text),
            "questionmark_ratio" : text.count("?") / wordCount * 1000,
            "exclamationmark_ratio" : text.count("!") / wordCount * 1000,
            "comma_ratio" : text.count(",") / wordCount * 1000,
            "semicolon_ratio" : text.count(";") / wordCount * 1000,
            "colon_ratio" : text.count(":") / wordCount * 1000,
            "emdash_ratio" : text.count("—") / wordCount * 1000,
            "sentiment_score" : self.sentiment_score(text),
            "flesch_reading_ease" : textstat.flesch_reading_ease(text),
        }

        features.update(self.pos_features(text))
        
        return features

