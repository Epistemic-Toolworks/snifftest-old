---
title: Real results to try
audience: Anyone who wants to test the page on published results
summary: Where published results and boundary files can be downloaded, what to expect in them, and whose terms apply.
order: 9
---

# Real results to try

This document is for anyone who wants to test the page on published results. It answers: where can real results be downloaded, and what should I expect in them?

This repository holds no real results. It holds made-up files only: the practice vote in `examples/` and the test files in `tests/corpus/`. Published results of real votes belong to their publishers and are not kept here.

These are some of the published results used to test SNIFFTEST. Most are among the 116 votes in `app/reference.json`; [Limits](LIMITS.md#the-yardsticks-and-what-they-are-not) says what the 116 are. Maricopa County is not one of them. Each address is the one the file was fetched from, between November 13 and December 4, 2026. They have not been checked since, and publishers move and replace their files.

## Votes with several questions

| Vote | Published by | Where |
|---|---|---|
| Alberta referendum, October 19, 2026: ten questions, by voting area | Elections Alberta | <https://officialresults.elections.ab.ca> |
| Switzerland, federal vote of November 29, 2026: four proposals, by commune | Federal Statistical Office | <https://ogd-static.voteinfo-app.ch/v1/ogd/sd-t-17-02-20261129-eidgAbstimmung.json> |
| Taiwan, referendums of November 24, 2018 and of December 18, 2021, by polling station | Central Election Commission | <https://web.cec.gov.tw> (the per-station workbooks are in the referendum archive, not on the first page) |
| Poland, referendum of September 6, 2015 | National Electoral Commission | <https://referendum2015.pkw.gov.pl> |
| Poland, referendum of October 15, 2023 | National Electoral Commission | <https://referendum2023.pkw.gov.pl> |
| Hungary, referendum of April 3, 2022, by polling station | National Election Office | <https://www.valasztas.hu> |
| Slovakia, referendum of February 7, 2015, by electoral ward | Statistical Office of the Slovak Republic | <https://volby.statistics.sk/ref/ref2015/en/tab05.html> |
| Slovenia, four referendums of October 11, 2026, by polling place | State Election Commission | <https://volitve.dvk-rs.si> (one set of files for each referendum) |
| Massachusetts, five ballot questions of November 5, 2024, by precinct | Secretary of the Commonwealth | <https://electionstats.state.ma.us/ballot_questions/search/year_from:2024/year_to:2024> |
| California, ten propositions of November 5, 2024, by precinct | The state's counties, compiled by the MIT Election Data and Science Lab | <https://github.com/MEDSL/2024-elections-official> |
| Maricopa County, Arizona, 63 Yes/No contests of November 8, 2022, by precinct | The county, compiled by the MIT Election Data and Science Lab | <https://github.com/MEDSL/2022-elections-official> |

Some of these sites turn away automated downloads. Fetch those by hand in a browser.

## For the map

| Boundaries | Published by | Where |
|---|---|---|
| Alberta voting areas, 2026: a zipped shapefile | Elections Alberta | <https://www.elections.ab.ca> |
| Swiss communes, edition 2025: a zip that holds GeoJSON among other layers | Federal Statistical Office | <https://statistik.admin.ch/en/asset/34367751> |
| Maricopa County voting precincts, 2022 to 2025: GeoJSON | Maricopa County | <https://www.arcgis.com/home/item.html?id=7d09ef3de321489cbd8d47a416fca54b> |

The Swiss results use the communes of January 1, 2026, and the newest boundaries found were those of 2025. Communes that merged in between do not match, which is the ordinary state of a map file: see [Preparing your map](PREPARING_YOUR_MAP.md).

## Other kinds of vote

The four other kinds of vote were measured on five published elections: France 2022 and Poland 2025 (two rounds), Poland 2023 (several contests), the Netherlands 2023 (party lists) and Germany 2025 (two votes). `study/download.sh` holds the addresses and fetches the files. [Limits](LIMITS.md#the-four-other-kinds-of-vote) has the rates.

The page's own reader has not read these national files. See [The results file](INPUT.md) for the layout the page reads.

## Contests between two parties

The check has not been tested on these, so the page marks nothing on them. They are useful for seeing how the page says so.

| Vote | Published by | Where |
|---|---|---|
| Arizona and Georgia, statewide races of November 8, 2022, by precinct | The states' counties, compiled by the MIT Election Data and Science Lab | <https://github.com/MEDSL/2022-elections-official> |

## Getting a file into shape

Most of these do not arrive as one row for each poll. Some come as a file for each district, some as one row for each answer, some as old Excel files.

The page reads many such layouts as they are. [Your files](FILES.md) lists them.

`tools/make_samples.py` is the script that converted the files above into one layout, for the tests. It works from copies already on disk, and with `--download` it also fetches boundary files. It changes no number. Where it leaves a row out, such as an empty one, it says so in a note beside the file.

Two things to expect in real files:

- Votes cast by mail or abroad are often published only in district totals. The polls in the file then add up to less than the official result, and that is not a fault in the file.
- Some polls are in the file with zero votes on every question. The published files do not say why. The page counts them and does not check them.

## Terms

Each publisher sets its own terms for its files. Read them before sharing a results file, a report or a picture made from it. The MIT licence covers this software, not the results anyone loads into it.
