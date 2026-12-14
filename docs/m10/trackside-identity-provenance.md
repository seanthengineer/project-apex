# Trackside identity provenance

Source of the driver and constructor identity registry in `web/lib/trackside/identity/`
(seasons 2018 to 2026): where every colour and logo comes from, what is missing, and what was
deliberately not used. Retrieved 2026-12-10.

## How identity is resolved

- The registry keys on **(season, team name from the session record)**. Driver code, name and
  car number always come from the session record, never from the registry.
- A season's roster and colours are never applied to another season. AlphaTauri 2020 and Racing
  Bulls 2025 are distinct records, and a 2026 team name does not resolve in an earlier season.
- Each constructor-season is one record. Team-name aliases are per season. The cache confirms
  only the `TeamName` strings in the colour table below. A few other well-known variants are
  also accepted for matching (for example "Force India" in 2018, "Visa Cash App Racing Bulls F1
  Team"). They are **unconfirmed by the cache**, carry no colour of their own and resolve to
  the same record.
- A team the registry does not know gets a neutral fallback (porcelain, solid A, dashed B) and
  no logo.

## Colours

Two colours per constructor: `identityColour` (number, constructor accent) and `timingColour`
(traces, markers, cursors, legends, driver timing values). Official colours are never altered
for contrast. Contrast is fixed in the UI by darker instrument wells, outlines and halos.

- **2018 to 2025:** identity = timing = the Formula 1 live-timing `TeamColor`, the only official
  value at that time, read through FastF1 `session.results` from the local cache
  (`web/scripts/trackside-team-colours.py`, results only, offline, no telemetry, no download).
  The default is the value carried by most cached sessions of the season (ties go to the
  earliest). The source session is the first cached session that carries it. Where another
  cached session carries a different value, it is listed and the registry returns that value
  when the caller passes that `sessionId` (`constructorFor(season, team, sessionId)`).
- **2026:** the owner's approved table (identity / timing). The timing column equals the
  live-timing value in all seven cached 2026 sessions.
- **Extraction:** 34 cached qualifying sessions were read, 0 could not be loaded. The contract
  lists 33. The extra one is the 2023 Spanish Grand Prix (Barcelona), the deferred reserve: it
  was read for team names and colours only.
- **Extraction JSON:** `outputs/generated/trackside-identity/team-colours.json` (git-ignored,
  regenerable with the script).

### Gaps and observations in the cached data

- **2023 Spanish Grand Prix:** `TeamColor` is empty for all 20 drivers, so it confirms no
  colour. Its team names differ from the rest of the season ("Red Bull", "Alpine F1 Team"), and
  both resolve by alias. Colours for that session come from the Austrian and Dutch sessions of
  the same season.
- **Colour changes inside a season** (values below are the live-timing value in that session):
  2024 Bahrain (Alpine #FF87BC, Ferrari #E8002D, case differences elsewhere aside); 2025 Qatar
  (every team except Aston Martin carries its later value, which equals the 2026 timing
  colour). The registry returns the season default unless a `sessionId` is given.
- **Uncached sessions:** only the cached sessions can confirm a colour. A colour may differ in
  a session of the same season that is not cached. Nothing was guessed for those.
- **Mid-season renames:** the cache holds one 2018 session (United States Grand Prix, after the
  Force India to Racing Point Force India change), so it confirms "Racing Point" only.
  "Force India", "Sahara Force India" and "Racing Point Force India" are unconfirmed aliases of
  the same 2018 record, and the colour for earlier 2018 rounds is not confirmed.
- **Colour case:** the cache mixes upper and lower case hex. The registry stores upper case.

### Contrast reporting

- Instrument well `#1A0509` and Mugello burgundy `#490A16` (web/lib/trackside/identity/resolve.ts).
- Every 2024, 2025 and 2026 timing colour reaches at least 3:1 on the instrument well, and
  every 2024 to 2026 identity colour reaches at least 3:1 on burgundy (Williams 2026 `#1868DB`
  is the closest at 3.02:1).
- **Historical timing colours below 3:1 on the well** (reported, not altered): `#0600EF`
  (Red Bull Racing 2021, 2.11), `#2B4562` (AlphaTauri 2021, 1.99), `#900000` (Alfa Romeo Racing
  2021, 2.04), `#9B0000` (Sauber 2018, Alfa Romeo Racing 2019 and 2020, 2.24), `#B12039`
  (Alfa Romeo 2022, 2.93). `pairStyles` sets `outline: true` for them so the UI draws a halo.
- **Timing colours below 3:1 on burgundy** (reported, not altered): the five above plus
  `#1E41FF` (Red Bull Racing 2018 to 2020), `#1E5BC6` (Red Bull Racing 2022), `#005AFF`
  (Williams 2021), `#006F62` (Aston Martin 2021) and `#C92D4B` (Alfa Romeo 2023). The UI must
  use surfaces and outlines for these.

### Colours by season and team

Source: Formula 1 live-timing `TeamColor`, 2018 to 2025; 2026 identity from the owner's table.

| Season | Team (session record) | Identity | Timing | Source session | Other cached sessions with a different value |
| --- | --- | --- | --- | --- | --- |
| 2018 | Ferrari | #DC0000 | #DC0000 | 2018 United States Grand Prix | none |
| 2018 | Haas F1 Team | #828282 | #828282 | 2018 United States Grand Prix | none |
| 2018 | McLaren | #FF8700 | #FF8700 | 2018 United States Grand Prix | none |
| 2018 | Mercedes | #00D2BE | #00D2BE | 2018 United States Grand Prix | none |
| 2018 | Racing Point | #F596C8 | #F596C8 | 2018 United States Grand Prix | none |
| 2018 | Red Bull Racing | #1E41FF | #1E41FF | 2018 United States Grand Prix | none |
| 2018 | Renault | #FFF500 | #FFF500 | 2018 United States Grand Prix | none |
| 2018 | Sauber | #9B0000 | #9B0000 | 2018 United States Grand Prix | none |
| 2018 | Toro Rosso | #469BFF | #469BFF | 2018 United States Grand Prix | none |
| 2018 | Williams | #FFFFFF | #FFFFFF | 2018 United States Grand Prix | none |
| 2019 | Alfa Romeo Racing | #9B0000 | #9B0000 | 2019 German Grand Prix | none |
| 2019 | Ferrari | #DC0000 | #DC0000 | 2019 German Grand Prix | none |
| 2019 | Haas F1 Team | #BD9E57 | #BD9E57 | 2019 German Grand Prix | none |
| 2019 | McLaren | #FF8700 | #FF8700 | 2019 German Grand Prix | none |
| 2019 | Mercedes | #00D2BE | #00D2BE | 2019 German Grand Prix | none |
| 2019 | Racing Point | #F596C8 | #F596C8 | 2019 German Grand Prix | none |
| 2019 | Red Bull Racing | #1E41FF | #1E41FF | 2019 German Grand Prix | none |
| 2019 | Renault | #FFF500 | #FFF500 | 2019 German Grand Prix | none |
| 2019 | Toro Rosso | #469BFF | #469BFF | 2019 German Grand Prix | none |
| 2019 | Williams | #FFFFFF | #FFFFFF | 2019 German Grand Prix | none |
| 2020 | Alfa Romeo Racing | #9B0000 | #9B0000 | 2020 Tuscan Grand Prix | none |
| 2020 | AlphaTauri | #FFFFFF | #FFFFFF | 2020 Tuscan Grand Prix | none |
| 2020 | Ferrari | #DC0000 | #DC0000 | 2020 Tuscan Grand Prix | none |
| 2020 | Haas F1 Team | #787878 | #787878 | 2020 Tuscan Grand Prix | none |
| 2020 | McLaren | #FF8700 | #FF8700 | 2020 Tuscan Grand Prix | none |
| 2020 | Mercedes | #00D2BE | #00D2BE | 2020 Tuscan Grand Prix | none |
| 2020 | Racing Point | #F596C8 | #F596C8 | 2020 Tuscan Grand Prix | none |
| 2020 | Red Bull Racing | #1E41FF | #1E41FF | 2020 Tuscan Grand Prix | none |
| 2020 | Renault | #FFF500 | #FFF500 | 2020 Tuscan Grand Prix | none |
| 2020 | Williams | #0082FA | #0082FA | 2020 Tuscan Grand Prix | none |
| 2021 | Alfa Romeo Racing | #900000 | #900000 | 2021 Portuguese Grand Prix | none |
| 2021 | AlphaTauri | #2B4562 | #2B4562 | 2021 Portuguese Grand Prix | none |
| 2021 | Alpine | #0090FF | #0090FF | 2021 Portuguese Grand Prix | none |
| 2021 | Aston Martin | #006F62 | #006F62 | 2021 Portuguese Grand Prix | none |
| 2021 | Ferrari | #DC0004 | #DC0004 | 2021 Portuguese Grand Prix | none |
| 2021 | Haas F1 Team | #FFFFFF | #FFFFFF | 2021 Portuguese Grand Prix | none |
| 2021 | McLaren | #FF9800 | #FF9800 | 2021 Portuguese Grand Prix | none |
| 2021 | Mercedes | #00D2BE | #00D2BE | 2021 Portuguese Grand Prix | none |
| 2021 | Red Bull Racing | #0600EF | #0600EF | 2021 Portuguese Grand Prix | none |
| 2021 | Williams | #005AFF | #005AFF | 2021 Portuguese Grand Prix | none |
| 2022 | Alfa Romeo | #B12039 | #B12039 | 2022 Emilia Romagna Grand Prix | none |
| 2022 | AlphaTauri | #4E7C9B | #4E7C9B | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Alpine | #2293D1 | #2293D1 | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Aston Martin | #2D826D | #2D826D | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Ferrari | #ED1C24 | #ED1C24 | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Haas F1 Team | #B6BABD | #B6BABD | 2022 Emilia Romagna Grand Prix | none |
| 2022 | McLaren | #F58020 | #F58020 | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Mercedes | #6CD3BF | #6CD3BF | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Red Bull Racing | #1E5BC6 | #1E5BC6 | 2022 Emilia Romagna Grand Prix | none |
| 2022 | Williams | #37BEDD | #37BEDD | 2022 Emilia Romagna Grand Prix | none |
| 2023 | Alfa Romeo | #C92D4B | #C92D4B | 2023 Austrian Grand Prix | none |
| 2023 | AlphaTauri | #5E8FAA | #5E8FAA | 2023 Austrian Grand Prix | none |
| 2023 | Alpine | #2293D1 | #2293D1 | 2023 Austrian Grand Prix | none |
| 2023 | Aston Martin | #358C75 | #358C75 | 2023 Austrian Grand Prix | none |
| 2023 | Ferrari | #F91536 | #F91536 | 2023 Austrian Grand Prix | none |
| 2023 | Haas F1 Team | #B6BABD | #B6BABD | 2023 Austrian Grand Prix | none |
| 2023 | McLaren | #F58020 | #F58020 | 2023 Austrian Grand Prix | none |
| 2023 | Mercedes | #6CD3BF | #6CD3BF | 2023 Austrian Grand Prix | none |
| 2023 | Red Bull Racing | #3671C6 | #3671C6 | 2023 Austrian Grand Prix | none |
| 2023 | Williams | #37BEDD | #37BEDD | 2023 Austrian Grand Prix | none |
| 2024 | Alpine | #0093CC | #0093CC | 2024 Chinese Grand Prix | 2024 Bahrain Grand Prix: #FF87BC |
| 2024 | Aston Martin | #229971 | #229971 | 2024 Bahrain Grand Prix | none |
| 2024 | Ferrari | #E80020 | #E80020 | 2024 Chinese Grand Prix | 2024 Bahrain Grand Prix: #E8002D |
| 2024 | Haas F1 Team | #B6BABD | #B6BABD | 2024 Bahrain Grand Prix | none |
| 2024 | Kick Sauber | #52E252 | #52E252 | 2024 Bahrain Grand Prix | none |
| 2024 | McLaren | #FF8000 | #FF8000 | 2024 Bahrain Grand Prix | none |
| 2024 | Mercedes | #27F4D2 | #27F4D2 | 2024 Bahrain Grand Prix | none |
| 2024 | RB | #6692FF | #6692FF | 2024 Bahrain Grand Prix | none |
| 2024 | Red Bull Racing | #3671C6 | #3671C6 | 2024 Bahrain Grand Prix | none |
| 2024 | Williams | #64C4FF | #64C4FF | 2024 Bahrain Grand Prix | none |
| 2025 | Alpine | #0093CC | #0093CC | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #00A1E8 |
| 2025 | Aston Martin | #229971 | #229971 | 2025 Japanese Grand Prix | none |
| 2025 | Ferrari | #E80020 | #E80020 | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #ED1131 |
| 2025 | Haas F1 Team | #B6BABD | #B6BABD | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #9C9FA2 |
| 2025 | Kick Sauber | #52E252 | #52E252 | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #01C00E |
| 2025 | McLaren | #FF8000 | #FF8000 | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #F47600 |
| 2025 | Mercedes | #27F4D2 | #27F4D2 | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #00D7B6 |
| 2025 | Racing Bulls | #6692FF | #6692FF | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #6C98FF |
| 2025 | Red Bull Racing | #3671C6 | #3671C6 | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #4781D7 |
| 2025 | Williams | #64C4FF | #64C4FF | 2025 Japanese Grand Prix | 2025 Qatar Grand Prix: #1868DB |
| 2026 | Alpine | #00A1E8 | #00A1E8 | 2026 Australian Grand Prix | none |
| 2026 | Aston Martin | #229971 | #229971 | 2026 Australian Grand Prix | none |
| 2026 | Audi | #FF2D00 | #F50537 | 2026 Australian Grand Prix | none |
| 2026 | Cadillac | #AAAAAD | #909090 | 2026 Australian Grand Prix | none |
| 2026 | Ferrari | #E8002D | #ED1131 | 2026 Australian Grand Prix | none |
| 2026 | Haas F1 Team | #DEE1E2 | #9C9FA2 | 2026 Australian Grand Prix | none |
| 2026 | McLaren | #FF8000 | #F47600 | 2026 Australian Grand Prix | none |
| 2026 | Mercedes | #27F4D2 | #00D7B6 | 2026 Australian Grand Prix | none |
| 2026 | Racing Bulls | #6692FF | #6C98FF | 2026 Australian Grand Prix | none |
| 2026 | Red Bull Racing | #3671C6 | #4781D7 | 2026 Australian Grand Prix | none |
| 2026 | Williams | #1868DB | #1868DB | 2026 Australian Grand Prix | none |

## Pair styling

Mirrors `src/apex/corners/style.py`: OKLab delta E x 100, minimum 15 for normal vision and 8
under protan, deutan and tritan simulation. Role A is a circle on a solid line. Role B is a
square and is also dashed and outlined when the pair is the same constructor or too close.
The colour is always the official timing colour, unaltered (the Python figures shift role B's
lightness, which the website does not do).

## Logos

Rules applied: only files whose Wikimedia Commons file page states a free licence or
public-domain status; never formula1.com, team websites, press kits, fan sites or Wikipedia
non-free files. Each file was downloaded into a scratch directory under
`outputs/tmp/trackside-logo-downloads/` (git-ignored, treated as untrusted data), inspected,
and written as a sanitised copy to `web/public/trackside/identity/logos/`. Sanitising removed
scripts, event handlers, `foreignObject`, external `href` and `xlink:href`, comments, `title`,
`data-*` and editor metadata, and flattened one nested wrapper `svg` (Audi). The `viewBox` is
kept, `width` and `height` are set from it, and nothing was redrawn or recoloured. Logos render
through `<img>` only. Trademark note on every logo: "Trademark of <owner>; used to identify the
constructor only". These are marks of their owners; the free licence on Commons concerns the
file's copyright status, not the trademark.

| File | Source page | File URL | Licence | Author or credit on page | Used by | Size | SHA-256 of committed file |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `mercedes-2026.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Mercedes-AMG_Petronas_F1_Team_logo_(2026).svg) | [file](https://upload.wikimedia.org/wikipedia/commons/f/fc/Mercedes-AMG_Petronas_F1_Team_logo_%282026%29.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Mercedes-AMG Petronas F1 Team (credit: shop.mercedesamgf1.com) | Mercedes 2026 | 500 x 552 | `2cec256cd3114f2ef8af8fe3c3e6f9d09dd3436531f44bab646a2fc0e6d95bd8` |
| `mercedes-amg-petronas.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Mercedes_AMG_Petronas_F1_Logo.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/f/fb/Mercedes_AMG_Petronas_F1_Logo.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Unknown author (credit: vectorize.net) | Mercedes 2018 to 2025 | 358 x 112 | `3ef79acb42f11f92fd3b1128ee333e46ab26291d9a1032131f1a3bd95266409b` |
| `mclaren-2026.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:McLaren_logo_(2026).svg) | [file](https://upload.wikimedia.org/wikipedia/commons/b/bc/McLaren_logo_%282026%29.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | McLaren (credit: www.mclaren.com) | McLaren 2026 | 500 x 38 | `66e61e326e3d7dc4955feb40de39a4ad185b20f378d77012774772128acea0ae` |
| `mclaren-speedmark.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:McLaren_Speedmark.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/c/cb/McLaren_Speedmark.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Ved havet (own work) | McLaren 2018 to 2025 | 824 x 452 | `6b8cfc5b15d9000445a9121a7b43726aa23464e6cceda139e6693a3d4ee7f535` |
| `alpine-f1-team.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Alpine_F1_Team_Logo.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/7/7e/Alpine_F1_Team_Logo.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Alpine F1 Team (credit: Alpine F1 Team press kit PDF) | Alpine 2021 to 2026 | 362 x 332 | `ae304d7cbf7f78a9065244133894048e17d8aacdca6219ba7c887f0664a27128` |
| `atlassian-williams.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Atlassian_Williams_F1_Team_logo.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/1/12/Atlassian_Williams_F1_Team_logo.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Atlassian Williams F1 Team (credit: williamsf1.com) | Williams 2025 | 500 x 257 | `f5b0f51d57eab86314fab307e4ff5f96aebb17427c3f4f58b9841a8a28cfc48b` |
| `haas-f1-team.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Haas_F1_Team_Logo.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/5/54/Haas_F1_Team_Logo.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Haas F1 Team | Haas F1 Team 2018 to 2025 | 546 x 181 | `ec6a47ffe8be81fdeb158561124e8db63afaba04f188739fb8fcbbf15615f043` |
| `tgr-haas-2026.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:TGR_Haas_F1_Team_Logo_(2026).svg) | [file](https://upload.wikimedia.org/wikipedia/commons/1/18/TGR_Haas_F1_Team_Logo_%282026%29.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Haas F1 Team (credit: haasf1team.com) | Haas F1 Team 2026 | 199 x 183 | `4b202c712b0e88f8a5754074a8e25b9f5bc6bfc7a120700a04c84d8aca0d9bbf` |
| `audi-revolut-f1-team.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:Audif1.com_logo17.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/3/30/Audif1.com_logo17.svg) | Public domain ({{PD-textlogo|simple}} on Wikimedia Commons) | Audi Revolut F1 Team / Sauber Motorsport AG (credit: audif1.com) | Audi 2026 | 1030 x 983 | `249a3478cd11d102992f66515b54f7a645acf75424b27b2af9662b6d6b7c3a16` |
| `alfa-romeo-stake.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:AlfaRomeoF1Stake.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/1/11/AlfaRomeoF1Stake.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Sauber Motorsport AG (credit: autogear.pt) | Alfa Romeo 2023 | 240 x 50 | `931ffc5b04cd925017575c2c24bcacf451bb247ad6a309d51b4d0a4015013214` |
| `bwt-racing-point.svg` | [Commons page](https://commons.wikimedia.org/wiki/File:BWT_Racing_Point_Logo.svg) | [file](https://upload.wikimedia.org/wikipedia/commons/4/48/BWT_Racing_Point_Logo.svg) | Public domain ({{PD-textlogo}} on Wikimedia Commons) | Racing Point UK Limited (extracted from PDF) | Racing Point 2020 | 378 x 230 | `68162fbe629b66970ec9e258e60500a8c2685cc4fe9da13c22aa5caa3be7245d` |

### Limits of the logo mapping

- A logo is applied to a constructor-season when the constructor's name matches. Commons file
  pages mostly do not state the years a mark was used. The Mercedes (2018 to 2025), McLaren
  speedmark (2018 to 2025), Haas (2018 to 2025) and Alpine (2021 to 2026) files are therefore
  the constructor's mark, not a claim that it was the exact livery mark in every one of those
  rounds. Season-specific files are used where Commons has them (Mercedes 2026, McLaren 2026,
  TGR Haas 2026, Audi 2026, Atlassian Williams 2025, Alfa Romeo Stake 2023, BWT Racing Point
  2020).
- Logos have fixed fills (several are dark on transparent). The UI must give them a light plate
  or equivalent surface; they are not recoloured.
- 37 of 91 constructor-season records have a logo; 54 do not and show the team name only, each
  with a `logoNote`.

### Candidates not used

| Candidate | Reason |
| --- | --- |
| Williams F1 logo 2026 (PNG, CC0), Cadillac Formula 1 Team logo (PNG, CC0), Logo of Stake F1 Team Kick Sauber (PNG, CC0) | Tagged CC0 as the uploader's "own work". An individual cannot dedicate a company's logo to the public domain, so the licence statement is not credible. Not used. |
| Stake F1 Team logo (PNG, PD) | Shows the title sponsor "Stake F1 Team" only, not the Kick Sauber constructor identity. |
| Sauber F1 Team logo (SVG, PD) | The Commons page credits formula1.com as its source. Not used. |
| Williams Racing 2022 logo (SVG, CC BY-SA 4.0) | Attribution and share-alike would apply to the modified file, and the year range of the mark is unclear. Not used. |
| Racing Point (SVG, PD, undated), Renault F1 Team logo 2019 (PNG, PD) | Not retrieved: Commons rate-limited the download after repeated attempts. Left without a logo rather than guessed. |
| Ferrari, Red Bull Racing, Aston Martin, Racing Bulls, RB, AlphaTauri, Toro Rosso, Alfa Romeo Racing | No file with a free licence for the constructor mark was found (Red Bull has only a 2005 raster). |

## Driver-number artwork

`numberArtwork` is always `null`. Official F1 driver-number artwork has no usable licence, so
numbers are set in type from the session record's car number.

## Reproduce

- Colours: `.venv\Scripts\python.exe web\scripts\trackside-team-colours.py` (offline).
- Tests: from `web/`, `npx vitest run lib/trackside/identity`.
