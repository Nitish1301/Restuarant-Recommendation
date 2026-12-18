from app.services.search import parse


def test_budget_parser_understands_natural_language_budget():
    query = parse("my budget is 300 and veg thali best in bhopal")
    assert query["budget"] == 300
    assert query["veg"] is True
    assert "thali" in query["terms"]
    assert query["location"] == "bhopal"


def test_budget_parser_handles_under_rupees():
    assert parse("best thali under ₹250") ["budget"] == 250


def test_no_budget_is_reported_when_absent():
    assert parse("find nearby cafes") ["budget"] is None


def test_brand_query_is_detected_as_exact_restaurant_search():
    parsed = parse("myfroyoland near me")
    assert parsed["intent"] == "restaurant_name_search"
    assert parsed["restaurant_name"] == "myfroyoland"
    assert parsed["terms"] == []


def test_food_query_is_classified_and_keeps_relevant_term():
    parsed = parse("veg thali under 300 near me")
    assert parsed["intent"] == "food_search"
    assert "thali" in parsed["terms"]
    assert parsed["budget"] == 300


def test_general_restaurant_query_is_not_mistaken_for_a_brand():
    parsed = parse("restaurants near me")
    assert parsed["intent"] == "general_discovery"
    assert parsed["restaurant_name"] is None


def test_food_brand_with_category_word_is_still_exact_name_search():
    parsed = parse("Pizza Hut near me")
    assert parsed["intent"] == "restaurant_name_search"
    assert parsed["restaurant_name"] == "pizza hut"
