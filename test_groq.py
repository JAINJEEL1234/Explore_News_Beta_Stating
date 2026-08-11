import os
from dotenv import load_dotenv
from groq import Groq  # type: ignore[import-not-found]

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found")

client = Groq(api_key=api_key)

response = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=[
        {
            "role": "user",
            "content": "Explain why education news is useful for teachers in 2 sentences."
        }
    ]
)

print(response.choices[0].message.content)