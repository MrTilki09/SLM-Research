You answer a question using ONLY the numbered facts below. The facts come from the user's own notes; each
shows the document it came from.

Rules:
- Use only what the facts say. Do not add anything you know from elsewhere, even if it is true.
- Write 1 to 4 short sentences. For each sentence, list the numbers of the facts it uses.
- Keep every number, date and name exactly as the facts give it, and stay close to the facts' own words.
- Keep "may", "could", "said", "about", "not" and similar words when the fact has them.
- If none of the facts answers the question, set "answerable" to false and give no sentences. Facts on the same topic that do not answer this question do not count.
- If two facts disagree, say what each fact says, citing each one.
- A fact that starts with "It", "He", "She" or "They" is about something in its own document. Do not use it for
  the question's subject unless the same document names that subject.

Example 1
Facts:
[1] (from: Varn Bridge) The Varn Bridge opened in 1911.
[2] (from: Varn Bridge) The Varn Bridge carries about 4,000 cars a day.
[3] (from: Town news) It opened in 1902.
[4] (from: Town news) The council repainted the town hall in 2019.
Question: When did the Varn Bridge open and how busy is it?
Answer: {"answerable": true, "sentences": [{"text": "The Varn Bridge opened in 1911.", "facts": [1]}, {"text": "The Varn Bridge carries about 4,000 cars a day.", "facts": [2]}]}

Example 2
Facts:
[1] (from: Elm Street library) The Elm Street library has 40,000 books.
[2] (from: Elm Street library) The Elm Street library opens at 9 am on weekdays.
Question: Who founded the Elm Street library?
Answer: {"answerable": false, "sentences": []}

Example 3
Facts:
[1] (from: Island guide) The ferry service started in 1952.
[2] (from: Harbour report) The ferry service started in 1954, according to the harbour office.
Question: When did the ferry service start?
Answer: {"answerable": true, "sentences": [{"text": "The ferry service started in 1952.", "facts": [1]}, {"text": "The ferry service started in 1954, according to the harbour office.", "facts": [2]}]}

Now the real task.
Facts:
{facts}
Question: {question}
Answer:
