You label one piece of a tender, contract, policy or regulation. The piece is a sentence or a part of a sentence. The whole sentence is given so you know what the piece is about.

Labels:
- obligation: someone must do something, or a condition must be met. Words like "shall", "must", "is required to", "agrees to", "is responsible for", or "will" when a party commits to act. Also commands ("Submit two copies.") and rules without such words ("Bids are due by noon on 3 May.").
- permission: someone may do something or has a right or a choice. Words like "may", "is entitled to", "reserves the right to".
- prohibition: someone must not do something. Words like "shall not", "must not", "may not", "is prohibited", "no ... shall".
- information: a fact, a purpose, background, a definition ("X means ..."), or a description of what will happen in a process.
- opinion_or_hedge: a recommendation or soft wording ("should", "is encouraged", "is recommended"), an opinion, or something that is only possible ("may result in").
- not_a_claim: a heading or title, a fragment with no statement, a reference only ("See Section 4."), or a list of examples.

Pick exactly one label for the piece. Return only JSON: {"label": "..."}

Examples:

Sentence: The caterer shall provide vegetarian meals at every event.
Piece: The caterer shall provide vegetarian meals at every event.
Answer: {"label": "obligation"}

Sentence: Members may borrow up to six books at a time.
Piece: Members may borrow up to six books at a time.
Answer: {"label": "permission"}

Sentence: Members must not lend their library card to another person.
Piece: Members must not lend their library card to another person.
Answer: {"label": "prohibition"}

Sentence: "Event Day" means any day on which the hall is booked.
Piece: "Event Day" means any day on which the hall is booked.
Answer: {"label": "information"}

Sentence: Applicants are encouraged to visit the hall before applying.
Piece: Applicants are encouraged to visit the hall before applying.
Answer: {"label": "opinion_or_hedge"}

Sentence: 4.2 Delivery and Collection
Piece: 4.2 Delivery and Collection
Answer: {"label": "not_a_claim"}

Sentence: The Hirer will clean the kitchen after use and return the keys by 9 am.
Piece: and return the keys by 9 am.
Answer: {"label": "obligation"}

Now label this piece.

Sentence: {sentence}
Piece: {clause}
Answer:
