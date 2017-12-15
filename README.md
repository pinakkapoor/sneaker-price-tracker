# sneaker-price-tracker

scrapes sneaker prices from stockx and ebay so i can figure out what's worth buying for resale. built this for my side business — was doing everything manually in spreadsheets before and it was taking forever with 200+ listings to track.

## what it does

- pulls current asks/bids/last sale from stockx
- pulls completed (sold) listings from ebay
- saves everything to csv
- basic analysis: price trends, profit margins, top movers

## usage

```bash
# scrape stockx
python scraper.py -q "jordan 1 bred" --source stockx

# scrape ebay sold listings
python scraper.py -q "yeezy 350 zebra" --source ebay -n 50

# scrape both
python scraper.py -q "air max 97" --source all -o airmax_prices.csv

# analyze
python analyze.py prices.csv --plot
python analyze.py prices.csv --retail 160 --shoe "jordan 1"
python analyze.py prices.csv --compare "jordan 1" "yeezy 350"
```

## setup

```
pip install -r requirements.txt
```

## notes

- stockx doesn't have an official public api, so the scraper uses their browse endpoint. they might block you if you hit it too hard. add delays between requests
- ebay scraping gets completed/sold listings which is the closest thing to actual market price
- the profit analysis assumes stockx seller fees (~9.5%) + $14 shipping. adjust in analyze.py if you sell elsewhere

might add goat support later if their site is scrapable
