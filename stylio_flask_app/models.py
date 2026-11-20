from flask_login import UserMixin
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
import torch
from torch import nn
from sklearn.preprocessing import MinMaxScaler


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
        self.id = profile_id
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


class Generated:
    def __init__(self, generation_id, user_id, profile_id, prompt, generated_path, status, created_at):
        self.generation_id = generation_id
        self.profile_id = profile_id
        self.id = generation_id
        self.user_id = user_id
        self.writingProfile_id = profile_id
        self.prompt = prompt
        self.generated_path = generated_path
        self.status = status
        self.created_at = created_at

    def get_forDashboard(uid):
        conn = get_db()
        items = conn.execute("SELECT generation_id, user_id, profile_id, prompt, status, created_at FROM generated WHERE user_id = ?", (uid, )).fetchall()

        return [Generated(generation_id=g[0], user_id=g[1], profile_id=g[2], prompt=g[3], generated_path=None, status=g[4], created_at=g[5],) for g in items]

    def get_byID(genID, uid):
        conn = get_db()
        row = conn.execute("SELECT generation_id, user_id, profile_id, prompt, generated, status, created_at FROM generated WHERE generation_id = ? AND user_id = ?", (genID, uid, )).fetchone()
        if not row: return None

        return Generated(row['generation_id'], row['user_id'], row['profile_id'], row['prompt'], row['generated'], row['status'], row['created_at'])
        

    def get_generatedText(self):
        if self.generated_path is None:
            return None
        try:
            with open(self.generated_path, 'r', encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return "Generated file not found"




class Evaluator:
    stopWordsSet = None
    functionWordsSet = None

    @classmethod
    def shared_resources():
        try:
            if Evaluator.stopWordsSet is None:
                with open("eval_resources/StopWords_Generic.txt", "r",encoding="utf-8") as file:
                    Evaluator.stopWordsSet = set(w.lower() for w in file.read().split())
        except Exception as e:
            print(e)
            Evaluator.stopWordsSet = set()

        try:
            if Evaluator.functionWordsSet is None:
                with open('eval_resources/functionWords.txt', "r", encoding="utf-8") as file:
                    Evaluator.functionWordsSet = set(file.read().lower().split())
        except Exception as e:
            print(e)
            Evaluator.functionWordsSet = set()



    def __init__(self, n_components, random_state=42):
        self.n_components = n_components
        self.random_state = random_state
        self.shared_resources()
        self.scaler = StandardScaler()
        self.minMaxScaler = MinMaxScaler()
        self.sentiment_classifier =  pipeline("sentiment-analysis", model="textattack/bert-base-uncased-SST-2")
        self.sentiment_classifier.model.config.id2label # {0: Negative, 1: Positive}


    # extracts features and converts text to feature dataframe
    def to_df(self, data):
        
        features = []
        for text in data["completion"]:
            f = self.extract_features(text)
            if f:
                features.append(f.values())
                names = f.keys()

        if not features:
            raise ValueError("No valid features extracted")

        return pd.DataFrame(features, columns=names)

    def evaluate(self, generated_text):
        if not hasattr(self, "gmm") or self.gmm is None:
            raise RuntimeError("Evaluator model has not been fitted.")
        
        gen_features = self.extract_features(generated_text)
        generated_df = pd.DataFrame(gen_features.values(), columns=gen_features.keys())

        # cosine similarity
        X_scaled_mm = self.minMaxScaler.transform(self.df)
        generated_scaled_mm = self.minMaxScaler.transform(generated_df)

        c = torch.tensor(X_scaled_mm.mean(axis=0), dtype=torch.float32)
        generated_tensor = torch.tensor(generated_scaled_mm, dtype=torch.float32)

        cosine_score = nn.functional.cosine_similarity(c.unsqueeze(0), generated_tensor)


        # gmm
        X_generated_scaled = self.scaler.transform(generated_df)
        X_generated_pca = self.pca.transform(X_generated_scaled)

        probability = self.gmm.predict_proba(X_generated_pca)
        label = self.gmm.predict(X_generated_pca)
        log_likelihood_score = self.gmm.score_samples(X_generated_pca)

        return {
                "cosine_similarity" : cosine_score, 
                "log_likelihood_score" : log_likelihood_score, 
                "below_threshold" : log_likelihood_score < self.threshold5,  # True -> outlier, False -> generated text belongs to the user's distribution
                "cluster label" : label,
                "cluster_probabilities" : probability,
               
            }


    def fit_profile(self, feature_df, covariance_type="tied"):
        if feature_df is None or len(feature_df) < 2:
            raise ValueError("Insufficient data.")

        self.df = feature_df
        self.covariance_type = covariance_type

        self.X_scaled = self.scaler.fit_transform(self.df)

        self.pca = PCA(n_components=2)

        X = self.pca.fit_transform(self.X_scaled) # with PCA 
        # X = self.X_scaled  # without PCA

        # determine n_components
        bic = np.inf # smaller bic the better
        if (len(X) >= 2):
            for c in range(2, len(X) + 1):
                gmm = GaussianMixture(n_components=c, covariance_type=self.covariance_type, random_state=self.random_state, reg_covar=1e-5)
                gmm.fit(X)
                bic_temp = gmm.bic(X)
                if bic > bic_temp:
                    bic = bic_temp
                    self.n_components = c
        else:
            self.n_components = 1
            print("Provide more samples")

        
        self.gmm = GaussianMixture(n_components=self.n_components, covariance_type=self.covariance_type, random_state=self.random_state, reg_covar=1e-5)
        self.gmm.fit(X)

        self.scores = self.gmm.score_samples(X)
        self.threshold5 = np.percentile(self.scores, 5)

        # fit for cosine similarity
        self.minMaxScaler.fit(self.df)

        return self


    # helper methods 
    
    def sentence_count(sentences):
        return len(nltk.sent_tokenize(sentences))

    #per sentence
    def word_count_perSentence(sentences):
        sentenceList = nltk.sent_tokenize(sentences)
        temp = [len(s.split()) for s in sentenceList]
        return temp

    def avg_sentence_length(self, sentences):
        wordCountsList = self.word_count_perSentence(sentences)
        return np.mean(wordCountsList) if not wordCountsList else 0


    def type_token_ratio(sentences):
        wordsList = [word.lower() for word in nltk.word_tokenize(sentences)]
        if not wordsList: return 0
        unique = set(wordsList)
        return len(unique) / len(wordsList)


    def stddev_sentence_length(sentences):
        sentenceList = nltk.sent_tokenize(sentences)
        temp = [len(s.split()) for s in sentenceList]
        return np.std(temp)

    def stop_words_ratio(sentences):
        wordsList = [word.lower() for word in nltk.word_tokenize(sentences)]
        count = sum(1 for word in wordsList if word in Evaluator.stopWordsSet)
        return count / len(wordsList)

    def function_words_ratio(text):
        wordsList = nltk.word_tokenize(text)
        count = sum(1 for w in wordsList if w.lower() in Evaluator.functionWordsSet)
        return count / len(wordsList)

    #average number of unique POS tags in a sentence
    def avg_pos(sentences):
        sent = nltk.sent_tokenize(sentences)

        count = []
        for s in sent:
            words = nltk.word_tokenize(s)
            words =  [w for w in words if w.isalnum()]
            tagged = nltk.pos_tag(words)
            count.append(len(set([tag for _,tag in tagged])))

        return np.mean(count) 


    def pos_features(text):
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


    # def avg_words_per_paragraph(str):
    #     paragraphs = [p.strip() for p in str.split('\n')]
    #     if not paragraphs: return
    #     wordCount = [len(p.split()) for p in paragraphs]
    #     return sum(wordCount) / len(paragraphs)

    def sentiment_score(self,text):
        split = nltk.sent_tokenize(text)
        result = self.sentiment_classifier(split)
        total = sum(r['score'] if r['label'] == 'LABEL_1' else -r['score'] for r in result)
            
        return total / len(split) if split else 0


    # extracts features from a text string
    def extract_features(self, text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing or empty input")

        wordCount = len(text.split())
        charCount = len(text)
        sentenceCount = len(nltk.sent_tokenize(text))

        features = {
            "avg_word_length" : charCount/wordCount,
            "avg_sentence_length" : wordCount/sentenceCount,
            # "avg_words_per_paragraph" : self.avg_words_per_paragraph(text),
            "stddev_sentence_length" : self.stddev_sentence_length(text),
            "type_token_ratio" : self.type_token_ratio(text),
            "stop_words_ratio" : self.stop_words_ratio(text),
            "function_words_ratio" : self.function_words_ratio(text),
            "avg_postags_per_sentence" : self.avg_pos(text),
            "questionmark_count" : text.count("?"),
            "exclamationmark_count" : text.count("!"),
            "comma_count" : text.count(","),
            "semicolon_count" : text.count(";"),
            "colon_count" : text.count(":"),
            "emdash_count" : text.count("—"),
            "sentiment_score" : self.sentiment_score(text),
            "flesch_reading_ease" : textstat.flesch_reading_ease(text),
        }

        features.update(self.pos_features(text))

        return features

