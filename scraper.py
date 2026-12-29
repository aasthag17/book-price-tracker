"""Track book prices on books.toscrape.com (a practice site made for scraping)."""
import argparse
import csv
import logging
import sqlite3
import time
from datetime import datetime, timezone
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
FIELDS = ["title", "price_gbp", "rating", "in_stock", "url"]
USER_AGENT = "student-practice-scraper/1.0"
log = logging.getLogger("scraper")


def make_session():
    """Session that retries temporary failures and identifies itself."""
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    for scheme in ("http://", "https://"):
        session.mount(scheme, HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = USER_AGENT
    return session


def parse_page(html, page_url):
    """Return the books on one page and the next page's URL (or None)."""
    soup = BeautifulSoup(html, "html.parser")
    books = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        price = card.select_one(".price_color").get_text(strip=True)
        books.append({
            "title": link["title"],
            "price_gbp": float(price.split("£")[-1]),
            "rating": RATINGS.get(card.select_one(".star-rating")["class"][1], 0),
            "in_stock": "In stock" in card.select_one(".availability").get_text(),
            "url": urljoin(page_url, link["href"]),
        })
    next_link = soup.select_one("li.next a")
    return books, urljoin(page_url, next_link["href"]) if next_link else None


def allowed_by_robots(session, url):
    """Respect robots.txt; a missing file means crawling is allowed."""
    response = session.get(urljoin(url, "/robots.txt"), timeout=15)
    if 400 <= response.status_code < 500:
        return True
    response.raise_for_status()
    rules = RobotFileParser()
    rules.parse(response.text.splitlines())
    return rules.can_fetch(USER_AGENT, url)


def scrape(start_url, max_pages, delay):
    session, url, seen, pages = make_session(), start_url, {}, 0
    if not allowed_by_robots(session, url):
        raise SystemExit("robots.txt does not allow scraping this page")
    while url and pages < max_pages:
        response = session.get(url, timeout=15)
        response.raise_for_status()
        response.encoding = "utf-8"
        books, url = parse_page(response.text, url)
        if not books:
            raise SystemExit("No books found: the page layout may have changed")
        for book in books:
            seen[book["url"]] = book  # the URL key removes duplicates
        pages += 1
        log.info("Page %d: %d books so far", pages, len(seen))
        time.sleep(delay)  # be polite to the server
    return list(seen.values())


def save_to_db(books, db_path):
    """Store this run and return (book, old_price) for every changed price."""
    db = sqlite3.connect(db_path)
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS prices (
            url TEXT, title TEXT, price_gbp REAL, rating INTEGER,
            in_stock INTEGER, scraped_at TEXT)""")
        changes, now = [], datetime.now(timezone.utc).isoformat()
        for book in books:
            last = db.execute(
                "SELECT price_gbp FROM prices WHERE url = ? ORDER BY rowid DESC LIMIT 1",
                (book["url"],)).fetchone()
            if last and last[0] != book["price_gbp"]:
                changes.append((book, last[0]))
            db.execute("INSERT INTO prices VALUES (?, ?, ?, ?, ?, ?)",
                       (book["url"], book["title"], book["price_gbp"],
                        book["rating"], book["in_stock"], now))
    db.close()
    return changes


def save_csv(books, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(books)


def summary(books, changes):
    """Short text report: averages, best-value picks and price changes."""
    average = sum(b["price_gbp"] for b in books) / len(books)
    lines = [f"Books: {len(books)}", f"Average price: £{average:.2f}",
             "Cheapest 5-star books:"]
    best = sorted((b for b in books if b["rating"] == 5), key=lambda b: b["price_gbp"])
    lines += [f"  £{b['price_gbp']:.2f}  {b['title']}" for b in best[:5]]
    lines.append(f"Price changes since last run: {len(changes)}")
    lines += [f"  {b['title']}: £{old:.2f} -> £{b['price_gbp']:.2f}" for b, old in changes]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-url", default=START_URL)
    parser.add_argument("--pages", type=int, default=50)
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--out", default="books.csv")
    parser.add_argument("--db", default="prices.db")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    books = scrape(args.start_url, args.pages, args.delay)
    changes = save_to_db(books, args.db)
    save_csv(books, args.out)
    print(summary(books, changes))


if __name__ == "__main__":
    main()
