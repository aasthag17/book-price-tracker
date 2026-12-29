# Book Price Tracker

Scrapes [books.toscrape.com](https://books.toscrape.com), a site made for scraping
practice, keeps a price history and reports what changed. Built with AI help.

## Features
- Follows pagination and checks robots.txt
- Retries temporary errors and waits between requests
- Removes duplicates by URL
- Stores every run in SQLite and detects price changes
- Exports CSV and prints a summary with the cheapest 5-star books
- Stops with a clear message if the page layout changes

## Run
    pip install -r requirements.txt
    python scraper.py --pages 2    # quick test
    python scraper.py              # all pages

## Test
    pytest
