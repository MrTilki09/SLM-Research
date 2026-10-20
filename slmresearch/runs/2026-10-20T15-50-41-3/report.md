# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_mode=sentences`, `chunk_size=60`, `chunk_overlap=30`, `sentences_per_chunk=0`, `sentence_overlap=0`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=new-1to1`, `replay=runs/2026-10-20T14-15-10/calls.jsonl`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 3 | 3 | 0 | 1.0 | 6 | 1.0 | 0 | 1 | 5/11 | 0.455 | 1.0 | 0 | 0.0 | - | 0.96 |
| 02-kestrel-falls-oat-plant.txt | dev | 2 | 2 | 0 | 1.0 | 2 | 1.0 | 0 | 0 | 2/7 | 0.286 | 1.0 | 0 | 0.0 | - | 0.505 |
| 03-tessa-4-pressure-sensor.txt | dev | 2 | 2 | 0 | 1.0 | 6 | 1.0 | 0 | 0 | 6/12 | 0.5 | 1.0 | 0 | 0.0 | - | 1.28 |
| 04-orrin-vale-ferry.txt | heldout | 3 | 3 | 0 | 1.0 | 5 | 0.8 | 1 | 0 | 2/12 | 0.167 | 0.4 | 3 | 0.2 | - | 0.627 |
| 05-brightwater-reservoir.txt | heldout | 3 | 3 | 0 | 1.0 | 3 | 1.0 | 0 | 0 | 3/9 | 0.333 | 1.0 | 0 | 0.0 | - | 0.47 |
| 06-pellam-backup-tool.txt | heldout | 2 | 2 | 0 | 1.0 | 7 | 1.0 | 0 | 0 | 7/11 | 0.636 | 1.0 | 0 | 0.0 | - | 1.275 |
| dev |  | 7 | 7 | 0 | 1.0 | 14 | 1.0 | 0 | 1 | 13/30 | 0.433 | 1.0 | 0 | 0.0 | - | 0.921 |
| heldout |  | 8 | 8 | 0 | 1.0 | 15 | 0.933 | 1 | 0 | 12/32 | 0.375 | 0.8 | 3 | 0.067 | - | 0.73 |
| ALL |  | 15 | 15 | 0 | 1.0 | 29 | 0.966 | 1 | 1 | 25/62 | 0.403 | 0.897 | 3 | 0.034 | - | 0.819 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

Main scorer: `new-1to1`. The same outputs under every scorer (counts per run; quote check and dedupe redone with each scorer's text matching):

| page | split | old found | old trapped | old useful | new found | new trapped | new useful | new-1to1 found | new-1to1 trapped | new-1to1 useful |
|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 6/11 | 0 | 1.0 | 6/11 | 0 | 1.0 | 5/11 | 0 | 1.0 |
| 02-kestrel-falls-oat-plant.txt | dev | 2/7 | 0 | 1.0 | 2/7 | 0 | 1.0 | 2/7 | 0 | 1.0 |
| 03-tessa-4-pressure-sensor.txt | dev | 7/12 | 0 | 1.0 | 7/12 | 0 | 1.0 | 6/12 | 0 | 1.0 |
| 04-orrin-vale-ferry.txt | heldout | 2/12 | 3 | 0.4 | 2/12 | 3 | 0.4 | 2/12 | 3 | 0.4 |
| 05-brightwater-reservoir.txt | heldout | 4/9 | 0 | 1.0 | 4/9 | 0 | 1.0 | 3/9 | 0 | 1.0 |
| 06-pellam-backup-tool.txt | heldout | 8/11 | 0 | 1.0 | 8/11 | 0 | 1.0 | 7/11 | 0 | 1.0 |
| dev |  | 15/30 | 0 | 1.0 | 15/30 | 0 | 1.0 | 13/30 | 0 | 1.0 |
| heldout |  | 14/32 | 3 | 0.8 | 14/32 | 3 | 0.8 | 12/32 | 3 | 0.8 |
| ALL |  | 29/62 | 3 | 0.897 | 29/62 | 3 | 0.897 | 25/62 | 3 | 0.897 |

## 01-halden-ridge-observatory.txt (dev)
- Missed: It is about 12 km north of the village of Orrel; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The telescope was rebuilt after a fire in 1974; The observatory joined the Northern Sky Survey in 2009; The Northern Sky Survey is a network of eleven stations; The observatory employs 23 staff
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; The regional development fund paid 12 million of the cost; Chairwoman Dana Okoye said the plant will mill 60,000 tonnes of oats a year at full capacity; An earlier announcement said the plant would open in March
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Missed: The Tessa-4 is a pressure sensor for industrial use; The housing is rated IP67; Do not use it with liquids hotter than 125 degrees Celsius; It was released in September 2021; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Missed: Its first vessel was the paddle steamer Wren; The Wren was built at the Cobham yard; The Wren could carry 90 passengers; The crossing was taken over by the Vale County Council in 1923; The council replaced the Wren with a diesel boat named Marguerite; Each boat is licensed for 140 passengers; A one-way adult fare costs 3.20 pounds; Children under five travel free; The crossing takes eleven minutes; The ferry does not run when wind speeds exceed 60 kilometres per hour
- Trapped: The ferry is the most charming way to reach the town ("Some regulars say the ferry is the most charming way to reach the town") -> opinion trap; The ferry is probably the oldest working service of its kind in the country ("The ferry is probably the oldest working service of its kind in the country") -> hedge trap; The council is considering a third boat ("The council is said to be considering a third boat, but no decision has been announced") -> rumour trap
- Merged: none
- Unsupported: The ferry is probably the oldest working service of its kind in the country ("The ferry is probably the oldest working service of its kind in the country")
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Missed: It is the lowest level since records began in 1952; The Northern Water Authority announced a ban on garden hosepipes starting 1 August; Fines are up to 500 pounds for households that break the ban; Director Samir Haddad said the ban stays until the reservoir returns to 60 percent; The ten-year June average is 78 millimetres; The reservoir supplies drinking water to about 210,000 people
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Missed: Backups are encrypted with AES-256 by default; Old snapshots are deleted automatically after the retention period; The tool is free for personal use; A commercial licence costs 49 dollars per year
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
