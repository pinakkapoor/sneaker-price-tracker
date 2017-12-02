"""
analyze scraped price data
reads the csvs that scraper.py dumps and does basic trending

usage:
    python analyze.py prices.csv
    python analyze.py prices.csv --plot
    python analyze.py prices.csv --compare "jordan 1" "yeezy 350"
"""

import argparse
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np


def load_data(filepath):
    df = pd.read_csv(filepath)
    df['scraped_at'] = pd.to_datetime(df['scraped_at'])

    # normalize price column — stockx uses last_sale, ebay uses sale_price
    df['price'] = df['last_sale'].fillna(df.get('sale_price', np.nan))
    return df


def price_trend(df, shoe_name=None):
    """daily average price over time"""
    if shoe_name:
        df = df[df['name'].str.contains(shoe_name, case=False, na=False)]

    daily = df.set_index('scraped_at').resample('D')['price'].agg(['mean', 'count', 'min', 'max'])
    daily = daily.dropna()
    return daily


def profit_analysis(df, retail_price):
    """
    calculate profit margins assuming you buy at retail and sell at market
    accounts for stockx seller fee (~9.5%) and shipping (~$14)
    """
    df = df.copy()
    df['gross_profit'] = df['price'] - retail_price
    df['stockx_fee'] = df['price'] * 0.095
    df['shipping'] = 14.0
    df['net_profit'] = df['gross_profit'] - df['stockx_fee'] - df['shipping']
    df['margin_pct'] = (df['net_profit'] / retail_price) * 100

    print(f'\n--- profit analysis (retail: ${retail_price}) ---')
    print(f'  avg market price: ${df["price"].mean():.2f}')
    print(f'  avg gross profit: ${df["gross_profit"].mean():.2f}')
    print(f'  avg net profit:   ${df["net_profit"].mean():.2f} (after fees)')
    print(f'  avg margin:       {df["margin_pct"].mean():.1f}%')
    print(f'  profitable:       {(df["net_profit"] > 0).mean()*100:.0f}% of listings')

    return df


def plot_price_history(daily, title='Price History'):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)

    ax1.plot(daily.index, daily['mean'], color='#1976d2', linewidth=1.5)
    ax1.fill_between(daily.index, daily['min'], daily['max'], alpha=0.15, color='#1976d2')
    ax1.set_ylabel('Price ($)')
    ax1.set_title(title)

    ax2.bar(daily.index, daily['count'], color='#666', alpha=0.6, width=1)
    ax2.set_ylabel('# Sales')
    ax2.set_xlabel('Date')

    ax1.xaxis.set_major_locator(mdates.MonthLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig('price_history.png', dpi=150)
    print('saved plot to price_history.png')


def compare_shoes(df, names):
    """side-by-side price comparison"""
    fig, ax = plt.subplots(figsize=(12, 6))
    colors = ['#1976d2', '#d32f2f', '#388e3c', '#f57c00']

    for name, color in zip(names, colors):
        subset = df[df['name'].str.contains(name, case=False, na=False)]
        if subset.empty:
            print(f'no data found for "{name}"')
            continue
        daily = subset.set_index('scraped_at').resample('D')['price'].mean().dropna()
        ax.plot(daily.index, daily.values, label=name, color=color, linewidth=1.5)

    ax.set_ylabel('Avg Price ($)')
    ax.set_title('Price Comparison')
    ax.legend()
    plt.tight_layout()
    plt.savefig('price_comparison.png', dpi=150)
    print('saved comparison to price_comparison.png')


def top_movers(df, n=10):
    """find shoes with biggest price changes"""
    shoes = df.groupby('name').agg(
        first_price=('price', 'first'),
        last_price=('price', 'last'),
        avg_price=('price', 'mean'),
        num_sales=('price', 'count'),
    )
    shoes['change_pct'] = ((shoes['last_price'] - shoes['first_price']) / shoes['first_price']) * 100
    shoes = shoes[shoes['num_sales'] >= 3]  # need enough data points

    print(f'\n--- top {n} gainers ---')
    gainers = shoes.nlargest(n, 'change_pct')
    for name, row in gainers.iterrows():
        print(f'  {name[:50]:50s} {row["change_pct"]:+.1f}%  (${row["first_price"]:.0f} → ${row["last_price"]:.0f})')

    print(f'\n--- top {n} losers ---')
    losers = shoes.nsmallest(n, 'change_pct')
    for name, row in losers.iterrows():
        print(f'  {name[:50]:50s} {row["change_pct"]:+.1f}%  (${row["first_price"]:.0f} → ${row["last_price"]:.0f})')


def main():
    parser = argparse.ArgumentParser(description='analyze scraped price data')
    parser.add_argument('file', help='csv file from scraper.py')
    parser.add_argument('--plot', action='store_true', help='generate price chart')
    parser.add_argument('--compare', nargs='+', help='compare multiple shoes')
    parser.add_argument('--retail', type=float, help='retail price for profit calc')
    parser.add_argument('--shoe', help='filter to specific shoe name')
    args = parser.parse_args()

    df = load_data(args.file)
    print(f'loaded {len(df)} records from {args.file}')
    print(f'sources: {df["source"].value_counts().to_dict()}')
    print(f'date range: {df["scraped_at"].min()} to {df["scraped_at"].max()}')

    if args.shoe:
        df = df[df['name'].str.contains(args.shoe, case=False, na=False)]
        print(f'filtered to {len(df)} records matching "{args.shoe}"')

    if args.retail:
        profit_analysis(df, args.retail)

    top_movers(df)

    if args.plot:
        daily = price_trend(df)
        title = f'Price History — {args.shoe}' if args.shoe else 'Price History (All Shoes)'
        plot_price_history(daily, title)

    if args.compare:
        compare_shoes(df, args.compare)


if __name__ == '__main__':
    main()
