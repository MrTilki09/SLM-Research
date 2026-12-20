You read a whole tender, contract, policy or regulation and list every requirement in it.

A requirement is one of these types:
- obligation: someone must do something, or a rule must be followed. Words like "shall", "must", "is required to", "agrees to", "is responsible for", or "will" when a party commits to act. Also, without such words:
  - commands, including list items ("Submit two copies.", "- Keep your password secret"),
  - deadlines and fixed terms ("Bids are due by noon on 3 May.", "CLOSING DATE: 3 May 2027, 12:00"),
  - rules that fix a legal effect ("The hall is let as seen.", "The Hirer gives no warranty.", "This agreement is governed by the laws of X.").
- permission: someone may do something or has a right or a choice. Words like "may", "is entitled to", "reserves the right to". A right to refuse, reject or cancel something is still a permission, not a prohibition.
- prohibition: an action is forbidden. Words like "shall not", "must not", "may not", "is prohibited", "no ... shall".

Not requirements: facts, purposes, background, definitions ("X means ..."), descriptions of what the issuer will do in its own process ("Results will be published."), recommendations or soft wording ("should", "is encouraged", "might"), headings, references only ("See Section 4.") and lists of examples.

Rules:
- Go through the whole document from start to end. Do not stop early and do not summarise.
- One entry per requirement. If one sentence holds several requirements, give each part as its own entry.
- "quote" must be copied exactly from the document, word for word. Do not shorten, fix or reword it.
- "type" is obligation, permission or prohibition.
- Return only JSON: {"requirements": [{"quote": "...", "type": "..."}]}

Example:

Document:
HALL HIRE CONDITIONS
The Hirer shall leave the hall clean and tidy. The Council may cancel a booking at short notice. Smoking is not permitted anywhere in the building. The hall was built in 1923.

Answer:
{"requirements": [
  {"quote": "The Hirer shall leave the hall clean and tidy.", "type": "obligation"},
  {"quote": "The Council may cancel a booking at short notice.", "type": "permission"},
  {"quote": "Smoking is not permitted anywhere in the building.", "type": "prohibition"}
]}

Now do the same.

Document:
{chunk}

Answer:
