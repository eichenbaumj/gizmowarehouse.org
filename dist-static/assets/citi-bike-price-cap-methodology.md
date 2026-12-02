# Citi Bike price cap: methodology and sources

Companion to the gizmo on the November 23, 2026 Citi Bike deal. Everything here is reproducible from the scripts in `gizmos/citi-bike-price-cap/pipeline/` (00 through 08). Every price is a posted fee before NYC sales tax unless a line says otherwise.

## The deal, as documented

From the Mayor's office release and press-conference transcript (November 23, 2026) and Citi Bike's own cap page (citibikenyc.com/memberebikecap):

- From January 19, 2027, annual members, Reduced Fare members, and Lyft Pink members with a Citi Bike benefit pay at most $3.65 in per-minute fees for an e-bike ride of 45 minutes or less. Past 45 minutes, they pay $3.65 plus the member rate for each additional minute ($0.27 for annual members, $0.14 for Reduced Fare).
- The cap replaces the $5.40 cap on member e-bike rides of 45 minutes or less that enter or exit Manhattan, and the 60 free e-bike minutes that came with each annual membership.
- The annual fee, member per-minute fee, and member overage fees are frozen at current rates through May 26, 2029, when the contract ends.
- Pay-per-ride (single ride and day pass) prices are not covered.
- In return, per the transcript: the city is paid revenue share only above $5.25 million a year (CPI-indexed), Lyft stops reimbursing lost parking-meter revenue, Lyft may advertise on all station display panels from January 1, 2027, and the city helps install charging at more than 130 stations. The amended contract has not been published.

## The Council hearing and the $3 bill

The Council's Committee on Contracts (chair Lincoln Restler) and Committee on Transportation and Infrastructure (chair Shaun Abreu) scheduled a joint oversight hearing for December 2, 2026, titled "Monitoring Compliance with the DOT's Citi Bike Contract." The committee report for that hearing describes the revenue-share tiers and the $1 million parking payment the same way this analysis uses them, and it says nothing about how the $5.25 million threshold works. The hearing testimony was not available when this was written.

The hearing's agenda also lists five bills:

| Bill | Sponsor | What it would do |
|---|---|---|
| Int. 656 | Restler | Cap a member's usage fee at the subway base fare (now $3.00) for e-bike rides of an hour or less and classic rides of two hours or less |
| Int. 294 | Louis | Discounted bike share rate for public school students 16 and older |
| Int. 309 | Marte | Discounted rate for seniors |
| Int. 944 | Marte | Discounted rate for CUNY students |
| Int. 1200 | Wilson | Require the operator to verify rider age |

Int. 656 reaches further than the deal: $3.00 instead of $3.65, and an hour instead of 45 minutes. Where it can't be applied consistently with the current contract, the bill says it would apply only to a contract entered into or renewed after it takes effect, which would mean the contract after May 2029. The Council Finance Division's fiscal impact statement (November 24, 2026) expects some effect on city revenue but calls the amount indeterminable, because it depends on the base fare the MTA sets in 2027.

### What Int. 656 would add

I priced the bill on the same 2025 member rides, at the 2026 rates the deal freezes, layered on top of the deal (`pipeline/08_int656.py`). A ride counts as inside the bill's window by how long it actually lasted. Everything else follows the rest of this analysis: per-started-minute billing, Reduced Fare riders priced at the standard member rate.

| Extra savings a year, on top of the deal | At today's $3.00 fare | At $3.15 |
|---|---|---|
| E-bike rides, list price | $5.8 million | $4.4 million |
| E-bike rides, scaled to what riders paid (x 0.82) | $4.8 million | $3.6 million |
| Classic rides past the free 45 minutes | $0.16 million | $0.15 million |
| Total | $5.0 million to $6.0 million | $3.8 million to $4.6 million |

So the bill would be worth about $4 million to $6 million a year to members beyond the deal, which is itself worth $11.8 million to $14.4 million. By itself, with no deal, it would be worth $19.5 million a year at list price against 2026 prices.

Most of that comes from the lower cap, not the longer window. 9.5 million member e-bike rides (36%) would cost less than under the deal, against 7.5 million (29%) that the deal makes cheaper. 93% of the extra savings come from rides of 45 minutes or less paying $3.00 instead of as much as $3.65. Rides of 46 to 60 minutes save more each (up to $4.70 on a 60-minute ride), but there were only 166,373 of them. Classic bikes barely move: 41,765 member classic rides ran past the free 45 minutes and finished inside two hours.

The bill has a cliff at the hour. A 60-minute e-bike ride would cost $3.00, and a 61-minute ride $7.97 under the deal's terms. 94,434 member e-bike rides ran past an hour in 2025.

The cap would move with the subway fare. The MTA's preliminary financial plan calls for about a 4% fare increase in March 2027, which would land around $3.10 to $3.15. The $3.15 column is my assumption, not a published fare.

Who would pay is less clear than what riders would get. The bill funds nothing. It bars the operator from charging a member more than the fare, and the fiscal impact statement shows no city spending. It caps usage fees only. Its definition excludes membership and subscription fees, and single-ride and day-pass riders aren't members under the bill.

Under the current contract, the money would come out of Lyft's margin. The city's revenue share is already about zero under the deal (see below), so the city would lose little more. Lyft's net cost from the deal, $5.8 million to $9.4 million a year before ad revenue, would rise to roughly $10 million to $15 million, against $24.7 million of Citi Bike operating income in 2025.

Because the bill applies only to a later contract wherever it conflicts with this one, its real cost would show up in what the next operator bids to run the system after May 2029. A bidder could recover it in four ways: a higher membership fee, higher pay-per-ride prices, a smaller revenue share or expansion, or a city subsidy. Only the last uses tax money, and the program has been structured since 2013 to run without city funding (Council committee report). The membership fee matters most. Spread over the 139,447 annual members, $3.8 million to $6.0 million a year is about $27 to $43 per member. Recovered that way, the money would move from members who ride little to the frequent riders who get most of the cap. I am uncertain how a bidder would split it.

## Data

| Source | Used for |
|---|---|
| Citi Bike trip files, s3.amazonaws.com/tripdata, January 2025 to October 2026 (one zip per month) | Every ride: bike type, start and end time, start and end station with coordinates, member or casual |
| Jersey City/Hoboken trip files (JC-*) | Reconciling ride counts only (see QA) |
| Citi Bike monthly operating reports, January 2024 to September 2026 | Trip totals for QA, annual member counts, e-bike revenue |
| DOT, 2024 and 2025 Reports on Bike Share Financial Data (Local Law 100 of 2015) | Revenue, Lyft operating income, revenue share paid to the city |
| NYC Independent Budget Office, "Citi Bike: Lessons for the Future of New York City's Bike Share" (November 2025) | Price history, revenue-share tiers, 2024 payments |
| NYS Comptroller audit of the bike share program (December 24, 2025) | Parking-meter reimbursement |
| City Council committee report (December 2, 2026 hearing) and the Int. 656 fiscal impact statement | Revenue share history, pending legislation |
| citibikenyc.com pricing, 2026 price change, Reduced Fare, and member cap pages | Prices and eligibility |
| ACS 2020-2024 5-year, tables B19013 (median household income) and B01003 (population), NYC census tracts | Neighborhood income |
| TIGER/Line 2020 tracts, NYC 2020 Neighborhood Tabulation Areas, NYC borough boundaries, NYCHA building addresses (NYC Open Data 3ub5-4ph8), MTA subway stations | Placing stations |
| 2026 HHS poverty guidelines, New York SNAP gross income limits (October 2026), Fair Fares limits (November 30, 2026), MTA fare | The calculator |

Every fetched file is recorded with its URL, fetch time, size, and sha256 in `pipeline/manifests/`.

## Quality checks on the trip files

Each month's ride count was compared with the trip total in Citi Bike's own operating report. January and February 2025 match NYC rides alone (within 0.24%). From March 2025 on, NYC rides run about 2% under the report, every month, for members and casual riders alike, with no missing days. The Jersey City/Hoboken files explain the gap exactly: NYC plus JC rides match the reported totals within 0.03% for every month from March through December 2025. The reports began counting both systems in March 2025. The analysis uses NYC rides only.

Rides kept: duration above zero and at most 24 hours (roughly 9,000 rides over 24 hours in 2025 are dropped), deduplicated on ride ID, assigned to the month they started. Rides with no end station (76,284 member e-bike rides) cannot be classified as crossing into or out of Manhattan and are priced as not crossing. A few test docks with Los Angeles coordinates that appear in the files are dropped.

## Pricing each ride

`pipeline/pricing.py` holds the price schedules: 24 cents a minute for member e-bikes from July 10, 2024, 25 cents from January 6, 2025, and 27 cents from January 5, 2026, with Manhattan in/out caps of $4.80, $5.00, and $5.40. Citi Bike's pages do not say how a partial minute is billed. I assume per started minute, so a 13-minute-10-second ride bills as 14 minutes, and show exact seconds as the other end of the range. The cap's mechanics come from Citi Bike's own FAQ: members pay the per-minute rate until the fee reaches $3.65, pay nothing more for that ride "as long as it's 45 minutes or less," and past 45 minutes pay $3.65 plus the member rate for each minute after 45. Fees are before sales tax, which riders pay on top. The same schedules generate the SQL that prices 26.2 million rides and the golden values the page's TypeScript engine is tested against.

A ride crosses Manhattan when exactly one of its two stations is in Manhattan.

## Results

**Rebuilding City Hall's $10,932,958.** City Hall said the cap would have saved riders that much "if this cap had been in place just last year," using last year's prices. Pricing every 2025 member e-bike ride at the rate in force on its date, against the same rates with the $3.65 cap:

| Version | Savings | Rides that get cheaper |
|---|---|---|
| Billed per started minute (central) | $11,437,207 | 6,622,777 |
| Billed by exact seconds | $10,803,532 | 6,145,009 |
| Ignoring the old Manhattan cap | $13,853,080 | 6,622,777 |
| Central, including 8.875% sales tax | $12,452,259 | 6,622,777 |

City Hall's figure falls between the two billing versions. Its "roughly five million rides" runs below the 6.1 to 6.6 million rides I count.

**At the prices the freeze locks in.** The same 2025 rides at 2026 prices (27 cents, $5.40 Manhattan cap) against the deal: $14,405,157 a year across 7,482,479 rides, 29% of member e-bike rides. Rides over 30 minutes are 4% of rides and 38% of the savings. Weekday rush hours (rides starting 6 to 9:59am or 4 to 7:59pm, Monday to Friday) are 42% of rides and 37% of the savings, about their share. By kind of trip:

| Trip | Share of rides | Share of savings | Saving per ride |
|---|---|---|---|
| Within Manhattan | 57% | 45% | $0.44 |
| Within one other borough | 31% | 24% | $0.42 |
| Between Manhattan and another borough | 9% | 24% | $1.43 |
| Between two other boroughs | 2% | 5% | $1.27 |
| No end station | 0.3% | 2% | $3.48 |

Rides within Manhattan carry the largest block of savings because most rides are there. Rides across the Manhattan line save the most per ride, because they run longer, even though the old $5.40 cap limits any one of them to $1.75.

**What riders really paid.** At list prices, the 2025 e-bike rides in the files would have produced $117.3 million in per-minute fees (members and casual riders). Lyft's operating reports show $96.2 million in "Ebike Surcharges & Other Fees" for 2025, 82% of that. I am uncertain why. Reduced Fare members pay 12 to 14 cents a minute but appear as ordinary members in the trip files, members use ride credits and 60 free minutes, and the reports' revenue lines are preliminary. The realized savings figure scales list-price savings by 0.82: $11.8 million.

**How many members save more than $100 a year.** This is modeled, not measured: the trip files have no rider IDs, so how rides spread across members is unknown. Members averaged about 286 rides in 2025 (member rides over average annual members). I drew each of the 139,447 annual members' yearly rides from gamma distributions with that mean and shapes of 0.5, 0.8, and 1.2 (heavily to moderately skewed), gave each member a lognormal multiplier on savings per ride (spread 0 or 0.6, for riders who habitually ride longer or shorter), used the average saving per member e-bike ride at list price or scaled to what riders paid, and subtracted the $16.20 of free minutes each member loses. Across those 12 scenarios, 31,000 to 49,000 members come out more than $100 ahead, and 6,000 to 17,000 more than $250. What clears $100 is riding often, not riding long: at the average saving per ride and the average e-bike share, a member needs about 300 rides a year. Stress cases push the count down. Riding concentrated far more heavily in a few members (shapes of 0.2 and 0.3), or up to 40,000 Reduced Fare and Lyft Pink riders counted in the member rides but not in the annual-member total (which lowers rides per member to about 220), bring the low end to about 21,000. The page therefore says 20,000 to 50,000. The median member's yearly net savings ranges from $16 to $64 across the scenarios, and between 10% and 37% of members come out slightly behind because they lose the free minutes and rarely ride long. Reduced Fare members save less than this, since their cap only matters after 26 minutes. I am uncertain about this estimate. Its width comes from the assumed spread of riding across members.

## Who pays, and benefit per public dollar

The yardstick is the one used in the warehouse's grocery pieces: dollars of benefit that reach people for each public dollar. Cash scores 1.0 by definition. The five city-owned grocery stores scored 0.69 in the August 2026 piece.

**Rider benefit, per year.** High: $14.4 million of list-price savings minus the 60 free minutes lost by half of annual members. Low: $11.8 million of realized savings minus the free minutes lost by all 139,447 annual members ($2.3 million, at $16.20 each). Middle: the average of the two savings figures, minus 75% of the free-minute value. This gives $9.6 million to $13.3 million, middle $11.4 million. The low end is conservative: it may count part of the free-minute value twice, since the realization factor already reflects some of it.

**Public cost, per year.**
- Revenue share. The 2025 payment was $4,210,873 (DOT). The ridership part follows the contract's tiers (5% of ridership revenue from $30 to $40 million, 4% from $40 to $50 million, 2% above $50 million); other revenue pays 5% above $10 million. I backed out cash-basis ridership revenue from the 2025 payment and grew it at the operating reports' January to September 2026 growth over the same months of 2025 (7.4%). The projected share is $4.8 million in 2027, $5.1 million in 2028, and $5.5 million in 2029, each under the threshold ($5.25 million, grown at an assumed 3% CPI from 2028). Read the way the Mayor described it, the city collects nothing through the end of the contract. That is about $5.0 million a year forgone.
- Parking-meter reimbursement: $1 million a year by contract. The State Comptroller found no evidence it was deposited for 2019, 2020, 2021, or 2024, and DOT treated the payment as a credit. Counted as $0 to $1 million.
- Not priced: advertising on every station display panel, and city help installing chargers.

Public cost: $5.0 million to $6.0 million a year.

**Ratio.** Low benefit over high cost to high benefit over low cost: 1.6 to 2.7, middle 2.1. I am uncertain about the threshold mechanics, which drive the cost side. If the threshold instead applied to Citi Bike's total revenue or profit, both far above $5.25 million, the city would give up nothing beyond the parking payment, and that reading conflicts with the Mayor's statement that Lyft gets to "retain more revenue."

**Lyft's side.** Lyft gives up the savings and keeps the revenue share and parking payment: a net $5.8 million to $9.4 million a year before ad revenue, against Citi Bike operating income of $24.7 million in 2025 (DOT, including allocated corporate costs).

**The freeze, left out of the ratio.** If Lyft had kept raising the membership fee and per-minute rate each January, members would have paid more for the membership and for rides that stay under the cap. At the contract's ceiling (CPI plus 2 points, with CPI assumed at 3%) that is $15.0 million through May 26, 2029, and at the 2022 to 2026 pace (6.6% a year) $20.0 million. Lyft priced below the contract ceiling in recent years (IBO), so the counterfactual is uncertain.

## Where the savings land

Savings are credited to the station where each ride started. Stations are placed in 2020 census tracts and 2020 Neighborhood Tabulation Areas. Each neighborhood's median household income is the population-weighted median of its tracts' ACS medians, an approximation of a true neighborhood median. Tracts with too few households for a Census estimate are left blank, and the top code ($250,001) is kept as is. Neighborhoods are grouped into thirds of equal population: under $70,921, $70,921 to $91,583, and over $91,583.

A station's neighborhood says where riders start, not what they earn. A commuter riding home from Midtown counts as Midtown. Within that limit: rides starting in the highest-income third get 68% of the savings and are 73% of member e-bike rides. The lowest-income third gets 11% of savings from 9% of rides. The average ride from the lowest-income third saves $0.66, against $0.51 from the highest. 59% of savings start in Manhattan, 31% in Brooklyn, 7% in Queens, 4% in the Bronx. Stations within a quarter mile of a NYCHA building are 23% of stations and get 26% of the savings. 57% of New Yorkers live in a tract whose interior point is within a quarter mile of a station, counting every station that appears in the trip files through October 2026.

## The calculator

For each plan (pay per ride, annual member, and Reduced Fare when the household likely qualifies), the calculator adds the year's membership to a year of rides and picks the cheapest, today and from January 19. Ride lengths follow the 2025 distribution of member e-bike rides (200 quantiles of ride length over the average) rescaled to the user's average, billed per started minute, unless the user says every ride is the same length. Today's member cost subtracts the 60 free e-bike minutes. Day passes and Lyft Pink are left out.

Reduced Fare has no income test of its own. It runs through SNAP, NYCHA residence, or three community development credit unions, so the calculator asks that one question instead of household income, and adds the Reduced Fare plan when the answer is yes.

## Limits

- Reduced Fare and Lyft Pink riders cannot be told apart from annual members in the trip files, so their rides are priced at the standard member rate.
- No rider IDs, so nothing here measures how savings concentrate among individual heavy riders.
- Ridership is held at 2025 levels. Cheaper long rides will probably bring more of them, which adds to rider benefit and to Lyft's costs, and is not modeled.
- The amended contract is not public. The cost side rests on the Mayor's description at the November 23 press conference.
