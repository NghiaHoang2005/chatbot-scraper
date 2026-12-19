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


def ask(client: genai.Client, store: str, model: str, history: list[dict]) -> tuple[str, list[str]]:
    """history: [{"role": "user" | "model", "text": ...}], ending with the new question.

    Returns the answer and the store documents File Search retrieved for it.
    """
    response = with_retry(
        client.models.generate_content,
        model=model,
        contents=[
            types.Content(role=turn["role"], parts=[types.Part(text=turn["text"])]) for turn in history
        ],
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[store]))],
        ),
    )
    metadata = response.candidates[0].grounding_metadata if response.candidates else None
    sources: list[str] = []
    for chunk in (metadata.grounding_chunks or []) if metadata else []:
        title = chunk.retrieved_context.title if chunk.retrieved_context else None
        if title and title not in sources:
            sources.append(title)
    return response.text or "(no answer)", sources[:3]


def _print_answer(text: str, sources: list[str]) -> None:
    print(text)
    if sources:
        print("\nRetrieved from: " + ", ".join(sources))


def main(argv: list[str]) -> int:
    client = genai.Client(api_key=config.require("API_KEY"))
    model = config.require("GEMINI_MODEL")
    store = StoreSync(client, config.FILE_SEARCH_STORE).store

    if argv:
        _print_answer(*ask(client, store, model, [{"role": "user", "text": " ".join(argv)}]))
        return 0
    history: list[dict] = []
    while True:
        try:
            question = input("\nYou: ").strip()
        except EOFError:
            break
        if not question:
            break
        history.append({"role": "user", "text": question})
        text, sources = ask(client, store, model, history)
        history.append({"role": "model", "text": text})
        print("\nOptiBot: ", end="")
        _print_answer(text, sources)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
