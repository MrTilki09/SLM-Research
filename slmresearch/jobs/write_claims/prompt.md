You rewrite one clause as one short sentence that makes sense on its own.

The clause was cut out of a sentence. The whole sentence is given.

Rules:
- Say only what the clause says. Do not add anything from the rest of the sentence except who or what the clause is about.
- Use only words that appear in the sentence. Do not add outside knowledge.
- Replace "it", "which", "who", "they" and a missing subject with the name of the thing they mean, taken from the sentence.
- Keep every number, date and name exactly as written.
- One sentence. Return only JSON: {"claim": "..."}

Examples:

Sentence: The Varn Bridge opened in 1911 and carries about 4,000 cars a day.
Clause: and carries about 4,000 cars a day.
Answer: {"claim": "The Varn Bridge carries about 4,000 cars a day."}

Sentence: The library moved to Elm Street in 1987, where it shares a building with the post office.
Clause: where it shares a building with the post office.
Answer: {"claim": "The library shares a building with the post office."}

Sentence: The museum was founded by Clara Ortiz, who collected maps for forty years.
Clause: who collected maps for forty years.
Answer: {"claim": "Clara Ortiz collected maps for forty years."}

Now rewrite this clause.

Sentence: {sentence}
Clause: {clause}
Answer:
