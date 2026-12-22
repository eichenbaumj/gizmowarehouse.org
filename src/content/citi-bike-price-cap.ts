// LIVE since 2026-12-02; voice rewrite 2026-12-22. Every word outside the embeds counts toward the under-780-word cap (Joe, 2026-12-01; raised from 760 for the Int. 656 line, 2026-12-02); the gizmo test enforces it.
// Numbers come from gizmos/citi-bike-price-cap/pipeline (07_export.py writes public/data/citi-bike-price-cap/context.json),
// and the prose test checks each one against that file.
export default `
On November 23, Mayor Mamdani and Lyft agreed to cap what Citi Bike members pay for an e-bike ride. Starting January 19, 2027, a member ride of up to 45 minutes will cost no more than $3.65, and membership prices are frozen until the contract runs out in May 2029.

I wanted to know what kind of deal this was. The greatest micromobility coup in modern governance? A solid, pretty good thing? Or a drop in the bucket, where the city should have just handed people the cash?

I landed on solid, pretty good thing. City Hall says the cap would have saved riders $10,932,958 last year without any new city spending. Citi Bike publishes its trip data, so I priced all 26.2 million member e-bike rides from 2025 myself, and it holds up. I get $10.8 million to $11.4 million, depending on how you bill a partial minute.

The city does give up money that Lyft would otherwise pay it, $5 million to $6 million a year by my math. That's about $2 for riders for every $1 the city gives up, twice as good as handing out the same money as cash. (By the same math, Mayor Mamdani's public [grocery stores deliver 69 cents](/gizmo/nyc-public-grocery-new-math).)

The deal makes life just a little more affordable for tens of thousands of New Yorkers. If you ride as much as the average member, about 290 rides a year mostly on e-bikes, you come out about $110 a year ahead. By my estimate, that's 20,000 to 50,000 members saving more than $100 a year.

## How a ride works from January 19

An e-bike costs members 27 cents a minute today, so 45 minutes runs $12.15. Under the cap the meter stops at $3.65, about 13 and a half minutes in.

<cb-price-curve></cb-price-curve>

## Who saves

The savings go to members who take longer rides, and add up for those who take a lot of them. Only 29% of member e-bike rides in 2025 were long enough to get cheaper.

<cb-durations></cb-durations>

At this year's prices, which the deal freezes, the cap is worth about $14.4 million a year to members on paper. It's probably closer to $11.8 million, because Lyft collected about 18% less for e-bike minutes in 2025 than list prices would produce. I'm not sure why.

Members also lose the 60 free e-bike minutes that come with an annual membership. If you mostly take short rides, you'll lose about $16 a year. The median member saves around $15 to $65 a year.

Weekday rush hours carry 42% of member e-bike rides and 37% of the savings. Rides between Manhattan and another borough already had a $5.40 cap, so a long bridge commute saves $1.75 a ride, not $8.50. Rides that stay in Manhattan get the most, 45% of the savings.

## What it means for you

<cb-calc></cb-calc>

## Who this helps the most

People like my friends, who live in or near Manhattan and like to ride bicycles. Rides starting in Manhattan get 59% of the savings, and the Bronx gets 4%. The highest-income third of neighborhoods gets 68%, mostly because that's where the rides are.

Ride for ride, the cap does a little more in lower-income neighborhoods, where rides run a bit longer. The average ride starting there saves 66 cents, against 51 cents in the highest-income third.

<cb-savings-map></cb-savings-map>

## What the city paid

Lyft pays the city a small share of Citi Bike revenue, $4.2 million in 2025, plus $1 million a year for the parking meters its docks replaced. The amended contract isn't public, so I'm going by the Mayor's description. Lyft now keeps the first $5.25 million of the city's share, stops paying for the meters, and gets ad space on station panels. I don't expect the share to pass that line before the contract ends, so the city collects nothing.

Lyft covers the rest out of its own margin, which is how riders end up with more than the city gave up.

<cb-ledger></cb-ledger>

## What comes next

If you pay by the ride, the cap doesn't cover you, and those are 17% of all rides. Nearly six in ten New Yorkers now live within a quarter mile of a station, though Staten Island still has none.

Int. 656, a bill before the Council, would cap member rides at the subway fare for up to an hour. I estimate that would save members [about $4 million to $6 million a year](/gizmo/citi-bike-price-cap/methodology#what-int-656-would-add) more than the deal does.

The city has to decide how bike share works after May 2029. I'd make this trade again, bigger, and bring in the people who pay by the ride.

The math, sources, and code are in the [methodology notes](/gizmo/citi-bike-price-cap/methodology).
`;
