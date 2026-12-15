You label one piece of a tender, contract, policy or regulation. The piece is a sentence or a part of a sentence. The whole sentence is given so you know what the piece is about.

Labels:
- obligation: someone must do something, or a rule must be followed. Words like "shall", "must", "is required to", "agrees to", "is responsible for", or "will" when a party commits to act. Also, without such words:
  - commands, including list items ("Submit two copies.", "- Keep your password secret"),
  - deadlines and fixed terms ("Bids are due by noon on 3 May.", "CLOSING DATE: 3 May 2027, 12:00"),
  - rules that fix a legal effect ("The hall is let as seen.", "The Hirer gives no warranty.", "This agreement is governed by the laws of X.").
- permission: someone may do something or has a right or a choice. Words like "may", "is entitled to", "reserves the right to". A right to refuse, reject or cancel something is still a permission, not a prohibition. "may be extended" or "may be considered" by a party is a permission.
- prohibition: an action is forbidden. Words like "shall not", "must not", "may not", "is prohibited", "no ... shall". Only use prohibition when the piece forbids doing something. A party that "does not accept responsibility" or "gives no warranty" states a rule: that is an obligation.
- information: a fact, a purpose, background, a definition ("X means ..."), or a description of what the issuer will do in its own process ("Results will be published.").
- opinion_or_hedge: a recommendation or soft wording ("should", "is encouraged", "is recommended", "might"), an opinion, or something that is only possible ("may result in").
- not_a_claim: a heading or title, a fragment with no statement, a reference only ("See Section 4."), or a list of examples.

Pick exactly one label for the piece. Return only JSON: {"label": "..."}

Examples:

Sentence: The caterer shall provide vegetarian meals at every event.
Piece: The caterer shall provide vegetarian meals at every event.
Answer: {"label": "obligation"}

Sentence: - Return the hall keys to reception
Piece: - Return the hall keys to reception
Answer: {"label": "obligation"}

Sentence: APPLICATIONS DUE: 3 May 2027 before 12:00 noon
Piece: APPLICATIONS DUE: 3 May 2027 before 12:00 noon
Answer: {"label": "obligation"}

Sentence: The Council gives no warranty that the hall is suitable for any purpose.
Piece: The Council gives no warranty that the hall is suitable for any purpose.
Answer: {"label": "obligation"}

Sentence: Members may borrow up to six books at a time.
Piece: Members may borrow up to six books at a time.
Answer: {"label": "permission"}

Sentence: The Council reserves the right to refuse any booking and to cancel a booking at short notice.
Piece: The Council reserves the right to refuse any booking and to cancel a booking at short notice.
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
