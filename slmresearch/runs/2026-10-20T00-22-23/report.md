# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_size=250`, `chunk_overlap=30`, `no_chunking=False`, `votes=1`, `runs=3`, `match_threshold=0.6`

| page | chunks | calls | valid | produced | grounded | failed | dupes | found | recall | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | 1 | 3 | 0.667 | 1.33333 | 0.5 | 0.666667 | 0 | 1.33333/11 | 0.121 | 0.0 | 0.0 | 2.107 |
| 02-kestrel-falls-oat-plant.txt | 1 | 3 | 0.667 | 0.666667 | 1.0 | 0 | 0 | 0.666667/7 | 0.095 | 0.0 | 0.0 | 6.887 |
| 03-tessa-4-pressure-sensor.txt | 1 | 3 | 0.333 | 1 | 1.0 | 0 | 0 | 1.33333/12 | 0.111 | 0.0 | 0.0 | 7.567 |
| ALL | 3 | 9 | 0.556 | 3 | 0.778 | 0.666667 | 0 | 3.33333/30 | 0.111 | 0.0 | - | 5.52 |

Counts are per run (averaged over runs); rates are over all runs. Columns: valid = schema validity rate; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = gold facts matched; unsupp = produced facts matching no gold fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk.

## 01-halden-ridge-observatory.txt
- Missed (run 1): It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported (run 1): none
- Missed (run 2): It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported (run 2): none
- Errors (run 3): model call failed: LM Studio HTTP 400: {"error":"terminated"}
- Missed (run 3): The observatory sits 1,840 metres above sea level; It is about 12 km north of the village of Orrel; It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported (run 3): none
- Traps in this page (check by eye): opinion: the view is breathtaking / the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt
- Missed (run 1): The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Unsupported (run 1): none
- Missed (run 2): The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Unsupported (run 2): none
- Errors (run 3): model call failed: LM Studio HTTP 400: {"error":"Engine protocol predict request failed: fetch failed"}
- Missed (run 3): The co-op opened a new oat-milling plant on Tuesday 14 May; The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Unsupported (run 3): none
- Traps in this page (check by eye): opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; at most it is a fact that he said it; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt
- Errors (run 1): model call failed: LM Studio HTTP 400: {"error":"terminated"}
- Missed (run 1): The Tessa-4 is a pressure sensor for industrial use; It measures from 0 to 16 bar; Accuracy is plus or minus 0.25 percent of full scale; Supply voltage is 10 to 30 volts DC; The output is a 4 to 20 mA current loop; The housing is stainless steel; The housing is rated IP67; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Unsupported (run 1): none
- Missed (run 2): The Tessa-4 is a pressure sensor for industrial use; Accuracy is plus or minus 0.25 percent of full scale; The output is a 4 to 20 mA current loop; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Unsupported (run 2): none
- Errors (run 3): model call failed: LM Studio HTTP 400: {"error":"Engine protocol predict request failed: fetch failed"}
- Missed (run 3): The Tessa-4 is a pressure sensor for industrial use; It measures from 0 to 16 bar; Accuracy is plus or minus 0.25 percent of full scale; Supply voltage is 10 to 30 volts DC; The output is a 4 to 20 mA current loop; The housing is stainless steel; The housing is rated IP67; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Unsupported (run 3): none
- Traps in this page (check by eye): opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact
