from openai import OpenAI
from dotenv import load_dotenv
import numpy as np
import time
import os

load_dotenv()
OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")

client = OpenAI(base_url=BASE_URL, api_key=OPENAI_SECRET_KEY)

start = time.time()

response = client.chat.completions.create(model=MODEL, messages=[
    {"role": "system", "content": "Answer this in an educational manner. /no_think"},
    {"role": "user", "content": "A bat and a ball cost $1.10 total. The bat costs $1.00 more than the ball. How much is the ball?"}
])

end = time.time()
elapsed = np.round(end - start, 2)
token_usage = response.usage.total_tokens
print(response.choices[0].message.content)
print(f"Used {token_usage} tokens in {elapsed} seconds")