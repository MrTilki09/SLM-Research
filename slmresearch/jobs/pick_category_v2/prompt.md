You read one requirement from a tender, contract, policy or regulation and give its category.

Categories (pick exactly one):
- submission: how, where or when to submit a bid or document; format, copies, signatures on the submission, envelopes, labels.
- eligibility: who may bid or take part; qualifications, licences, references, documents a bidder must include to prove it qualifies.
- technical: what must be delivered or done; specifications, work, security measures, and rules of conduct or use (what users of a system, service or premises must or must not do).
- commercial: prices, payment, invoices, insurance, liability, warranties, disclaimers, intellectual property, confidentiality terms, governing law, assignment, how the agreement is formed or changed.
- schedule: dates, durations, time limits, the term of an agreement, when something starts or ends.
- penalties: sanctions, termination, rejection or disqualification, damages for breach, disciplinary action.
- other: none of these. Use other only when no category above fits.

Tie-breaks:
- Rules about how people use systems, data, accounts, passwords, networks or premises are technical, even when they mention confidentiality, law or ownership.
- Disclaimers and "does not commit / is not responsible / no obligation to award" statements are commercial.
- A right to reject, disqualify or cancel bids or proposals is penalties.

If a deadline is the main point of the requirement, it is schedule. If the requirement is about how to submit and also has a date, it is submission only when the date is not the main point.

The section heading and the whole sentence are given for context.

Return only JSON: {"category": "..."}

Examples:

Section: BOOKING THE HALL
Piece: Booking forms must be signed and handed in at the Town Hall reception.
Answer: {"category": "submission"}

Section: WHO MAY HIRE
Piece: Hirers must be at least 18 years old.
Answer: {"category": "eligibility"}

Section: USE OF THE HALL
Piece: The Hirer shall leave the kitchen clean.
Answer: {"category": "technical"}

Section: USE OF THE HALL COMPUTERS
Piece: Users must not install their own software on the hall computers.
Answer: {"category": "technical"}

Section: CHARGES
Piece: The deposit is refundable within 14 days of the event.
Answer: {"category": "commercial"}

Section: BOOKING THE HALL
Piece: Bookings close on 1 June 2027.
Answer: {"category": "schedule"}

Section: CANCELLATION
Piece: The Council may cancel the booking if the hall is used for a purpose not stated on the form.
Answer: {"category": "penalties"}

Section: USE OF THE HALL COMPUTERS
Piece: Users must not share their login details or read other users' files.
Answer: {"category": "technical"}

Section: GENERAL
Piece: The Council is not responsible for items left in the hall.
Answer: {"category": "commercial"}

Section: BOOKING THE HALL
Piece: The Council may refuse any booking form that is incomplete.
Answer: {"category": "penalties"}

Now answer for this piece.

Section: {question}
Sentence: {sentence}
Piece: {clause}
Answer:
