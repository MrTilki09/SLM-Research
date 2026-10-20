# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_mode=words`, `chunk_size=250`, `chunk_overlap=30`, `sentences_per_chunk=0`, `sentence_overlap=0`, `no_chunking=True`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=old`, `replay=runs/2026-10-20T14-07-43/calls.jsonl`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 1 | 1 | 0 | 1.0 | 2 | 0.5 | 1 | 0 | 2/11 | 0.182 | 1.0 | 0 | 0.0 | - | 1.84 |
| 02-kestrel-falls-oat-plant.txt | dev | 1 | 1 | 0 | 1.0 | 1 | 1.0 | 0 | 0 | 1/7 | 0.143 | 1.0 | 0 | 0.0 | - | 0.52 |
| 03-tessa-4-pressure-sensor.txt | dev | 1 | 1 | 0 | 1.0 | 7 | 0.857 | 1 | 0 | 9/12 | 0.75 | 0.857 | 1 | 0.143 | - | 2.91 |
| 04-orrin-vale-ferry.txt | heldout | 1 | 1 | 0 | 1.0 | 3 | 1.0 | 0 | 0 | 6/12 | 0.5 | 1.0 | 0 | 0.0 | - | 1.5 |
| 05-brightwater-reservoir.txt | heldout | 1 | 1 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 4/9 | 0.444 | 1.0 | 0 | 0.0 | - | 1.06 |
| 06-pellam-backup-tool.txt | heldout | 1 | 1 | 0 | 1.0 | 5 | 1.0 | 0 | 0 | 8/11 | 0.727 | 1.0 | 0 | 0.0 | - | 2.32 |
| dev |  | 3 | 3 | 0 | 1.0 | 10 | 0.8 | 2 | 0 | 12/30 | 0.4 | 0.9 | 1 | 0.1 | - | 1.757 |
| heldout |  | 3 | 3 | 0 | 1.0 | 10 | 1.0 | 0 | 0 | 18/32 | 0.562 | 1.0 | 0 | 0.0 | - | 1.627 |
| ALL |  | 6 | 6 | 0 | 1.0 | 20 | 0.9 | 2 | 0 | 30/62 | 0.484 | 0.95 | 1 | 0.05 | - | 1.692 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

## 01-halden-ridge-observatory.txt (dev)
- Missed: It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The main instrument is a 1.2-metre reflecting telescope; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff; It is closed to the public every January
- Trapped: none
- Merged: The Halden Ridge Observatory sits on a granite spur 1,840 metres above sea level: 1 fact -> 2 key facts (The observatory sits 1,840 metres above sea level; It is about 12 km north of the village of Orrel)
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Missed: The Tessa-4 is a pressure sensor for industrial use; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months
- Trapped: Our engineers love how easy it is to install the Tessa-4 ("Our engineers love how easy it is to install the Tessa-4") -> opinion trap
- Merged: The housing of the Tessa-4 is made of stainless steel and rated IP67: 1 fact -> 2 key facts (The housing is stainless steel; The housing is rated IP67); The Tessa-4 was released in September 2021 and replaced the Tessa-3: 1 fact -> 3 key facts (It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold)
- Unsupported: Our engineers love how easy it is to install the Tessa-4 ("Our engineers love how easy it is to install the Tessa-4")
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Missed: The service now uses two boats, the Alder and the Hollis; Each boat is licensed for 140 passengers; A one-way adult fare costs 3.20 pounds; Children under five travel free; The crossing takes eleven minutes; The ferry does not run when wind speeds exceed 60 kilometres per hour
- Trapped: none
- Merged: The first vessel of the Orrin Vale Ferry was a paddle steamer named Wren: 1 fact -> 3 key facts (Its first vessel was the paddle steamer Wren; The Wren was built at the Cobham yard; The Wren could carry 90 passengers); The crossing was taken over by Vale County Council in 1923: 1 fact -> 2 key facts (The crossing was taken over by the Vale County Council in 1923; The council replaced the Wren with a diesel boat named Marguerite)
- Unsupported: none
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Missed: Director Samir Haddad said the ban stays until the reservoir returns to 60 percent; June rainfall in the catchment area was 41 millimetres; The ten-year June average is 78 millimetres; Two of three feeder streams, the Lowe and the Pennick, have dried up completely; The reservoir supplies drinking water to about 210,000 people
- Trapped: none
- Merged: Brightwater Reservoir fell to 38 percent of capacity on Monday: 1 fact -> 2 key facts (The reservoir fell to 38 percent of capacity on Monday; It is the lowest level since records began in 1952); The Northern Water Authority announced a ban on garden hosepipes starting 1 August: 1 fact -> 2 key facts (The Northern Water Authority announced a ban on garden hosepipes starting 1 August; Fines are up to 500 pounds for households that break the ban)
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Missed: To start a backup, run pellam run with the name of a profile; The tool is free for personal use; A commercial licence costs 49 dollars per year
- Trapped: none
- Merged: Version 2.4 was released on 3 March 2025: 1 fact -> 2 key facts (Version 2.4 was released on 3 March 2025; It requires Python 3.10 or newer); Backups are compressed with zstd and encrypted with AES-256 by default: 1 fact -> 2 key facts (Backups are compressed with zstd; Backups are encrypted with AES-256 by default); The default retention period is 30 days, after which old snapshots are deleted automatically: 1 fact -> 4 key facts (Backups are compressed with zstd; Backups are encrypted with AES-256 by default; The default retention period is 30 days; Old snapshots are deleted automatically after the retention period)
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
