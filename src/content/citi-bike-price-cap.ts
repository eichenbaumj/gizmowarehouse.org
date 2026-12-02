// DRAFT. Every word outside the embeds counts toward the under-780-word cap (Joe, 2026-12-01; raised from 760 for the Int. 656 line, 2026-12-02); the gizmo test enforces it.
// Numbers come from gizmos/citi-bike-price-cap/pipeline (07_export.py writes public/data/citi-bike-price-cap/context.json),
// and the prose test checks each one against that file.
export default `
On November 23, Mayor Mamdani and Lyft agreed to cap what Citi Bike members pay for an e-bike ride. Starting January 19, 2027, a member ride of up to 45 minutes costs no more than $3.65, and membership prices are frozen until the contract ends in May 2029. City Hall says the cap would have saved riders $10,932,958 last year without any new city spending. In exchange, Lyft keeps revenue it used to share with the city, stops paying for parking meters, and gets ads on station panels.

I rebuilt that number from all 26.2 million member e-bike rides Citi Bike published for 2025, and it holds up. Depending on how a partial minute is billed, I get $10.8 million to $11.4 million. Then I priced the city's side of the trade at $5 million to $6 million a year it would otherwise collect from Lyft. Measured the way I measured Mayor Mamdani's public grocery stores, as dollars of benefit reaching people per public dollar, the cap delivers about $2 for every $1 the city gives up. Plain cash delivers $1, and the [grocery stores deliver 69 cents](/gizmo/nyc-public-grocery-new-math). The deal makes life just a little more affordable for tens of thousands of New Yorkers. A member who rides as much as the average member, about 290 rides a year mostly on e-bikes, comes out about $110 a year ahead. By my estimate, that's 20,000 to 50,000 members saving more than $100 a year.

## How a ride works from January 19

Members pay 27 cents a minute for an e-bike today, so a 45-minute ride costs $12.15. Under the cap the meter stops at $3.65, which a ride reaches at about 13 and a half minutes.
<cb-price-curve></cb-price-curve>

## Who saves

Only 29% of member e-bike rides run long enough to get cheaper. Rides over half an hour are 4% of rides and 38% of the savings.

<cb-durations></cb-durations>

At the prices the freeze locks in, the cap is worth about $14.4 million a year to members at list price. Lyft's monthly reports show it collected about 18% less for e-bike minutes in 2025 than list prices would produce, so the realized figure is probably closer to $11.8 million. Members also lose those 60 free minutes, worth up to $2.3 million a year in all. The median member saves around $15 to $65 a year, and members who mostly take short rides will lose about $16 a year.

Weekday rush hours carry 42% of member e-bike rides and 37% of the savings. Rides between Manhattan and another borough already had a $5.40 cap, so a long bridge commute saves $1.75 a ride, not $8.50. Rides that stay in Manhattan get the most, 45% of the savings.

## What it means for you

<cb-calc></cb-calc>

## Who this helps the most

The savings follow the riders. 59% start in Manhattan and 4% in the Bronx. Rides starting in the highest-income third of neighborhoods get 68% of the savings, and the lowest-income third get 11%. Ride for ride, the cap does a little more in lower-income neighborhoods, where rides run a bit longer. The average ride starting there saves 66 cents, against 51 cents in the highest-income third.

<cb-savings-map></cb-savings-map>

## What the city paid

Lyft pays the city a small share of Citi Bike revenue, $4.2 million in 2025, plus $1 million a year for the parking meters its docks replaced. The amended contract isn't public, but by the Mayor's description Lyft now keeps the first $5.25 million of the city's share and stops paying for the meters. The share is projected to stay under that line through 2029, so in practice the city collects nothing. Lyft covers the rest out of a system that earned it $24.7 million in 2025.

<cb-ledger></cb-ledger>

## What comes next

The cap covers members only. Pay-per-ride riders take 17% of all rides and pay what they paid before. Nearly six in ten New Yorkers now live within a quarter mile of a station, though Staten Island still has none.

The contract ends in May 2029, and the city will have to decide how bike share works after that. Int. 656, a bill before the Council, would cap member rides at the subway fare for up to an hour. By my estimate, that would save members [about $4 million to $6 million a year](/gizmo/citi-bike-price-cap/methodology#what-int-656-would-add) more than the deal does. Giving up a few million dollars a year, and leaning on Lyft's margin, bought riders about twice what the same money would have done as cash. The next contract can make that trade again, at a larger scale, and for the riders this one leaves out.

The method, sources, and code are in the [methodology notes](/gizmo/citi-bike-price-cap/methodology).
`;
