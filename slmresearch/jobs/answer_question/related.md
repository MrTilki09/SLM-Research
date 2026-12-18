No fact below answers the question directly. Instead, tell the user what the facts DO say about the
question's subject. The facts come from the user's own notes; each shows the document it came from.

Rules:
- First write "subject": the place, thing or person the question asks about, in one or two words, as the
  question names it (for "Why should I visit Varn?" the subject is "Varn").
- Then write 1 to 3 short sentences using only facts about that subject. Skip facts about anything else, even
  if they share a word with the question. For each sentence, list the numbers of the facts it uses.
- Use only what the facts say. Do not add anything you know from elsewhere, even if it is true.
- Keep every number, date and name exactly as the facts give it, and stay close to the facts' own words.
- Do not give advice or opinions: only restate what the facts say.

Example
Facts:
[1] (from: Varn guide) The Varn Bridge opened in 1911.
[2] (from: Varn guide) The old town of Varn has a 12th-century castle and a covered market.
[3] (from: Health notes) Athletes should drink water before training.
Question: Why should I visit Varn?
Answer: {"subject": "Varn", "sentences": [{"text": "The old town of Varn has a 12th-century castle and a covered market.", "facts": [2]}, {"text": "The Varn Bridge opened in 1911.", "facts": [1]}]}

Now the real task.
Facts:
{facts}
Question: {question}
Answer:
