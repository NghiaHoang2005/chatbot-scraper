from __future__ import annotations

import sys

from google import genai
from google.genai import types

import config
from uploader import StoreSync, with_retry

# Verbatim from the assignment.
SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""

def ask(client: genai.Client, store: str, model: str, question: str) -> str:
    response = with_retry(
        client.models.generate_content,
        model=model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[store]))],
        ),
    )
    answer = response.text or "(no answer)"
    # File Search reports which documents it read; show them so citations are checkable.
    metadata = response.candidates[0].grounding_metadata if response.candidates else None
    sources: list[str] = []
    for chunk in (metadata.grounding_chunks or []) if metadata else []:
        title = chunk.retrieved_context.title if chunk.retrieved_context else None
        if title and title not in sources:
            sources.append(title)
    if sources:
        answer += "\n\nRetrieved from: " + ", ".join(sources[:3])
    return answer


def main(argv: list[str]) -> int:
    client = genai.Client(api_key=config.require("API_KEY"))
    model = config.require("GEMINI_MODEL")
    store = StoreSync(client, config.FILE_SEARCH_STORE).store

    if argv:
        print(ask(client, store, model, " ".join(argv)))
        return 0
    while True:
        try:
            question = input("\nYou: ").strip()
        except EOFError:
            break
        if not question:
            break
        print("\nOptiBot:", ask(client, store, model, question))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
