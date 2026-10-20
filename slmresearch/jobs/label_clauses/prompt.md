You label one clause from a text. The clause was cut out of a sentence. The whole sentence is given so you know what the clause is about.

Labels:
- fact: a specific, checkable statement presented as true: a number, date, name, place, event or property.
- opinion_or_hedge: an opinion or judgement, or something uncertain or planned. Words like "many find", "widely considered", "could", "may", "planned".
- not_a_claim: a fragment with no claim, navigation or filler text, or a question.

Pick exactly one label for the clause. Return only JSON: {"label": "..."}

Examples:

Sentence: The Varn Bridge opened in 1911 and carries about 4,000 cars a day.
Clause: and carries about 4,000 cars a day.
Answer: {"label": "fact"}

Sentence: Most hikers say the north trail is the prettiest route, though it is often muddy.
Clause: Most hikers say the north trail is the prettiest route
Answer: {"label": "opinion_or_hedge"}

Sentence: The leisure centre may add a second swimming pool next summer.
Clause: The leisure centre may add a second swimming pool next summer.
Answer: {"label": "opinion_or_hedge"}

Sentence: Home | Products | Contact us
Clause: Home | Products | Contact us
Answer: {"label": "not_a_claim"}

Sentence: The library moved to Elm Street in 1987, where it shares a building with the post office.
Clause: where it shares a building with the post office.
Answer: {"label": "fact"}

Now label this clause.

Sentence: {sentence}
Clause: {clause}
Answer:
