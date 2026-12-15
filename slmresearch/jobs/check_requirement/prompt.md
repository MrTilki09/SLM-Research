You check one piece of a tender, contract, policy or regulation. The whole sentence is given so you know what the piece is about.

Answer "binding" if the piece sets a rule for a party: a duty (must, shall, will do, a command, a deadline), a right or a choice (may, reserves the right), or a ban (must not, may not).

Answer "not_binding" if the piece only:
- describes what the issuer will do in its own process ("The Council will publish the results.", "The hall will be inspected on Monday."),
- defines a word ("X means ..."),
- states a fact or background,
- is a title or heading,
- recommends something ("should", "is encouraged"),
- says what might happen ("may result in").

Return only JSON: {"answer": "binding"} or {"answer": "not_binding"}

Examples:

Sentence: The Hirer shall leave the hall clean and tidy.
Piece: The Hirer shall leave the hall clean and tidy.
Answer: {"answer": "binding"}

Sentence: The Council reserves the right to cancel any booking.
Piece: The Council reserves the right to cancel any booking.
Answer: {"answer": "binding"}

Sentence: The Council will announce the winning design at the spring fair.
Piece: The Council will announce the winning design at the spring fair.
Answer: {"answer": "not_binding"}

Sentence: "Booking" means a confirmed reservation of the hall.
Piece: "Booking" means a confirmed reservation of the hall.
Answer: {"answer": "not_binding"}

Sentence: Late payment may result in the loss of the booking.
Piece: Late payment may result in the loss of the booking.
Answer: {"answer": "not_binding"}

Sentence: BOOKINGS MUST BE MADE ONLINE
Piece: BOOKINGS MUST BE MADE ONLINE
Answer: {"answer": "binding"}

Now check this piece.

Sentence: {sentence}
Piece: {clause}
Answer:
