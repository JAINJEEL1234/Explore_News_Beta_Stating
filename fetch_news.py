import gspread
import feedparser
from newspaper import Article 
import re

# ==============================
# Google Sheets Configuration
# ==============================

google_creds = r"D:\Explore News Beta Strating\google_creds.json"

# ==============================
# Connect to Google Sheets
# ==============================

try:
    gc = gspread.service_account(filename=google_creds)
    sh = gc.open_by_key("1KNiSQXWwYrZi8KA7f03VcnkLQ_-8GetMMrjg5R82Klw").sheet1
    print("✅ Connected to Google Sheet")
except Exception as e:
    print("❌ Failed to connect to Google Sheets")
    print(e)
    exit()

# ==============================
# RSS Feed URLs
# ==============================

rss_urls = [
    "https://www.the74million.org/feed/",
    "https://www.educationnext.org/feed/",
    "https://www.educationdive.com/feeds/news/",
    "https://www.edtechmagazine.com/k12/rss.xml",
    "https://www.edtechmagazine.com/higher/rss.xml",
    "https://www.techlearning.com/feeds/all",
    "https://venturebeat.com/category/ai/feed/",
    "https://www.artificialintelligence-news.com/feed/",
    "https://www.technologyreview.com/feed/",
    "https://www.hindustantimes.com/feeds/rss/education/rssfeed.xml",
    "https://indianexpress.com/section/education/feed/",

    "https://www.hechingerreport.org/feed/",
    "https://www.k12dive.com/feeds/news/",
    "https://universitybusiness.com/feed/",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://feeds.bbci.co.uk/news/rss.xml",
    "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
    "https://www.theguardian.com/world/rss",
    "https://rss.dw.com/xml/rss-en-all",
    "https://phys.org/rss-feed/",
    "https://www.sciencedaily.com/rss/all.xml",
    "https://www.sciencedaily.com/rss/education_learning.xml",
    "https://www.weareteachers.com/feed/",
    "https://www.teachthought.com/feed/",
    "https://www.classcentral.com/report/feed/"
]


# ==============================
# Existing URLs
# ==============================

existing_urls = set(sh.col_values(2))

# ==============================
# AI Summary Generator
# ==============================

def clean_html(text):
    return re.sub(r"<.*?>", "", text).strip()

def generate_summary(url, fallback_summary="", title=""):
    try:
        article = Article(url)

        article.download()
        article.parse()

        if len(article.text) > 300:

            try:
                article.nlp()

                summary = article.summary.strip()

                if len(summary) > 80:

                    # Remove title if repeated
                    summary = summary.replace(title, "").strip()

                    return summary[:600]

            except:
                pass

            # Manual summary
            text = article.text

            text = re.sub(r"\s+", " ", text)

            sentences = re.split(r'(?<=[.!?]) +', text)

            result = []

            for s in sentences:

                if len(s) < 40:
                    continue

                if title.lower() in s.lower():
                    continue

                result.append(s)

                if len(result) == 4:
                    break

            summary = " ".join(result)

            if len(summary) > 80:
                return summary[:600]

    except Exception:
        pass

    # RSS Summary fallback
    if fallback_summary:

        fallback_summary = clean_html(fallback_summary)

        fallback_summary = fallback_summary.replace(title, "").strip()

        if len(fallback_summary) > 60:
            return fallback_summary[:600]

    return "Detailed article summary not available."

# ==============================
# Tag Generator
# ==============================

def generate_tags(title, summary, rss_tags=None):

    tags = []

    # RSS tags
    if rss_tags:
        for tag in rss_tags:
            term = tag.get("term", "").strip()
            if term:
                tags.append(term.title())

    text = (title + " " + summary).lower()

    keyword_map = {

        "Education":["education","learning","student","teacher"],
        "School":["school","classroom","principal"],
        "Higher Education":["college","university","campus"],
        "EdTech":["edtech","digital learning","online learning"],
        "AI":["ai","artificial intelligence","chatgpt","machine learning"],
        "STEM":["stem","science","engineering","robotics"],
        "Policy":["policy","government","ministry"],
        "Research":["research","study","survey"],
        "Scholarship":["scholarship","grant"],
        "Funding":["funding","investment","budget"],
        "Assessment":["exam","assessment","results","test"],
        "Mental Health":["mental health","wellbeing","stress"],
        "Curriculum":["curriculum","syllabus","course"]
    }

    for tag_name, words in keyword_map.items():
        if any(word in text for word in words):
            tags.append(tag_name)

    # Add important words from title
    important_words = [
        "india","usa","uk","cbse","ugc","neet","jee",
        "students","teachers","schools","universities"
    ]

    for word in important_words:
        if word in text:
            tags.append(word.title())

    tags = list(dict.fromkeys(tags))

    return ", ".join(tags[:5]) if tags else "Education"

print("\nStarting News Extraction Pipeline...\n")

for rss in rss_urls:

    print(f"\nReading Feed: {rss}")

    try:
        feed = feedparser.parse(rss)

        if feed.bozo:
            print(f"Warning: {feed.bozo_exception}")

        if len(feed.entries) == 0:
            print("No articles found.")
            continue

        for entry in feed.entries:

            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()

            if not title or not link:
                continue

            if link in existing_urls:
                print(f"Duplicate skipped: {title}")
                continue

            rss_tags = entry.get("tags", [])

            rss_summary = entry.get("summary", "").strip()
            summary = generate_summary(
                    link,
                    rss_summary,
                    title
                    )
            tags = generate_tags(title, summary, rss_tags)

            sh.append_row([
                title,
                link,
                summary,
                tags,
                "Draft"
            ])

            existing_urls.add(link)

            print(f"Added: {title}")

    except Exception as e:
        print(f"Error processing {rss}")
        print(e)

print("\n===================================")
print("Pipeline execution complete.")
print("===================================")