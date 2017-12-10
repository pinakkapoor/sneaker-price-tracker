"""
scrapes sneaker prices from StockX and eBay
run this on a schedule to track price trends

usage:
    python scraper.py --source stockx --query "jordan 1 bred"
    python scraper.py --source ebay --query "yeezy 350" --max-results 50
    python scraper.py --source all --query "air max 97" --output prices.csv
"""

import argparse
import csv
import json
import os
import time
from datetime import datetime

import requests
from bs4 import BeautifulSoup

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_13_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/62.0.3202.94 Safari/537.36'
}


def scrape_stockx(query, max_results=20):
    """
    search stockx and pull current asks/bids/last sale
    note: stockx doesn't have a public API so this scrapes search results
    they might block you if you hammer it
    """
    results = []
    search_url = 'https://stockx.com/api/browse'
    params = {
        '_search': query,
        'page': 1,
        'resultsPerPage': min(max_results, 40),
        'dataType': 'product',
    }

    try:
        resp = requests.get(search_url, params=params, headers=HEADERS, timeout=15)
        if resp.status_code == 403:
            print('[stockx] got blocked (403). try again later or use a proxy')
            return results

        data = resp.json()
        products = data.get('Products', [])

        for p in products[:max_results]:
            market = p.get('market', {})
            result = {
                'source': 'stockx',
                'name': p.get('title', ''),
                'style_id': p.get('styleId', ''),
                'colorway': p.get('colorway', ''),
                'retail_price': p.get('retailPrice', None),
                'lowest_ask': market.get('lowestAsk', None),
                'highest_bid': market.get('highestBid', None),
                'last_sale': market.get('lastSale', None),
                'sales_last_72h': market.get('salesLast72Hours', None),
                'url': f"https://stockx.com/{p.get('urlKey', '')}",
                'scraped_at': datetime.now().isoformat(),
            }
            results.append(result)

        print(f'[stockx] got {len(results)} results for "{query}"')

    except requests.RequestException as e:
        print(f'[stockx] request failed: {e}')
    except (json.JSONDecodeError, KeyError) as e:
        print(f'[stockx] parse error: {e}')

    return results


def scrape_ebay(query, max_results=20, condition='new'):
    """
    search ebay completed listings to get actual sale prices
    condition: 'new', 'used', 'all'
    """
    results = []
    base_url = 'https://www.ebay.com/sch/i.html'
    params = {
        '_nkw': query,
        '_sop': 13,  # sort by price+shipping lowest
        'LH_Sold': 1,  # completed/sold listings only
        'LH_Complete': 1,
        '_ipg': min(max_results, 50),
    }

    if condition == 'new':
        params['LH_ItemCondition'] = 1000

    try:
        resp = requests.get(base_url, params=params, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, 'html.parser')
        listings = soup.select('.s-item')

        for item in listings[:max_results]:
            title_el = item.select_one('.s-item__title')
            price_el = item.select_one('.s-item__price')
            link_el = item.select_one('.s-item__link')
            date_el = item.select_one('.s-item__ended-date, .s-item__endedDate')

            if not title_el or not price_el:
                continue

            title = title_el.get_text(strip=True)
            if title.lower() == 'shop on ebay':
                continue

            price_text = price_el.get_text(strip=True)
            # handle price ranges like "$150.00 to $200.00"
            price = parse_price(price_text)

            result = {
                'source': 'ebay',
                'name': title,
                'sale_price': price,
                'sold_date': date_el.get_text(strip=True) if date_el else None,
                'url': link_el['href'] if link_el else None,
                'scraped_at': datetime.now().isoformat(),
            }
            results.append(result)

        print(f'[ebay] got {len(results)} sold listings for "{query}"')

    except requests.RequestException as e:
        print(f'[ebay] request failed: {e}')

    return results


def parse_price(price_str):
    """extract numeric price from strings like '$150.00' or '$150.00 to $200.00'"""
    import re
    prices = re.findall(r'\$[\d,]+\.?\d*', price_str)
    if not prices:
        return None
    # take the first (lowest) price
    return float(prices[0].replace('$', '').replace(',', ''))


def save_results(results, output_file):
    """append results to csv"""
    if not results:
        print('no results to save')
        return

    file_exists = os.path.exists(output_file)
    fieldnames = results[0].keys()

    with open(output_file, 'a', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        if not file_exists:
            writer.writeheader()
        writer.writerows(results)

    print(f'saved {len(results)} results to {output_file}')


def print_summary(results):
    """quick price summary"""
    if not results:
        return

    prices = []
    for r in results:
        p = r.get('last_sale') or r.get('sale_price')
        if p:
            prices.append(float(p))

    if prices:
        print(f'\n--- price summary ({len(prices)} data points) ---')
        print(f'  avg:    ${sum(prices)/len(prices):.2f}')
        print(f'  min:    ${min(prices):.2f}')
        print(f'  max:    ${max(prices):.2f}')
        print(f'  median: ${sorted(prices)[len(prices)//2]:.2f}')


def main():
    parser = argparse.ArgumentParser(description='scrape sneaker prices')
    parser.add_argument('--source', choices=['stockx', 'ebay', 'all'], default='all')
    parser.add_argument('--query', '-q', required=True, help='search query')
    parser.add_argument('--max-results', '-n', type=int, default=20)
    parser.add_argument('--output', '-o', default='prices.csv')
    args = parser.parse_args()

    all_results = []

    if args.source in ('stockx', 'all'):
        results = scrape_stockx(args.query, args.max_results)
        all_results.extend(results)
        if args.source == 'all':
            time.sleep(3)  # stockx will block you

    if args.source in ('ebay', 'all'):
        results = scrape_ebay(args.query, args.max_results)
        all_results.extend(results)

    print_summary(all_results)
    save_results(all_results, args.output)


if __name__ == '__main__':
    main()
