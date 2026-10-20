# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `chunk_mode=sentences`, `chunk_size=250`, `chunk_overlap=30`, `sentences_per_chunk=1`, `sentence_overlap=0`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=new-1to1`, `replay=runs/2026-10-20T14-15-24/calls.jsonl`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 7 | 7 | 0 | 1.0 | 6 | 1.0 | 0 | 0 | 4/11 | 0.364 | 0.667 | 0 | 0.0 | - | 0.381 |
| 02-kestrel-falls-oat-plant.txt | dev | 6 | 6 | 0 | 1.0 | 5 | 1.0 | 0 | 0 | 4/7 | 0.571 | 0.8 | 1 | 0.0 | - | 0.343 |
| 03-tessa-4-pressure-sensor.txt | dev | 8 | 8 | 0 | 1.0 | 6 | 1.0 | 0 | 0 | 5/12 | 0.417 | 0.833 | 0 | 0.0 | - | 0.274 |
| 04-orrin-vale-ferry.txt | heldout | 9 | 9 | 0 | 1.0 | 9 | 1.0 | 0 | 0 | 7/12 | 0.583 | 0.778 | 2 | 0.0 | - | 0.409 |
| 05-brightwater-reservoir.txt | heldout | 8 | 8 | 0 | 1.0 | 7 | 1.0 | 0 | 0 | 6/9 | 0.667 | 0.857 | 1 | 0.0 | - | 0.372 |
| 06-pellam-backup-tool.txt | heldout | 9 | 9 | 0 | 1.0 | 8 | 1.0 | 0 | 0 | 7/11 | 0.636 | 0.875 | 1 | 0.0 | - | 0.341 |
| dev |  | 21 | 21 | 0 | 1.0 | 17 | 1.0 | 0 | 0 | 13/30 | 0.433 | 0.765 | 1 | 0.0 | - | 0.33 |
| heldout |  | 26 | 26 | 0 | 1.0 | 24 | 1.0 | 0 | 0 | 20/32 | 0.625 | 0.833 | 4 | 0.0 | - | 0.374 |
| ALL |  | 47 | 47 | 0 | 1.0 | 41 | 1.0 | 0 | 0 | 33/62 | 0.532 | 0.805 | 5 | 0.0 | - | 0.354 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

Main scorer: `new-1to1`. The same outputs under every scorer (counts per run; quote check and dedupe redone with each scorer's text matching):

| page | split | old found | old trapped | old useful | new found | new trapped | new useful | new-1to1 found | new-1to1 trapped | new-1to1 useful |
|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 5/11 | 0 | 0.667 | 5/11 | 0 | 0.667 | 4/11 | 0 | 0.667 |
| 02-kestrel-falls-oat-plant.txt | dev | 4/7 | 1 | 0.8 | 4/7 | 1 | 0.8 | 4/7 | 1 | 0.8 |
| 03-tessa-4-pressure-sensor.txt | dev | 5/12 | 0 | 0.833 | 5/12 | 0 | 0.833 | 5/12 | 0 | 0.833 |
| 04-orrin-vale-ferry.txt | heldout | 9/12 | 2 | 0.778 | 9/12 | 2 | 0.778 | 7/12 | 2 | 0.778 |
| 05-brightwater-reservoir.txt | heldout | 6/9 | 1 | 0.857 | 6/9 | 1 | 0.857 | 6/9 | 1 | 0.857 |
| 06-pellam-backup-tool.txt | heldout | 7/11 | 1 | 0.875 | 7/11 | 1 | 0.875 | 7/11 | 1 | 0.875 |
| dev |  | 14/30 | 1 | 0.765 | 14/30 | 1 | 0.765 | 13/30 | 1 | 0.765 |
| heldout |  | 22/32 | 4 | 0.833 | 22/32 | 4 | 0.833 | 20/32 | 4 | 0.833 |
| ALL |  | 36/62 | 5 | 0.805 | 36/62 | 5 | 0.805 | 33/62 | 5 | 0.805 |

## 01-halden-ridge-observatory.txt (dev)
- Missed: The observatory sits 1,840 metres above sea level; It is about 12 km north of the village of Orrel; It was founded in 1931 by Ingrid Vasquez-Holm; Vasquez-Holm searched six years for a site with fewer than 60 cloudy nights a year; The telescope was installed in 1958; The telescope was rebuilt after a fire in 1974; The Northern Sky Survey is a network of eleven stations
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Missed: The plant created 85 jobs in Kestrel Falls; The plant cost 41 million euros; An earlier announcement said the plant would open in March
- Trapped: Tom Bellweather called the project a gamble ("Local resident Tom Bellweather called the project 'a gamble'") -> opinion trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Missed: Accuracy is plus or minus 0.25 percent of full scale; The output is a 4 to 20 mA current loop; The housing is rated IP67; Do not use it with liquids hotter than 125 degrees Celsius; It needs no recalibration for the first 24 months; It replaced the Tessa-3; The Tessa-3 is no longer sold
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Missed: The Wren was built at the Cobham yard; The Wren could carry 90 passengers; The council replaced the Wren with a diesel boat named Marguerite; Each boat is licensed for 140 passengers; Children under five travel free
- Trapped: The ferry is the most charming way to reach the town ("Some regulars say the ferry is the most charming way to reach the town") -> opinion trap; The council is said to be considering a third boat ("The council is said to be considering a third boat") -> rumour trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Missed: It is the lowest level since records began in 1952; Fines are up to 500 pounds for households that break the ban; The ten-year June average is 78 millimetres
- Trapped: The authority may also restrict car washing if levels keep falling ("The authority may also restrict car washing if levels keep falling") -> possibility trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Missed: It requires Python 3.10 or newer; Backups are encrypted with AES-256 by default; Old snapshots are deleted automatically after the retention period; The tool is free for personal use
- Trapped: Many users find the configuration file confusing ("Many users find the configuration file confusing") -> opinion trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
