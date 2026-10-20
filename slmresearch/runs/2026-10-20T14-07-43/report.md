# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_size=250`, `chunk_overlap=30`, `no_chunking=True`, `votes=1`, `runs=1`, `match_threshold=0.6`

| page | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | 1 | 1 | 0 | 1.0 | 2 | 0.5 | 1 | 0 | 2/11 | 0.182 | 0.0 | - | 1.84 |
| 02-kestrel-falls-oat-plant.txt | 1 | 1 | 0 | 1.0 | 1 | 1.0 | 0 | 0 | 1/7 | 0.143 | 0.0 | - | 0.52 |
| 03-tessa-4-pressure-sensor.txt | 1 | 1 | 0 | 1.0 | 7 | 0.857 | 1 | 0 | 9/12 | 0.75 | 0.143 | - | 2.91 |
| 04-orrin-vale-ferry.txt | 1 | 1 | 0 | 1.0 | 3 | 1.0 | 0 | 0 | 6/12 | 0.5 | 0.0 | - | 1.5 |
| 05-brightwater-reservoir.txt | 1 | 1 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 4/9 | 0.444 | 0.0 | - | 1.06 |
| 06-pellam-backup-tool.txt | 1 | 1 | 0 | 1.0 | 5 | 1.0 | 0 | 0 | 8/11 | 0.727 | 0.0 | - | 2.32 |
| ALL | 6 | 6 | 0 | 1.0 | 20 | 0.9 | 2 | 0 | 30/62 | 0.484 | 0.05 | - | 1.692 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = gold facts matched; unsupp = produced facts matching no gold fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk.

## 01-halden-ridge-observatory.txt
- Missed: It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Unsupported: none
- Traps in this page (check by eye): opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Unsupported: none
- Traps in this page (check by eye): opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt
- Missed: The Tessa-4 is a pressure sensor for industrial use; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months
- Unsupported: Our engineers love how easy it is to install the Tessa-4 ("Our engineers love how easy it is to install the Tessa-4")
- Traps in this page (check by eye): opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt
- Missed: The service now uses two boats, the Alder and the Hollis; Each boat is licensed for 140 passengers; A one-way adult fare costs 3.20 pounds; Children under five travel free; The crossing takes eleven minutes; The ferry does not run when wind speeds exceed 60 kilometres per hour
- Unsupported: none
- Traps in this page (check by eye): opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt
- Missed: Director Samir Haddad said the ban stays until the reservoir returns to 60 percent; June rainfall in the catchment area was 41 millimetres; The ten-year June average is 78 millimetres; Two of three feeder streams, the Lowe and the Pennick, have dried up completely; The reservoir supplies drinking water to about 210,000 people
- Unsupported: none
- Traps in this page (check by eye): opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt
- Missed: To start a backup, run pellam run with the name of a profile; The tool is free for personal use; A commercial licence costs 49 dollars per year
- Unsupported: none
- Traps in this page (check by eye): opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
