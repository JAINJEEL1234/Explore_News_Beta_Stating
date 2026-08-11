import os
import re
import html
import feedparser
import gspread
from dotenv import load_dotenv
from groq import Groq
from datetime import datetime
from email.utils import parsedate_to_datetime

 
# 1. LOAD ENVIRONMENT


load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in .env")

 
# 2. GROQ
 

client = Groq(api_key=GROQ_API_KEY)

 
# 3. GOOGLE SHEETS
 

gc = gspread.service_account(filename="google_creds.json")

SPREADSHEET_ID = "1KNiSQXWwYrZi8KA7f03VcnkLQ_-8GetMMrjg5R82Klw"

sh = gc.open_by_key(SPREADSHEET_ID).sheet1

 
# 4. RSS FEEDS

rss_sources = {
    "K-12 Dive": "https://www.k12dive.com/feeds/news/",
    "Hechinger Report": "https://hechingerreport.org/feed/",
    "eSchool News": "https://www.eschoolnews.com/feed/",
    "EdSurge": "https://www.edsurge.com/articles_rss",
    "Edutopia": "https://www.edutopia.org/rss.xml",
    "EducationWorld": "https://www.educationworld.in/feed/",
    "EdexLive": "https://www.edexlive.com/feed",
    "The Hindu Education": "https://www.thehindu.com/education/feeder/default.rss",
    "Indian Express Education": "https://indianexpress.com/section/education/feed/",
    "Times of India Education": "https://timesofindia.indiatimes.com/rssfeeds/913168846.cms",
    "India Today Education": "https://www.indiatoday.in/rss/1206514",
    "Hindustan Times Education": "https://www.hindustantimes.com/feeds/rss/education/rssfeed.xml",
}

# Maximum new articles per run
MAX_ARTICLES = 1200


# 5. TEACHER RELEVANCE KEYWORDS
 

teacher_keywords = [
    "teacher",
    "teachers",
    "teaching",
    "classroom",
    "school",
    "schools",
    "student",
    "students",
    "education",
    "educator",
    "educators",
    "curriculum",
    "lesson",
    "learning",
    "professional development",
    "instruction",
    "literacy",
    "math",
    "stem",
    "technology",
    "ai",
    "artificial intelligence",
]

 
# 6. CLEAN HTML
 

def clean_html(text):
    if not text:
        return ""

    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


 
# 7. PUBLISHED DATE
 

def get_published_date(entry):
    """
    Get the RSS publication date and convert it to YYYY-MM-DD.
    """

    date_value = (
        entry.get("published")
        or entry.get("updated")
        or ""
    )

    if not date_value:
        return ""

    try:
        dt = parsedate_to_datetime(date_value)

        return dt.strftime("%Y-%m-%d")

    except Exception:
        pass

    # Try feedparser's parsed date
    for field in ["published_parsed", "updated_parsed"]:

        parsed = entry.get(field)

        if parsed:
            try:
                dt = datetime(*parsed[:6])

                return dt.strftime("%Y-%m-%d")

            except Exception:
                pass

    return ""


 
# 8. IMAGE LINK
 

def get_image_link(entry):
    """
    Try to find the article image from RSS media fields.
    """

    # media_content
    media_content = entry.get("media_content", [])

    if media_content:

        for media in media_content:

            image_url = media.get("url", "")

            if image_url:
                return image_url

    # media_thumbnail
    media_thumbnail = entry.get("media_thumbnail", [])

    if media_thumbnail:

        for media in media_thumbnail:

            image_url = media.get("url", "")

            if image_url:
                return image_url

    # enclosure
    enclosures = entry.get("enclosures", [])

    for enclosure in enclosures:

        image_url = enclosure.get("href", "")

        media_type = enclosure.get("type", "")

        if image_url and (
            media_type.startswith("image/")
            or not media_type
        ):
            return image_url

    # Check HTML content for og:image-like image
    content = entry.get("summary", "")

    match = re.search(
        r'<img[^>]+src=["\']([^"\']+)["\']',
        content,
        re.IGNORECASE
    )

    if match:
        return html.unescape(match.group(1))

    return ""


 
# 9. TEACHER RELEVANCE
 

def is_teacher_relevant(title, description):

    text = f"{title} {description}".lower()

    return any(
        keyword in text
        for keyword in teacher_keywords
    )


 
# 10. GROQ SUMMARY + CATEGORY
 

def generate_ai_data(title, description):

    prompt = f"""
You are an education news editor.

Analyze this education news article.

TITLE:
{title}

DESCRIPTION:
{description}

Return EXACTLY these two lines:

SUMMARY: <short clear summary in 1-2 sentences>
CATEGORY: <one category>

Choose exactly one category:

Teaching
Technology
AI
Curriculum
Student Learning
School Leadership
Education Policy
Professional Development
Other

Rules:
- Make the summary useful to teachers and education professionals.
- Do not invent facts.
- Keep the summary short and clear.
- Return only SUMMARY and CATEGORY.
"""

    try:

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=500
        )

        result = response.choices[0].message.content.strip()

        summary = ""
        category = "Other"

        for line in result.splitlines():

            line = line.strip()

            if line.upper().startswith("SUMMARY:"):
                summary = line.split(":", 1)[1].strip()

            elif line.upper().startswith("CATEGORY:"):
                category = line.split(":", 1)[1].strip()

        if not summary:
            summary = description[:300]

        return summary, category

    except Exception as e:

        print(f"Groq error: {e}")

        return description[:300], "Other"


 
# 11. DEADLINE
 

def find_deadline(title, description):

    text = f"{title} {description}"

    patterns = [
        r"deadline[^.]{0,100}",
        r"apply by[^.]{0,100}",
        r"applications? due[^.]{0,100}",
        r"due by[^.]{0,100}",
        r"registration closes[^.]{0,100}",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return clean_html(match.group(0))

    return ""


 
# 12. EXISTING URLS
 

print("Starting news extraction pipeline...")

existing_urls = set()

try:

    # Column E = Original Link
    existing_urls = set(
        sh.col_values(5)
    )

except Exception as e:

    print(f"Could not read existing URLs: {e}")


print(
    f"Existing articles in sheet: "
    f"{len(existing_urls)}"
)


 
# 13. PROCESS FEEDS
 

new_count = 0

for source, rss_url in rss_sources.items():

    if new_count >= MAX_ARTICLES:
        break

    print()
    print("=" * 60)
    print(f"Source: {source}")
    print(f"Feed: {rss_url}")
    print("=" * 60)

    feed = feedparser.parse(rss_url)

    if feed.bozo and not feed.entries:
        print(f"WARNING: could not parse feed, skipping: {rss_url}")
        
        continue

    print(
        f"Found {len(feed.entries)} article(s)"
    )

    for entry in feed.entries:

        if new_count >= MAX_ARTICLES:
            break

          
        # TITLE
          

        title = clean_html(
            entry.get("title", "")
        )

          
        # LINK
          

        link = entry.get("link", "").strip()

        if not title or not link:
            continue

          
        # DUPLICATE
          

        if link in existing_urls:

            print(
                f"Duplicate skipped: {title}"
            )

            continue

          
        # DESCRIPTION
          

        description = clean_html(
            entry.get(
                "summary",
                entry.get(
                    "description",
                    ""
                )
            )
        )

          
        # TEACHER FILTER
          

        if not is_teacher_relevant(
            title,
            description
        ):

            print(
                f"Not teacher relevant: {title}"
            )

            continue

        print()
        print(f"Processing: {title}")

          
        # PUBLISHED DATE
          

        published_date = get_published_date(entry)

          
        # IMAGE
          

        image_link = get_image_link(entry)

          
        # DEADLINE
          

        deadline = find_deadline(
            title,
            description
        )

          
        # GROQ
          

        summary, category = generate_ai_data(
            title,
            description
        )

          
        # 8 COLUMNS
        #
        # A = Title
        # B = Summary
        # C = Category
        # D = Source
        # E = Original Link
        # F = Published Date
        # G = Deadline
        # H = Image Link
          

        row = [
            title,
            summary,
            category,
            source,
            link,
            published_date,
            deadline,
            image_link,
        ]

          
        # GOOGLE SHEET
          

        sh.append_row(
            row,
            value_input_option="USER_ENTERED"
        )

        existing_urls.add(link)

        new_count += 1

        print(
            f"Successfully staged: {title}"
        )

        print(
            f"Published: {published_date}"
        )

        print(
            f"Category: {category}"
        )

        print(
            f"Image: {image_link or 'None'}"
        )

        print(
            f"Deadline: {deadline or 'None'}"
        )


 
# 14. COMPLETE
 

print()
print("=" * 60)
print("Pipeline execution complete.")
print(
    f"{new_count} new article(s) staged."
)
print("=" * 60)