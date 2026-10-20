# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `job=label_clauses`, `baseline=every-clause`, `chunk_mode=clauses`, `chunk_size=250`, `chunk_overlap=30`, `sentences_per_chunk=0`, `sentence_overlap=0`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=new-1to1`, `replay=`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 15 | 15 | 0 | 1.0 | 15 | 1.0 | 0 | 0 | 11/11 | 1.0 | 0.733 | 3 | 0.0 | - | 0.0 |
| 02-kestrel-falls-oat-plant.txt | dev | 9 | 9 | 0 | 1.0 | 9 | 1.0 | 0 | 0 | 7/7 | 1.0 | 0.778 | 2 | 0.0 | - | 0.0 |
| 03-tessa-4-pressure-sensor.txt | dev | 14 | 14 | 0 | 1.0 | 14 | 1.0 | 0 | 0 | 12/12 | 1.0 | 0.857 | 1 | 0.0 | - | 0.0 |
| 04-orrin-vale-ferry.txt | heldout | 19 | 19 | 0 | 1.0 | 19 | 1.0 | 0 | 0 | 11/12 | 0.917 | 0.579 | 3 | 0.0 | - | 0.0 |
| 05-brightwater-reservoir.txt | heldout | 15 | 15 | 0 | 1.0 | 15 | 1.0 | 0 | 0 | 8/9 | 0.889 | 0.533 | 2 | 0.0 | - | 0.0 |
| 06-pellam-backup-tool.txt | heldout | 16 | 16 | 0 | 1.0 | 16 | 1.0 | 0 | 0 | 11/11 | 1.0 | 0.688 | 1 | 0.0 | - | 0.0 |
| dev |  | 38 | 38 | 0 | 1.0 | 38 | 1.0 | 0 | 0 | 30/30 | 1.0 | 0.789 | 6 | 0.0 | - | 0.0 |
| heldout |  | 50 | 50 | 0 | 1.0 | 50 | 1.0 | 0 | 0 | 30/32 | 0.938 | 0.6 | 6 | 0.0 | - | 0.0 |
| ALL |  | 88 | 88 | 0 | 1.0 | 88 | 1.0 | 0 | 0 | 60/62 | 0.968 | 0.682 | 12 | 0.0 | - | 0.0 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

Main scorer: `new-1to1`. The same outputs under every scorer (counts per run; quote check and dedupe redone with each scorer's text matching):

| page | split | old found | old trapped | old useful | new found | new trapped | new useful | new-1to1 found | new-1to1 trapped | new-1to1 useful |
|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 11/11 | 3 | 0.733 | 11/11 | 3 | 0.733 | 11/11 | 3 | 0.733 |
| 02-kestrel-falls-oat-plant.txt | dev | 7/7 | 2 | 0.778 | 7/7 | 2 | 0.778 | 7/7 | 2 | 0.778 |
| 03-tessa-4-pressure-sensor.txt | dev | 12/12 | 1 | 0.857 | 12/12 | 1 | 0.857 | 12/12 | 1 | 0.857 |
| 04-orrin-vale-ferry.txt | heldout | 11/12 | 3 | 0.579 | 11/12 | 3 | 0.579 | 11/12 | 3 | 0.579 |
| 05-brightwater-reservoir.txt | heldout | 8/9 | 2 | 0.533 | 8/9 | 2 | 0.533 | 8/9 | 2 | 0.533 |
| 06-pellam-backup-tool.txt | heldout | 11/11 | 1 | 0.688 | 11/11 | 1 | 0.688 | 11/11 | 1 | 0.688 |
| dev |  | 30/30 | 6 | 0.789 | 30/30 | 6 | 0.789 | 30/30 | 6 | 0.789 |
| heldout |  | 30/32 | 6 | 0.6 | 30/32 | 6 | 0.6 | 30/32 | 6 | 0.6 |
| ALL |  | 60/62 | 12 | 0.682 | 60/62 | 12 | 0.682 | 60/62 | 12 | 0.682 |

| page | split | clauses | real facts dropped | trap clauses | traps kept |
|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 15 | 0 | 3 | 3 |
| 02-kestrel-falls-oat-plant.txt | dev | 9 | 0 | 2 | 2 |
| 03-tessa-4-pressure-sensor.txt | dev | 14 | 0 | 1 | 1 |
| 04-orrin-vale-ferry.txt | heldout | 19 | 0 | 3 | 3 |
| 05-brightwater-reservoir.txt | heldout | 15 | 0 | 2 | 2 |
| 06-pellam-backup-tool.txt | heldout | 16 | 0 | 1 | 1 |
| dev |  | 38 | 0 | 6 | 6 |
| heldout |  | 50 | 0 | 6 | 6 |
| ALL |  | 88 | 0 | 12 | 12 |

## 01-halden-ridge-observatory.txt (dev)
- Labels: fact 15
- Real facts dropped: none
- Traps kept: Many visitors find the view breathtaking -> fact; and the cafe is widely considered the best in the region. -> fact; though a planned expansion could raise that number. -> fact
- Traps removed: none
- Missed: none
- Trapped: Many visitors find the view breathtaking ("Many visitors find the view breathtaking") -> opinion trap; and the cafe is widely considered the best in the region. ("and the cafe is widely considered the best in the region.") -> opinion trap; though a planned expansion could raise that number. ("though a planned expansion could raise that number.") -> speculation trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Labels: fact 9
- Real facts dropped: none
- Traps kept: Local resident Tom Bellweather called the project "a gamble nobody asked for." -> fact; Rumours that a second plant will be built in Dunmere have not been confirmed by the co-op. -> fact
- Traps removed: none
- Missed: none
- Trapped: Local resident Tom Bellweather called the project "a gamble nobody asked for." ("Local resident Tom Bellweather called the project "a gamble nobody asked for."") -> opinion trap; Rumours that a second plant will be built in Dunmere have not been confirmed by the co-op. ("Rumours that a second plant will be built in Dunmere have not been confirmed by the co-op.") -> rumour trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Labels: fact 14
- Real facts dropped: none
- Traps kept: Our engineers love how easy it is to install. -> fact
- Traps removed: none
- Missed: none
- Trapped: Our engineers love how easy it is to install. ("Our engineers love how easy it is to install.") -> opinion trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Labels: fact 19
- Real facts dropped: none
- Traps kept: Some regulars say the ferry is the most charming way to reach the town -> fact; and it is probably the oldest working service of its kind in the country. -> fact; The council is said to be considering a third boat -> fact
- Traps removed: none
- Missed: Its first vessel was the paddle steamer Wren
- Trapped: Some regulars say the ferry is the most charming way to reach the town ("Some regulars say the ferry is the most charming way to reach the town") -> opinion trap; and it is probably the oldest working service of its kind in the country. ("and it is probably the oldest working service of its kind in the country.") -> hedge trap; The council is said to be considering a third boat ("The council is said to be considering a third boat") -> rumour trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Labels: fact 15
- Real facts dropped: none
- Traps kept: and many believe the authority should have acted months ago. -> fact; The authority may also restrict car washing if levels keep falling. -> fact
- Traps removed: none
- Missed: Two of three feeder streams, the Lowe and the Pennick, have dried up completely
- Trapped: and many believe the authority should have acted months ago. ("and many believe the authority should have acted months ago.") -> opinion trap; The authority may also restrict car washing if levels keep falling. ("The authority may also restrict car washing if levels keep falling.") -> possibility trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Labels: fact 16
- Real facts dropped: none
- Traps kept: Many users find the configuration file confusing -> fact
- Traps removed: none
- Missed: none
- Trapped: Many users find the configuration file confusing ("Many users find the configuration file confusing") -> opinion trap
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
