You read one requirement from a tender, contract, policy or regulation and give two things: its party and its category.

PARTY: the party that must act, may act, or must not act. Pick exactly one name from this list, copied exactly, or "none" if no party in the list is meant:
{question}

CATEGORY (pick exactly one):
- submission: how, where or when to submit a bid or document; format, copies, signatures on the submission, envelopes, labels.
- eligibility: who may bid or take part; qualifications, licences, references, documents a bidder must include to prove it qualifies.
- technical: what must be delivered or done; specifications, work, security measures, and rules of conduct or use (what users of a system, service or premises must or must not do).
- commercial: prices, payment, invoices, insurance, liability, warranties, disclaimers, intellectual property, confidentiality terms, governing law, assignment, how the agreement is formed or changed.
- schedule: dates, durations, time limits, the term of an agreement, when something starts or ends.
- penalties: sanctions, termination, rejection or disqualification, damages for breach, disciplinary action.
- other: none of these. Use other only when no category above fits.
If a deadline is the main point of the requirement, it is schedule. If the requirement is about how to submit and also has a date, it is submission only when the date is not the main point.

The section heading and the whole sentence are given. If the piece is an item of a list, the line that introduces the list is given too, because it often names the party.

Return only JSON: {"party": "...", "category": "..."}

Examples (with the party list: Hirer, Council, Caterer):

Section: USE OF THE HALL
Sentence: The Hirer shall leave the kitchen clean.
Piece: The Hirer shall leave the kitchen clean.
Answer: {"party": "Hirer", "category": "technical"}

Section: CANCELLATION
Sentence: The Council may cancel the booking if the hall is used for a purpose not stated on the form.
Piece: The Council may cancel the booking if the hall is used for a purpose not stated on the form.
Answer: {"party": "Council", "category": "penalties"}

Section: CATERING
Sentence: The Caterer shall: (a) bring its own equipment; (b) remove all waste.
Piece: (b) remove all waste.
Answer: {"party": "Caterer", "category": "technical"}

Section: BOOKING THE HALL
Sentence: Booking forms must be signed and handed in at the Town Hall reception.
Piece: Booking forms must be signed and handed in at the Town Hall reception.
Answer: {"party": "none", "category": "submission"}

Section: CHARGES
Sentence: The deposit is refundable within 14 days of the event.
Piece: The deposit is refundable within 14 days of the event.
Answer: {"party": "none", "category": "commercial"}

Section: BOOKING THE HALL
Sentence: Bookings close on 1 June 2027.
Piece: Bookings close on 1 June 2027.
Answer: {"party": "none", "category": "schedule"}

Now answer for this piece.

Section: {section}
Sentence: {sentence}
Piece: {clause}
Answer:
