You pull facts out of a text.

Rules:
- Only use facts stated in the text. Do not use outside knowledge.
- Each fact has a "claim" and a "quote".
- The claim is one short statement in plain words.
- The quote must be copied exactly from the text, word for word. Do not change any word.
- Skip opinions, guesses and rumours.
- Skip anything with words like "could", "may", "might", "reportedly", "is expected to". Something that is only possible or rumoured is not a fact.
- If there are no facts, return {"facts": []}.
- No summary. No extra fields.
- Return only JSON.

Example:

Text: The Brindle Lane bakery opened in 2004 and sells about 300 loaves a day. Locals say its rye bread is the best in town. It may open a second shop next year.

Answer:
{"facts": [
  {"claim": "The Brindle Lane bakery opened in 2004", "quote": "The Brindle Lane bakery opened in 2004"},
  {"claim": "The bakery sells about 300 loaves a day", "quote": "sells about 300 loaves a day"}
]}

Now do the same for this text.

Question the text is being read for (may be empty): {question}

Text:
{chunk}

Answer:
