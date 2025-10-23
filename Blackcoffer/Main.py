import urllib.request
from bs4 import BeautifulSoup
import pandas as pd
from pprint import pprint
import nltk
from nltk import pos_tag, word_tokenize
from nltk.corpus import stopwords
from textblob import TextBlob

def Web_Text_Extraction(file):
    Input_List = []
    title_list = []

    Input = pd.read_excel(file)
    counter = 0  # debug

    section_headings = ["The Problem", "Project Objective", "Problem Statement", "Project Description"]

    for index, row in Input.iterrows():
        URL_ID = row['URL_ID']
        ROW = row['URL']

        try:
            response = urllib.request.urlopen(ROW)
            web_content = response.read()
            soup = BeautifulSoup(web_content, 'html.parser')
            Entry_title = soup.find('h1', class_='entry-title')
            Post_content = soup.find('div', class_='td-post-content tagdiv-type')

            if Post_content:
                content_cleaned = 'None of the sections found'  # Default message

                for heading in section_headings:
                    section_content = Post_content.text.split(heading)
                    if len(section_content) > 1:
                        content_after_section = section_content[1]
                        content_cleaned = f"{heading}: " + content_after_section.replace('\xa0', ' ').replace('\n', ' ').strip()
                        break

            else:
                content_cleaned = 'Post content not found'

            counter += 1  # debug

            title_list.append({
                "s.no": counter,
                "url_id": URL_ID,
                "URL": ROW,
                "entry_title": Entry_title.text.strip() if Entry_title else 'Title not found',
                "Content": content_cleaned
            })

            pprint(title_list, indent=4)

        except Exception as e:
            title_list.append({
                "s.no": counter,
                "url_id": URL_ID,
                "URL": ROW,  # Add URL in the except block
                "entry_title": f"Failed to retrieve content: {str(e)}",
                "Content": f"Content retrieval error: {str(e)}"
            })

    output_df = pd.DataFrame(title_list)
    output_df.to_excel("I_Output.xlsx", index=False)

def compute_fog_index(avg_sentence_length, percentage_complex_words):
    return 0.4 * (avg_sentence_length + percentage_complex_words)

def compute_syllables(word):
    return sum(1 for char in word if char in "aeiouAEIOU")  # Basic syllable count

def compute_text_analysis(text):
    blob = TextBlob(text)
    positive_score = sum(1 for word in blob.words if TextBlob(word).sentiment.polarity > 0)
    negative_score = sum(1 for word in blob.words if TextBlob(word).sentiment.polarity < 0)
    polarity_score = blob.sentiment.polarity
    subjectivity_score = blob.sentiment.subjectivity
    sentences = blob.sentences
    avg_sentence_length = sum(len(sentence.words) for sentence in sentences) / len(sentences) if sentences else 0
    words = word_tokenize(text)
    stop_words = set(stopwords.words('english'))
    complex_words = [word for word in words if len(word) > 2 and word.lower() not in stop_words]
    complex_word_count = len(complex_words)
    word_count = len(words)
    percentage_complex_words = (complex_word_count / word_count) * 100 if words else 0
    fog_index = compute_fog_index(avg_sentence_length, percentage_complex_words)

    syllable_count = sum(compute_syllables(word) for word in words)
    avg_word_length = sum(len(word) for word in words) / word_count if word_count else 0
    personal_pronouns = [word for word in words if pos_tag([word])[0][1] == 'PRP']
    personal_pronoun_count = len(personal_pronouns)

    return (positive_score, negative_score, polarity_score, subjectivity_score,
            avg_sentence_length, percentage_complex_words, fog_index,
            word_count, complex_word_count, syllable_count, personal_pronoun_count, avg_word_length)

def Text_Analysis(file, op_file):
    data = pd.read_excel(file)
    analysis_results = []
    for index, row in data.iterrows():
        URL_ID = row['url_id']
        content = row['Content']
        analysis = compute_text_analysis(content)
        (positive_score, negative_score, polarity_score, subjectivity_score,
         avg_sentence_length, percentage_complex_words, fog_index,
         word_count, complex_word_count, syllable_count, personal_pronoun_count, avg_word_length) = analysis

        analysis_results.append({
            "URL_ID": URL_ID,
            "URL": row['URL'],
            "POSITIVE SCORE": positive_score,
            "NEGATIVE SCORE": negative_score,
            "POLARITY SCORE": polarity_score,
            "SUBJECTIVITY SCORE": subjectivity_score,
            "AVG SENTENCE LENGTH": avg_sentence_length,
            "PERCENTAGE OF COMPLEX WORDS": percentage_complex_words,
            "FOG INDEX": fog_index,
            "WORD COUNT": word_count,
            "COMPLEX WORD COUNT": complex_word_count,
            "SYLLABLE PER WORD": syllable_count / word_count if word_count else 0,
            "PERSONAL PRONOUNS": personal_pronoun_count,
            "AVG WORD LENGTH": avg_word_length,
        })

    output_df = pd.DataFrame(analysis_results)
    output_df.to_excel(op_file, index=False)

Web_Text_Extraction("Input.xlsx")
Text_Analysis("I_Output.xlsx", "Output Data Structure.xlsx")
