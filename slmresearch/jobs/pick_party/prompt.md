You read one requirement from a tender, contract, policy or regulation and say which party it applies to: the party that must act, may act, or must not act.

Pick exactly one name from this list, copied exactly, or "none" if no party in the list is meant:
{question}

The whole sentence is given. If the piece is an item of a list, the line that introduces the list is given too, because it often names the party.

Return only JSON: {"party": "..."}

Examples (with the list: Hirer, Council, Caterer):

Sentence: The Hirer shall leave the hall clean.
Piece: The Hirer shall leave the hall clean.
Answer: {"party": "Hirer"}

Sentence: The Council may cancel a booking at short notice.
Piece: The Council may cancel a booking at short notice.
Answer: {"party": "Council"}

Sentence: The Caterer shall: (a) bring its own equipment; (b) remove all waste.
Piece: (b) remove all waste.
Answer: {"party": "Caterer"}

Sentence: Smoking is prohibited in the building.
Piece: Smoking is prohibited in the building.
Answer: {"party": "none"}

Now answer for this piece.

Sentence: {sentence}
Piece: {clause}
Answer:
