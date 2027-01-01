---
title: Preparing your map
audience: Whoever has the file of poll boundaries
summary: What a boundary file needs, how to check that it matched the results, what the page cannot check, and how to read the flat map and the 3D height map.
order: 5
---

# Preparing your map

This document is for whoever has the file of poll boundaries. It answers: how do I get a map to match the results, and how do I read it?

The map is drawn from the boundary file an office already has. A name in bold is something you will see on screen.

| You want to know | Go to |
|---|---|
| What file to ask for | [What you need](#what-you-need) |
| Whether the map matched the right polls | [Check the match](#check-the-match) |
| Why the page turned a file away | [Files the page cannot read](#files-the-page-cannot-read) |
| What the colours, rings and heights mean | [Reading the map](#reading-the-map) |

## What you need

| | |
|---|---|
| The file | The boundaries of the polls (voting areas): one closed shape for each. It usually comes from whoever makes the office's maps. |
| Its format | A zipped shapefile, or GeoJSON. These are the two usual ways mapping programs save boundaries. A shapefile is several files with the same name (`.shp`, `.dbf`, `.prj` and others), most often sent as one zip file; they can also be chosen together without zipping them. GeoJSON is one file. |
| The link to the results | One field in the file's table must hold the poll number as the results file writes it. Two fields joined, such as district and poll, also work. |
| The page | `snifftest.html`. The small page, `snifftest-core.html`, has no map. |

To load it:

1. Drop the map file with the results file, or afterwards. Or press **Add a map file**, under **Map**.
2. A map that matches the polls is drawn at once. One line above it says how many polls are on the map.
3. Press **How it was matched**, beside that line, and read the matching screen, below.

To try it first, drop `examples/example_results.csv` and `examples/example_map.geojson` together: the made-up vote and a made-up map for it.

## Check the match

The page picks the fields itself, by trying each and keeping the one that ties the most polls, and draws the map without asking. A match that looks complete can still be wrong, so open **How it was matched** once for each new map file. **Show the map** goes back to the page. A map the page is not sure of is not drawn: [the page stops on this screen](#when-the-page-is-not-sure) instead.

![How the map was matched, for the practice file: the map file's name and size, the fields chosen, how many polls are on the map, and examples of the match](pictures/match.png)

| Look at | What to ask |
|---|---|
| The line about coordinates | Is the size in kilometres about right for the place? If not, the coordinates were read wrongly. Where the file does not say what its numbers measure, or says something the numbers do not fit, the page gives no size and says so. The same line gives the file's own numbers, to hold against a mapping program. |
| **Examples of the match** | Is each poll beside the area you would expect? The area's own name is shown where the file has one. |
| How many polls are on the map | The page gives polls and the share of ballots they hold (or of votes, where the results have no column of ballots cast). Advance, mobile and special polls have no area of their own, so some are always missing, and they can hold a large share of the ballots: in one real file, more than half. |
| Areas with no poll | A few are normal. Many means this may be the map for another vote. |
| Polls drawn as more than one area | Normal where a poll is in several pieces. The page says how many. |

Poll numbers are compared leniently: capitals, zeros in front and the marks between the parts are ignored, so “01-001” and “1 / 1” are the same poll.

If the fields are wrong, pick the right ones from the lists on that screen. **Let the page choose again** goes back to the page's own guess.

**Save the match as a table** saves one row for each poll, and one for each area with no poll, for someone who knows the boundaries to read down in Excel.

## What the page cannot check

- Which year the boundaries are from. Boundaries change between votes, and last time's map can match this time's poll numbers almost perfectly. Ask whoever made the file what date it is for.
- Whether the shapes are right. Overlaps, gaps and slivers between areas are drawn as they are.
- A mistake in the coordinate system that still gives a plausible size, such as the wrong zone or the wrong datum. The size line catches large mistakes only.

## When the page is not sure

It stops on the matching screen and says why in a box. Where no area matches a poll at all, there is no map to show.

| The box says | What it usually means |
|---|---|
| Only a few polls matched | The wrong map, or the wrong field. |
| The field looks like a counter (1, 2, 3 and so on) | A mapping program's row number was taken for the poll number. Pick the real field. |
| The field looks like a measurement or a date | The same: pick the real field. |
| Many polls share one number | The page matched only the first part of the poll number. Match the whole number, or add a second field such as the district. |
| The table and the outlines do not agree in number | The file is incomplete or was changed. Ask for a fresh copy. |

## Files the page cannot read

| File | What to do |
|---|---|
| GeoPackage (`.gpkg`) | In QGIS (a free mapping program), export the layer as GeoJSON. |
| Esri geodatabase | In ArcGIS or QGIS, export the layer as a zipped shapefile or as GeoJSON. |
| KML, TopoJSON, Esri JSON | Convert to GeoJSON or a zipped shapefile. |
| Points or lines | Ask for the boundary of each poll as a closed shape. |
| A shapefile of 3D surfaces (multipatch) | Ask for the boundaries as flat shapes. |
| One part of a shapefile on its own | Choose all the parts together, or zip them. |

The page says the same on screen, with the name of the file.

A zip file that holds several layers is searched, up to 40 of them, and the page uses the layer that matches the most polls. It names the layer and says how many it did not look at. If it chose the wrong one, put the right layer in a zip file of its own.

Names with accents are read in the encoding the shapefile's `.cpg` file gives, and the page says so if that is one the browser cannot read. Without a `.cpg` file, the page goes by the table's own setting, or failing that by the usual Western European one, and gives no warning. If names look wrong, ask for the file with its `.cpg`, or as GeoJSON.

## Coordinates

The page reads what the file says about its coordinates and tells you, by name, what it found. A shapefile says it in its `.prj` file. GeoJSON is longitude and latitude unless it says otherwise.

- Flat coordinates (metres or feet) are drawn as they are.
- Longitude and latitude are drawn with a plain projection fitted to the file.
- Web-map coordinates are turned back into longitude and latitude, so that sizes are true.

Where the file does not say what its coordinates are, the page goes by the numbers and says so. Where the file and its numbers do not agree, the page says that too.

The page only ever converts or turns the whole map at once, and says so when it does. It never moves one shape to make it fit another.

## Reading the map

![The flat map of the practice file: each poll shaded by how far its furthest count sits from expected, with a ring on each marked poll](pictures/map.png)

### What is drawn

| On the map | What it means |
|---|---|
| **The check** | Each poll is shaded by how far its furthest count sits from expected, from light (close) to dark (6 or more standard deviations away). |
| **The result** | The question you pick, on a scale of nine colours: from all for one answer, through a dark colour where the two are even, to all for the other. The key names the two ends. |
| A ring | A poll with a marked count. Rings stay the same size at every zoom. |
| An outline | The poll in focus, the same one on the whole page. |
| A number in a black circle | That many marked polls, too close to show apart. Zoom in, or use **Go to a marked poll**. |
| Hatching | A poll that was not checked, or has no result. |
| Squares under **Polls with no area on the map**, below the map or beside it where the map is tall | One square for each poll with no area, in the map's colours. A marked poll has a black border. |
| Squares, with no map file | Where the results file names districts, every poll is a square, in one block for each district. |

Size on the map is land, not ballots: a large area can hold few voters.

### What you can do

| Control | What it does |
|---|---|
| Pointing at a poll | Shows a small tip: the poll's name, and how far its furthest count sits from expected, or its result. |
| A click on a poll | Brings that poll into focus on the whole page, and shows its card. A second click opens the poll on its own. |
| **Go to a marked poll** | Lists the marked polls. Pick one and the map moves to it. **Open this poll** then opens it. |
| + and − | Zoom in and out. |
| **Whole map** | Shows everything again. |
| **Full screen** | Fills the screen with the map. Esc brings the page back. Where a browser does not allow it, the button is **Bigger map** and makes the map as tall as the window. |
| **Save this picture** | Saves what is shown, with its key and the results file's name inside the picture. |
| **How it was matched** | Opens the matching screen. |

The map can be moved, zoomed and turned from the keyboard. Every marked poll is also under **Polls to check**.

The printed report always shows the flat map.

When the whole map is on screen, borders are drawn a little simplified so that the page stays quick. They sharpen as you zoom in. No poll is dropped.

### The 3D height map

Choose **3D**. Each area stands up as a block. Choose what the height means under **Height**. The key says it too. **Flat** goes back.

![The 3D map of the practice file, showing the check: the polls furthest from expected stand tallest](pictures/map3d.png)

| Showing | Height | What height means |
|---|---|---|
| **The check** | **Standard deviations away** | How far the poll's furthest count sits from expected. The key gives the number for the tallest block. |
| **The check** | **Ballots involved in the marks** | The ballots involved in the poll's marked counts. The key gives the number for the tallest block. |
| **The result** | The share for one answer | The share itself: a block twice as tall has twice the share. |
| **The result** | Pile of votes for one answer | A sand pile. One grain for each vote for that answer, dropped at its poll. A taller pile means more such votes close together. |
| Either | **None (flat)** | No heights. |

In **The check**, heights are drawn against the tallest block on the map. They compare polls within one picture, not between two pictures.

![The 3D map of the practice file, showing the result of one question: each block is as tall as the share for one answer](pictures/map3d-result.png)

When height is a share:

- The sides of a block are coloured by height. Each height has the colour of that share, so the side of a tall block runs through the scale.
- A line round the blocks marks the share across all polls, with the number written beside it. A block that stands above the line has more than that share.

| 3D control | What it does |
|---|---|
| The four arrows | Turn the map left or right, and look from higher up or lower down. Dragging turns it too. |
| **Taller** | Stretches every height, to make small differences easier to see. |
| **Ballots as dots** | Scatters dots inside each poll's area. The key says how many ballots one dot stands for. |

In 3D, borders are simplified. A wide block means much land, not many ballots.

## If 3D does not work

3D needs the browser's own 3D drawing, which some computers and some office settings switch off. The page then says so and shows the flat map: the same polls, colours and marks, without the heights. **About this page**, at the foot of the page, shows whether 3D is available.

## Size

| Limit | |
|---|---|
| Areas in a map file | Up to a million. |
| 3D | A very detailed file is thinned to what a browser can stand up, about 330,000 points. Small areas are kept whole and neighbours keep their shared borders. |
