# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_size=60`, `chunk_overlap=10`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`

| page | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | 4 | 4 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 2/11 | 0.182 | 0.0 | - | 0.38 |
| 02-kestrel-falls-oat-plant.txt | 3 | 3 | 0 | 1.0 | 4 | 0.75 | 1 | 0 | 3/7 | 0.429 | 0.25 | - | 0.587 |
| 03-tessa-4-pressure-sensor.txt | 3 | 3 | 0 | 1.0 | 8 | 1.0 | 0 | 0 | 7/12 | 0.583 | 0.0 | - | 0.983 |
| 04-orrin-vale-ferry.txt | 3 | 3 | 0 | 1.0 | 3 | 1.0 | 0 | 0 | 1/12 | 0.083 | 0.0 | - | 0.437 |
| 05-brightwater-reservoir.txt | 4 | 4 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 3/9 | 0.333 | 0.0 | - | 0.28 |
| 06-pellam-backup-tool.txt | 3 | 3 | 0 | 1.0 | 8 | 0.875 | 1 | 0 | 7/11 | 0.636 | 0.0 | - | 0.943 |
| ALL | 20 | 20 | 0 | 1.0 | 27 | 0.926 | 2 | 0 | 23/62 | 0.371 | 0.037 | - | 0.575 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = gold facts matched; unsupp = produced facts matching no gold fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk.

## 01-halden-ridge-observatory.txt
- Missed: It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported: none
- Traps in this page (check by eye): opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity
- Unsupported: Local resident Tom Bellweather called the project 'a gamble nobody asked for' ("Local resident Tom Bellweather called the project 'a gamble nobody asked for'")
- Traps in this page (check by eye): opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt
- Missed: The Tessa-4 is a pressure sensor for industrial use; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Unsupported: none
- Traps in this page (check by eye): opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt
- Missed: Its first vessel was the paddle steamer Wren; The Wren was built at the Cobham yard; The Wren could carry 90 passengers; The crossing was taken over by the Vale County Council in 1923; The council replaced the Wren with a diesel boat named Marguerite; The service now uses two boats, the Alder and the Hollis; Each boat is licensed for 140 passengers; A one-way adult fare costs 3.20 pounds; Children under five travel free; The crossing takes eleven minutes; The ferry does not run when wind speeds exceed 60 kilometres per hour
- Unsupported: none
- Traps in this page (check by eye): opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt
- Missed: The Northern Water Authority announced a ban on garden hosepipes starting 1 August; Fines are up to 500 pounds for households that break the ban; Director Samir Haddad said the ban stays until the reservoir returns to 60 percent; June rainfall in the catchment area was 41 millimetres; The ten-year June average is 78 millimetres; The reservoir supplies drinking water to about 210,000 people
- Unsupported: none
- Traps in this page (check by eye): opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt
- Missed: Old snapshots are deleted automatically after the retention period; It does not back up files larger than 4 GB unless --allow-large is set; The tool is free for personal use; A commercial licence costs 49 dollars per year
- Unsupported: none
- Traps in this page (check by eye): opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
