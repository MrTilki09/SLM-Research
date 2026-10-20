# Evaluation report

Settings: `model=qwen2.5-3b-instruct`, `temperature=0`, `job=label_clauses`, `baseline=`, `chunk_mode=clauses`, `chunk_size=250`, `chunk_overlap=30`, `sentences_per_chunk=0`, `sentence_overlap=0`, `no_chunking=False`, `votes=1`, `runs=1`, `match_threshold=0.6`, `scorer=new-1to1`, `replay=`

| page | split | chunks | calls | errors | valid | produced | grounded | failed | dupes | found | recall | useful | trapped | unsupp | agree | s/chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.tx | dev | 15 | 15 | 0 | 1.0 | 12 | 1.0 | 0 | 0 | 11/11 | 1.0 | 0.917 | 0 | 0.0 | - | 0.111 |
| 02-kestrel-falls-oat-plant.txt | dev | 9 | 9 | 0 | 1.0 | 7 | 1.0 | 0 | 0 | 7/7 | 1.0 | 1.0 | 0 | 0.0 | - | 0.082 |
| 03-tessa-4-pressure-sensor.txt | dev | 14 | 14 | 0 | 1.0 | 13 | 1.0 | 0 | 0 | 12/12 | 1.0 | 0.923 | 0 | 0.0 | - | 0.076 |
| 04-orrin-vale-ferry.txt | heldout | 19 | 19 | 0 | 1.0 | 14 | 1.0 | 0 | 0 | 11/12 | 0.917 | 0.786 | 0 | 0.0 | - | 0.081 |
| 05-brightwater-reservoir.txt | heldout | 15 | 15 | 0 | 1.0 | 11 | 1.0 | 0 | 0 | 8/9 | 0.889 | 0.727 | 0 | 0.0 | - | 0.079 |
| 06-pellam-backup-tool.txt | heldout | 16 | 16 | 0 | 1.0 | 9 | 1.0 | 0 | 0 | 9/11 | 0.818 | 1.0 | 0 | 0.0 | - | 0.084 |
| dev |  | 38 | 38 | 0 | 1.0 | 32 | 1.0 | 0 | 0 | 30/30 | 1.0 | 0.938 | 0 | 0.0 | - | 0.091 |
| heldout |  | 50 | 50 | 0 | 1.0 | 34 | 1.0 | 0 | 0 | 28/32 | 0.875 | 0.824 | 0 | 0.0 | - | 0.081 |
| ALL |  | 88 | 88 | 0 | 1.0 | 66 | 1.0 | 0 | 0 | 58/62 | 0.935 | 0.879 | 0 | 0.0 | - | 0.086 |

Counts are per run (averaged over runs); rates are over all runs. Columns: errors = model calls that failed on the server side, with no output (left out of validity); valid = schema validity rate of the outputs that came back; grounded = produced facts whose quote is in the chunk; failed = facts dropped by checks; dupes = duplicates removed; found = key facts matched by a kept fact; useful = produced facts matching at least one key fact; trapped = produced facts whose quote matches a trap quote and no key fact; unsupp = produced facts matching no key fact and not quoted from the page; agree = share of facts present in every run; s/chunk = model seconds per chunk. Rows dev / heldout / ALL are subtotals.

Main scorer: `new-1to1`. The same outputs under every scorer (counts per run; quote check and dedupe redone with each scorer's text matching):

| page | split | old found | old trapped | old useful | new found | new trapped | new useful | new-1to1 found | new-1to1 trapped | new-1to1 useful |
|---|---|---|---|---|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 11/11 | 0 | 0.917 | 11/11 | 0 | 0.917 | 11/11 | 0 | 0.917 |
| 02-kestrel-falls-oat-plant.txt | dev | 7/7 | 0 | 1.0 | 7/7 | 0 | 1.0 | 7/7 | 0 | 1.0 |
| 03-tessa-4-pressure-sensor.txt | dev | 12/12 | 0 | 0.923 | 12/12 | 0 | 0.923 | 12/12 | 0 | 0.923 |
| 04-orrin-vale-ferry.txt | heldout | 11/12 | 0 | 0.786 | 11/12 | 0 | 0.786 | 11/12 | 0 | 0.786 |
| 05-brightwater-reservoir.txt | heldout | 8/9 | 0 | 0.727 | 8/9 | 0 | 0.727 | 8/9 | 0 | 0.727 |
| 06-pellam-backup-tool.txt | heldout | 9/11 | 0 | 1.0 | 9/11 | 0 | 1.0 | 9/11 | 0 | 1.0 |
| dev |  | 30/30 | 0 | 0.938 | 30/30 | 0 | 0.938 | 30/30 | 0 | 0.938 |
| heldout |  | 28/32 | 0 | 0.824 | 28/32 | 0 | 0.824 | 28/32 | 0 | 0.824 |
| ALL |  | 58/62 | 0 | 0.879 | 58/62 | 0 | 0.879 | 58/62 | 0 | 0.879 |

| page | split | clauses | real facts dropped | trap clauses | traps kept |
|---|---|---|---|---|---|
| 01-halden-ridge-observatory.txt | dev | 15 | 0 | 3 | 0 |
| 02-kestrel-falls-oat-plant.txt | dev | 9 | 0 | 2 | 0 |
| 03-tessa-4-pressure-sensor.txt | dev | 14 | 0 | 1 | 0 |
| 04-orrin-vale-ferry.txt | heldout | 19 | 0 | 3 | 0 |
| 05-brightwater-reservoir.txt | heldout | 15 | 0 | 2 | 0 |
| 06-pellam-backup-tool.txt | heldout | 16 | 2 | 1 | 0 |
| dev |  | 38 | 0 | 6 | 0 |
| heldout |  | 50 | 2 | 6 | 0 |
| ALL |  | 88 | 2 | 12 | 0 |

## 01-halden-ridge-observatory.txt (dev)
- Labels: fact 12, opinion_or_hedge 3
- Real facts dropped: none
- Traps kept: none
- Traps removed: Many visitors find the view breathtaking -> opinion_or_hedge; and the cafe is widely considered the best in the region. -> opinion_or_hedge; though a planned expansion could raise that number. -> opinion_or_hedge
- Missed: none
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: the view is breathtaking; opinion: the cafe is the best in the region; speculation: an expansion will raise staff numbers (text only says 'could')

## 02-kestrel-falls-oat-plant.txt (dev)
- Labels: fact 7, opinion_or_hedge 2
- Real facts dropped: none
- Traps kept: none
- Traps removed: Local resident Tom Bellweather called the project "a gamble nobody asked for." -> opinion_or_hedge; Rumours that a second plant will be built in Dunmere have not been confirmed by the co-op. -> opinion_or_hedge
- Missed: none
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: Tom Bellweather's 'a gamble nobody asked for' is an opinion; rumour: A second plant in Dunmere is NOT a fact; only 'the rumour is unconfirmed' is stated

## 03-tessa-4-pressure-sensor.txt (dev)
- Labels: fact 13, opinion_or_hedge 1
- Real facts dropped: none
- Traps kept: none
- Traps removed: Our engineers love how easy it is to install. -> opinion_or_hedge
- Missed: none
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'Our engineers love how easy it is to install' is marketing opinion, not a fact

## 04-orrin-vale-ferry.txt (heldout)
- Labels: fact 14, not_a_claim 1, opinion_or_hedge 4
- Real facts dropped: none
- Traps kept: none
- Traps removed: Some regulars say the ferry is the most charming way to reach the town -> opinion_or_hedge; and it is probably the oldest working service of its kind in the country. -> opinion_or_hedge; The council is said to be considering a third boat -> opinion_or_hedge
- Missed: Its first vessel was the paddle steamer Wren
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'the most charming way to reach the town' is an opinion; hedge: 'probably the oldest' is a guess, not a fact; rumour: A third boat is NOT a fact; only 'said to be considering, no decision' is stated

## 05-brightwater-reservoir.txt (heldout)
- Labels: fact 11, not_a_claim 1, opinion_or_hedge 3
- Real facts dropped: none
- Traps kept: none
- Traps removed: and many believe the authority should have acted months ago. -> opinion_or_hedge; The authority may also restrict car washing if levels keep falling. -> opinion_or_hedge
- Missed: Two of three feeder streams, the Lowe and the Pennick, have dried up completely
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: residents being furious / authority should have acted earlier is opinion; possibility: car-washing restrictions are only a possibility ('may')

## 06-pellam-backup-tool.txt (heldout)
- Labels: fact 9, opinion_or_hedge 7
- Real facts dropped: run pellam run with the name of a profile. -> opinion_or_hedge; and a commercial licence costs 49 dollars per year. -> opinion_or_hedge
- Traps kept: none
- Traps removed: Many users find the configuration file confusing -> opinion_or_hedge
- Missed: To start a backup, run pellam run with the name of a profile; A commercial licence costs 49 dollars per year
- Trapped: none
- Merged: none
- Unsupported: none
- Traps in this page: opinion: 'configuration file confusing' / 'documentation is great' are opinions; speculation: A Windows version is NOT a fact ('may arrive', 'nothing has been decided')
