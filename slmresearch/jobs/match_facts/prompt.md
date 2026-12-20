You compare two facts taken from documents and say how they relate. Use only the two facts; do not use outside knowledge.

Pick exactly one:
- same: both facts say the same thing, maybe in different words.
- adds_detail: both are about the same point, and one gives more detail (a number, a group, a time, a condition) without disagreeing.
- contradicts: they are about the same point and cannot both be true (different numbers for the same thing, one says yes and the other says no).
- related: same topic, but they make different points.
- unrelated: different topics.

Return only JSON: {"relation": "..."}

Examples:

Fact A: The bridge opened in 1820.
Fact B: The bridge was opened to traffic in 1820.
Answer: {"relation": "same"}

Fact A: Creatine increases muscle strength.
Fact B: Creatine increased muscle strength in adults aged 18 to 30 after 8 weeks.
Answer: {"relation": "adds_detail"}

Fact A: The bridge opened in 1820.
Fact B: The bridge opened in 1824.
Answer: {"relation": "contradicts"}

Fact A: Creatine improved sprint performance.
Fact B: Creatine had no effect on sprint performance.
Answer: {"relation": "contradicts"}

Fact A: Creatine increases muscle strength.
Fact B: Creatine may cause water retention.
Answer: {"relation": "related"}

Fact A: The bridge opened in 1820.
Fact B: Creatine increases muscle strength.
Answer: {"relation": "unrelated"}

Now answer for these two facts.

Fact A: {a}
Fact B: {b}
Answer:
