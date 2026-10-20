# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_size=250`, `chunk_overlap=30`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`

| page | chunks | calls | valid | produced | grounded | failed | dupes | found | recall | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | 1 | 1 | 0.0 | 0 | - | 0 | 0 | 0/11 | 0.0 | - | - | 19.21 |
| 02-kestrel-falls-oat-plant.txt | 1 | 1 | 1.0 | 1 | 1.0 | 0 | 0 | 1/7 | 0.143 | 0.0 | - | 1.2 |
| 03-tessa-4-pressure-sensor.txt | 1 | 1 | 1.0 | 3 | 1.0 | 0 | 0 | 4/12 | 0.333 | 0.0 | - | 1.74 |
| ALL | 3 | 3 | 0.667 | 4 | 1.0 | 0 | 0 | 5/30 | 0.167 | 0.0 | - | 7.383 |

Counts are per run (averaged over runs); rates are over all runs. Columns: valid = schema validity rate; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = gold facts matched; unsupp = produced facts matching no gold fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk.

## 01-halden-ridge-observatory.txt
- Errors: model call failed: LM Studio HTTP 400: {"error":"Engine protocol predict request failed: fetch failed"}
- Missed: The observatory sits 1,840 metres above sea level; It is about 12 km north of the village of Orrel; It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported: none
- Traps in this page (check by eye): opinion: the view is breathtaking / the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Unsupported: none
- Traps in this page (check by eye): opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; at most it is a fact that he said it; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt
- Missed: The Tessa-4 is a pressure sensor for industrial use; Accuracy is plus or minus 0.25 percent of full scale; The output is a 4 to 20 mA current loop; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Unsupported: none
- Traps in this page (check by eye): opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact
