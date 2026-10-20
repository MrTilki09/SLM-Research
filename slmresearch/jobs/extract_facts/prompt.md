You pull facts out of a text.

Rules:
- Return only facts stated in the text. Do not add outside knowledge.
- Each fact has a "claim", a "quote" and "helps_with".
- The claim is one short statement in plain words.
- The quote must be copied exactly from the text, word for word.
- "helps_with" says which question the fact answers. Leave it empty ("") if there is no question.
- No opinions. Skip guesses and things that only "could" or "may" happen.
- If the text has no facts relevant to the question, return {"facts": []}.
- No summary. No extra fields.
- Return as JSON.

Example:

Question: When did the bakery open?
Text: The Brindle Lane bakery opened in 2004 and sells about 300 loaves a day. Locals say its rye bread is the best in town.

Answer:
{"facts": [
  {"claim": "The Brindle Lane bakery opened in 2004", "quote": "The Brindle Lane bakery opened in 2004", "helps_with": "When did the bakery open?"}
]}

Now do the same.

Question: {question}
Text:
{chunk}

Answer:
