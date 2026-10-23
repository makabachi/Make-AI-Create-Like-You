import nltk
nltk.download('punkt_tab')
nltk.download('averaged_perceptron_tagger_eng')
import textstat
import pandas as pd
from transformers import pipeline
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture
import numpy as np
import matplotlib.colors as colors


def sentence_count(sentences):
    return len(nltk.sent_tokenize(sentences))

#per sentence
def word_count_perSentence(sentences):
    sentenceList = nltk.sent_tokenize(sentences)
    temp = [len(s.split()) for s in sentenceList]
    return temp

def avg_sentence_length(sentences):
    wordCountsList = word_count_perSentence(sentences)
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


with open("clusteringData/StopWords_Generic.txt", "r",encoding="utf-8") as file:
        stopWordsSet = set(w.lower() for w in file.read().split())
def stop_words_ratio(sentences):
    wordsList = [word.lower() for word in nltk.word_tokenize(sentences)]
    count = sum(1 for word in wordsList if word in stopWordsSet)
    return count / len(wordsList)


with open('clusteringData/functionWords.txt', "r", encoding="utf-8") as file:
    functionWordsSet = set(file.read().lower().split())
def function_words_ratio(text):
    wordsList = nltk.word_tokenize(text)
    count = sum(1 for w in wordsList if w.lower() in functionWordsSet)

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



def avg_words_per_paragraph(str):
    paragraphs = [p.strip() for p in str.split('\n')]
    if not paragraphs: return
    wordCount = [len(p.split()) for p in paragraphs]
    return sum(wordCount) / len(paragraphs)


#sentiment analysis
classifier = pipeline("sentiment-analysis", model="textattack/bert-base-uncased-SST-2")
classifier.model.config.id2label # {0: Negative, 1: Positive}

def sentiment_score(text):
    split = nltk.sent_tokenize(text)
    result = classifier(split)
    total = sum(r['score'] if r['label'] == 'LABEL_1' else -r['score'] for r in result)
        
    return total / len(split) if split else 0


def extract_features(text):
    if not isinstance(text, str) or not text.strip():
        return

    wordCount = len(text.split())
    charCount = len(text)
    sentenceCount = len(nltk.sent_tokenize(text))

    features = {
        # "total_word_count" : wordCount,
        # "total_character_count: charCount",
        # "total_sentence_count : sentenceCount", 
        "avg_word_length" : charCount/wordCount,
        "avg_sentence_length" : wordCount/sentenceCount,
        "avg_words_per_paragraph" : avg_words_per_paragraph(text),
        "stddev_sentence_length" : stddev_sentence_length(text),
        "type_token_ratio" : type_token_ratio(text),
        "stop_words_ratio" : stop_words_ratio(text),
        "function_words_ratio" : function_words_ratio(text),
        "avg_postags_per_sentence" : avg_pos(text),
        "questionmark_count" : text.count("?"),
        "exclamationmark_count" : text.count("!"),
        "comma_count" : text.count(","),
        "semicolon_count" : text.count(";"),
        "colon_count" : text.count(":"),
        "emdash_count" : text.count("-"),
        "sentiment_score" : sentiment_score(text),
        "flesch_reading_ease" : textstat.flesch_reading_ease(text),
    }

    features.update(pos_features(text))

    return features


def to_df(data):
    features = []
    for text in data["completion"]:
        f = extract_features(text)
        features.append(f.values())
        names = f.keys()

    return pd.DataFrame(features, columns=names)



# def plotResult(labels, X):
#     markers = ['o', 's', '^']
#     categories = ['user', 'AI(same)', 'AI(different)']

#     plt.figure(figsize=(6, 4))

#     for i, tar in enumerate(np.unique(y)):
#         mask = (y==tar)
#         plt.scatter(X[mask,0],X[mask, 1], c=labels[mask], marker=markers[i], vmin=labels.min(), vmax=labels.max() ,s=50, cmap="tab10", alpha=0.6, label=categories[i])

#     plt.legend()

def plotCenter(centers):
    plt.scatter(centers[:, 0], centers[:, 1], c='red', marker='x')
    for idx, centers in enumerate(centers):
        plt.text(
            centers[0]+0.1, centers[1]+0.1, 
            idx,
            fontsize=10, 
            color='black',
        )



# Gaussian Mixture Model
class gmmEvaluator:
    def __init__(self, n_components=2, random_state=42):
        self.n_components = n_components
        self.random_state = random_state

    def fit(self, samples, covariance_type):
        self.df = to_df(samples)
        self.covariance_type = covariance_type

        self.scaler = StandardScaler().fit(self.df)
        self.X_scaled = self.scaler.transform(self.df)

        self.pca = PCA(n_components=2).fit(self.X_scaled)
        
        X = self.pca.transform(self.X_scaled) # with PCA 
        # X = self.X_scaled  # without PCA

        # determining n_components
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

        # 2D for plotting purpose
        self.reference_2D_pca = PCA(n_components=2).fit(self.X_scaled)
        self.reference_2D = self.reference_2D_pca.transform(self.X_scaled)

        return self

    def evaluate(self, testSamples):
        features = to_df(testSamples)
        X_scaled = self.scaler.transform(features)

        X = self.pca.transform(X_scaled) # with PCA
        # X = X_scaled  # without PCA

        probability = self.gmm.predict_proba(X)
        label = self.gmm.predict(X)
        log_likelihood_score = self.gmm.score_samples(X)

        reference_2D = self.reference_2D_pca.transform(X_scaled)

        return {
            "cluster_probabilities" : probability,
            "label" : label,
            "log_likelihood_score" : log_likelihood_score,
            "below_threshold" : log_likelihood_score < self.threshold5, 
            "coordinates" : X,
            "2Dcoordinates": reference_2D
        }


def plotResult_gmm(evaluator, same_results):
    user = evaluator.reference_2D
    same = same_results['2Dcoordinates']

    # userLabels = evaluator.gmm.predict(evaluator.X_scaled) # without PCA
    userLabels = evaluator.gmm.predict(evaluator.pca.transform(evaluator.X_scaled))

    # colors
    n = evaluator.n_components
    norm=colors.Normalize(vmin=-0.5, vmax=n-0.5)

    plt.scatter(user[:,0], user[:,1], c=userLabels, cmap="tab10", marker="o", label="user samples", norm=norm)
    plt.scatter(same[:,0], same[:,1], c=same_results['label'], cmap="tab10", marker="^", label="generated", norm=norm, s=80)

    plotCenter(evaluator.gmm.means_)

    plt.title(f"GMM (n_components: {evaluator.n_components})")
    plt.legend()
    plt.show()


def printResult(evaluator, result):
    print("covariance type: ", evaluator.gmm.covariance_type)
    print("PCA dimensions: ", evaluator.pca.n_components_)
    print("user samples: ", evaluator.X_scaled.shape)
    print("user samples score range: ", evaluator.scores.min(), ", ", evaluator.scores.max())
    print("score percentiles: ", np.percentile(evaluator.scores, 5))

    print("\n Test Samples")
    
    for r in result:
        print("log likelihood: ", r["log_likelihood_score"])
        print("below thereshold: ", r["below_threshold"])
        print("group: ", r['label']) 
        print('\n')

