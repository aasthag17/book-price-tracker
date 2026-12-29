from scraper import parse_page, save_to_db

PAGE = '''<article class="product_pod"><p class="star-rating Five"></p>
<h3><a href="a_1/index.html" title="A Book">A</a></h3><p class="price_color">£51.77</p>
<p class="availability">In stock</p></article>
<ul><li class="next"><a href="page-2.html">next</a></li></ul>'''


def test_parse_page():
    books, next_url = parse_page(PAGE, "https://example.com/catalogue/page-1.html")
    assert books[0]["title"] == "A Book"
    assert books[0]["price_gbp"] == 51.77
    assert books[0]["rating"] == 5
    assert next_url == "https://example.com/catalogue/page-2.html"


def test_price_change_is_detected(tmp_path):
    db = tmp_path / "t.db"
    book = {"url": "u", "title": "A", "price_gbp": 10.0, "rating": 5, "in_stock": True}
    assert save_to_db([book], db) == []
    changes = save_to_db([{**book, "price_gbp": 8.0}], db)
    assert changes[0][1] == 10.0
