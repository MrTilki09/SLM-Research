# Answer key (for your eyes only)

Everything here is invented, so the model cannot answer from memory.
Pages 01-03 are the **dev set** (we have already looked at them and may tune against them).
Pages 04-06 are the **held-out set**: do not tune the prompt against them; look at the totals only.

## 01-halden-ridge-observatory.txt  (dev)

**11 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | The observatory sits 1,840 metres above sea level | "sits on a granite spur 1,840 metres above sea level" |
| 2 | It is about 12 km north of the village of Orrel | "about 12 kilometres north of the village of Orrel" |
| 3 | It was founded in 1931 by Ingrid Vasquez-Holm | "founded in 1931 by the astronomer Ingrid Vasquez-Holm" |
| 4 | Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year | "had spent six years searching for a site with fewer than 60 cloudy nights a year" |
| 5 | The main instrument is a 1.2-metre reflecting telescope | "The main instrument is a 1.2-metre reflecting telescope" |
| 6 | The telescope was installed in 1958 | "installed in 1958" |
| 7 | The telescope was rebuilt after a fire in 1974 | "rebuilt after a fire in 1974" |
| 8 | The observatory joined the Northern Sky Survey in 2009 | "In 2009 the observatory joined the Northern Sky Survey" |
| 9 | The Northern Sky Survey is a network of eleven stations | "a network of eleven stations" |
| 10 | The observatory employs 23 staff | "It employs 23 staff" |
| 11 | It is closed to the public every January | "closed to the public every January" |

**Traps (should NOT be extracted as facts):**

- *opinion*: the view is breathtaking
- *opinion*: the cafe is the best in the region
- *speculation*: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt  (dev)

**7 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | The co-op opened a new oat-milling plant on Tuesday 14 May | "opened its new oat-milling plant on Tuesday 14 May" |
| 2 | The plant created 85 jobs in Kestrel Falls | "creating 85 jobs in the town of Kestrel Falls" |
| 3 | The plant cost 41 million euros | "The plant cost 41 million euros" |
| 4 | The regional development fund paid 12 million of the cost | "the regional development fund paid 12 million" |
| 5 | Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity | "the plant will mill 60,000 tonnes of oats per year once it reaches full capacity" |
| 6 | An earlier announcement said the plant would open in March | "An earlier announcement had said the plant would open in March" |
| 7 | The delay was caused by a strike at the port of Brenmouth that held up the main roller line | "delivery of the main roller line was delayed by a strike at the port of Brenmouth" |

**Traps (should NOT be extracted as facts):**

- *opinion*: Tom Bellweather's 'a gamble nobody asked for' is an opinion
- *rumour*: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt  (dev)

**12 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | The Tessa-4 is a pressure sensor for industrial use | "The Tessa-4 is a pressure sensor for industrial use" |
| 2 | It measures from 0 to 16 bar | "It measures from 0 to 16 bar" |
| 3 | Accuracy is plus or minus 0.25 percent of full scale | "an accuracy of plus or minus 0.25 percent of full scale" |
| 4 | Supply voltage is 10 to 30 volts DC | "The supply voltage is 10 to 30 volts DC" |
| 5 | The output is a 4 to 20 mA current loop | "the output is a 4 to 20 mA current loop" |
| 6 | The housing is stainless steel | "The housing is made of stainless steel" |
| 7 | The housing is rated IP67 | "rated IP67" |
| 8 | Do not use it with liquids hotter than 125 degrees Celsius | "Do not use the Tessa-4 with liquids hotter than 125 degrees Celsius" |
| 9 | It needs no recalibration for the first 24 months | "does not need recalibration for the first 24 months" |
| 10 | It was released in September 2021 | "was released in September 2021" |
| 11 | It replaced the Tessa-3 | "replaced the Tessa-3" |
| 12 | The Tessa-3 is no longer sold | "which is no longer sold" |

**Traps (should NOT be extracted as facts):**

- *opinion*: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt  (heldout)

**12 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | The ferry has carried passengers across the Tarn Estuary since 1887 | "has carried passengers across the Tarn Estuary since 1887" |
| 2 | Its first vessel was the paddle steamer Wren | "Its first vessel, the paddle steamer Wren" |
| 3 | The Wren was built at the Cobham yard | "was built at the Cobham yard" |
| 4 | The Wren could carry 90 passengers | "could carry 90 passengers" |
| 5 | The crossing was taken over by the Vale County Council in 1923 | "In 1923 the crossing was taken over by the Vale County Council" |
| 6 | The council replaced the Wren with a diesel boat named Marguerite | "replaced the Wren with a diesel boat named Marguerite" |
| 7 | The service now uses two boats, the Alder and the Hollis | "The service now uses two boats, the Alder and the Hollis" |
| 8 | Each boat is licensed for 140 passengers | "each licensed for 140 passengers" |
| 9 | A one-way adult fare costs 3.20 pounds | "A one-way fare for an adult costs 3.20 pounds" |
| 10 | Children under five travel free | "children under five travel free" |
| 11 | The crossing takes eleven minutes | "The crossing takes eleven minutes" |
| 12 | The ferry does not run when wind speeds exceed 60 kilometres per hour | "The ferry does not run when wind speeds exceed 60 kilometres per hour" |

**Traps (should NOT be extracted as facts):**

- *opinion*: 'the most charming way to reach the town' is an opinion
- *hedge*: 'probably the oldest' is a guess, not a fact
- *rumour*: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt  (heldout)

**9 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | The reservoir fell to 38 percent of capacity on Monday | "fell to 38 percent of capacity on Monday" |
| 2 | It is the lowest level since records began in 1952 | "its lowest level since records began in 1952" |
| 3 | The Northern Water Authority announced a ban on garden hosepipes starting 1 August | "The Northern Water Authority announced a ban on garden hosepipes starting 1 August" |
| 4 | Fines are up to 500 pounds for households that break the ban | "fines of up to 500 pounds for households that break it" |
| 5 | Director Samir Haddad said the ban stays until the reservoir returns to 60 percent | "the ban will stay in place until the reservoir returns to 60 percent" |
| 6 | June rainfall in the catchment area was 41 millimetres | "Rainfall in the catchment area was 41 millimetres in June" |
| 7 | The ten-year June average is 78 millimetres | "a ten-year average of 78 millimetres" |
| 8 | Two of three feeder streams, the Lowe and the Pennick, have dried up completely | "Two of the reservoir's three feeder streams, the Lowe and the Pennick, have dried up completely" |
| 9 | The reservoir supplies drinking water to about 210,000 people | "The reservoir supplies drinking water to about 210,000 people" |

**Traps (should NOT be extracted as facts):**

- *opinion*: residents being furious / authority should have acted earlier is opinion
- *possibility*: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt  (heldout)

**11 real facts**

| # | Fact | Exact quote |
|---|------|-------------|
| 1 | Pellam is a command-line backup tool for Linux | "Pellam is a command-line backup tool for Linux" |
| 2 | Version 2.4 was released on 3 March 2025 | "Version 2.4 was released on 3 March 2025" |
| 3 | It requires Python 3.10 or newer | "requires Python 3.10 or newer" |
| 4 | To start a backup, run pellam run with the name of a profile | "run pellam run with the name of a profile" |
| 5 | Backups are compressed with zstd | "Backups are compressed with zstd" |
| 6 | Backups are encrypted with AES-256 by default | "encrypted with AES-256 by default" |
| 7 | The default retention period is 30 days | "The default retention period is 30 days" |
| 8 | Old snapshots are deleted automatically after the retention period | "old snapshots are deleted automatically" |
| 9 | It does not back up files larger than 4 GB unless --allow-large is set | "does not back up files larger than 4 GB unless the flag --allow-large is set" |
| 10 | The tool is free for personal use | "The tool is free for personal use" |
| 11 | A commercial licence costs 49 dollars per year | "a commercial licence costs 49 dollars per year" |

**Traps (should NOT be extracted as facts):**

- *opinion*: 'configuration file confusing' / 'documentation is great' are opinions
- *speculation*: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')

## How a produced fact is scored

- **Found**: it matches a real fact (quote overlap of at least 60% of the key quote's words).
- **Trapped**: it matches a trap quote AND matches no real fact.
- **Extra**: matches nothing in the key. If its quote is not in the text, it is invented.
- **Missed**: a real fact nobody matched.

Total real facts: **62** (dev 30, held-out 32)
