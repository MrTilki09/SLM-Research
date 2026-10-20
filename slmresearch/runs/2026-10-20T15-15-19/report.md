# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_mode=sentences`, `chunk_size=200`, `chunk_overlap=30`, `sentences_per_chunk=3`, `sentence_overlap=0`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=new`, `replay=`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 3 | 3 | 0 | 1.0 | 6 | 1.0 | 0 | 0 | 6/11 | 0.545 | 1.0 | 0 | 0.0 | - | 0.817 |
| 02-kestrel-falls-oat-plant.txt | dev | 2 | 2 | 0 | 1.0 | 1 | 1.0 | 0 | 0 | 1/7 | 0.143 | 1.0 | 0 | 0.0 | - | 0.265 |
| 03-tessa-4-pressure-sensor.txt | dev | 3 | 3 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 2/12 | 0.167 | 1.0 | 0 | 0.0 | - | 0.287 |
| 04-orrin-vale-ferry.txt | heldout | 3 | 3 | 0 | 1.0 | 6 | 1.0 | 0 | 0 | 5/12 | 0.417 | 0.833 | 1 | 0.0 | - | 0.633 |
| 05-brightwater-reservoir.txt | heldout | 3 | 3 | 0 | 1.0 | 3 | 1.0 | 0 | 0 | 3/9 | 0.333 | 1.0 | 0 | 0.0 | - | 0.403 |
| 06-pellam-backup-tool.txt | heldout | 3 | 3 | 0 | 1.0 | 4 | 1.0 | 0 | 1 | 5/11 | 0.455 | 1.0 | 0 | 0.0 | - | 0.547 |
| dev |  | 8 | 8 | 0 | 1.0 | 9 | 1.0 | 0 | 0 | 9/30 | 0.3 | 1.0 | 0 | 0.0 | - | 0.48 |
| heldout |  | 9 | 9 | 0 | 1.0 | 13 | 1.0 | 0 | 1 | 13/32 | 0.406 | 0.923 | 1 | 0.0 | - | 0.528 |
| ALL |  | 17 | 17 | 0 | 1.0 | 22 | 1.0 | 0 | 1 | 22/62 | 0.355 | 0.955 | 1 | 0.0 | - | 0.505 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

## 01-halden-ridge-observatory.txt (dev)
- Missed: It is about 12 km north of the village of Orrel; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March; The delay was caused by a strike at the port of Brenmouth that held up the main roller line
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Missed: The Tessa-4 is a pressure sensor for industrial use; Accuracy is plus or minus 0.25 percent of full scale; Supply voltage is 10 to 30 volts DC; The output is a 4 to 20 mA current loop; The housing is stainless steel; The housing is rated IP67; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Missed: Its first vessel was the paddle steamer Wren; The Wren was built at the Cobham yard; The Wren could carry 90 passengers; The crossing was taken over by the Vale County Council in 1923; The council replaced the Wren with a diesel boat named Marguerite; The crossing takes eleven minutes; The ferry does not run when wind speeds exceed 60 kilometres per hour
- Trapped: The ferry is the most charming way to reach the town ("Some regulars say the ferry is the most charming way to reach the town.") -> opinion trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Missed: It is the lowest level since records began in 1952; The Northern Water Authority announced a ban on garden hosepipes starting 1 August; Fines are up to 500 pounds for households that break the ban; Director Samir Haddad said the ban stays until the reservoir returns to 60 percent; The ten-year June average is 78 millimetres; The reservoir supplies drinking water to about 210,000 people
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Missed: Pellam is a command-line backup tool for Linux; It requires Python 3.10 or newer; To start a backup, run pellam run with the name of a profile; It does not back up files larger than 4 GB unless --allow-large is set; The tool is free for personal use; A commercial licence costs 49 dollars per year
- Trapped: none
- Merged: Backups are compressed with zstd: 1 fact -> 2 key facts (Backups are compressed with zstd; Backups are encrypted with AES-256 by default); The default retention period is 30 days: 1 fact -> 2 key facts (The default retention period is 30 days; Old snapshots are deleted automatically after the retention period)
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
