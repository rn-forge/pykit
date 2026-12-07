"""Tests for rn_forge.web.pagination."""

import base64
import json

import pytest
from assertpy import assert_that
from rn_forge.web.exceptions import InvalidCursor
from rn_forge.web.pagination import (
    Cursor,
    Page,
    clamp_page_size,
    decode_cursor,
    encode_cursor,
    next_link_header,
)

pytestmark = pytest.mark.unit


# --- the cursor codec -----------------------------------------------------


def test_a_non_serialisable_sort_value_raises_instead_of_encoding_its_repr():
    with pytest.raises(TypeError):
        encode_cursor((object(),), "a1")  # type: ignore[arg-type]


def test_round_trip():
    token = encode_cursor(("2026-09-11T10:00:00Z",), "a1")
    assert_that(decode_cursor(token)).is_equal_to(
        Cursor(sort_keys=("2026-09-11T10:00:00Z",), entity_id="a1")
    )


@pytest.mark.parametrize(
    "keys",
    [(), ("a",), (3,), (1.5,), (True,), (False,), (None,), ("a", 10, 2.5, True, None)],
    ids=["empty", "str", "int", "float", "true", "false", "null", "mixed"],
)
def test_every_sort_value_type_round_trips_with_its_json_type(keys):
    cursor = decode_cursor(encode_cursor(keys, "1", "a,b desc"))

    assert_that(cursor.sort_keys).is_equal_to(keys)
    assert_that([type(v) for v in cursor.sort_keys]).is_equal_to(
        [type(v) for v in keys]
    )
    assert_that(cursor.order_by).is_equal_to("a,b desc")


def test_the_token_is_url_safe():
    """It goes in a query string; base64's `+` and `/` would need escaping."""
    token = encode_cursor(("z" * 40,), "éè")
    assert_that(token).does_not_contain("+").does_not_contain("/")


def test_encoding_is_stable_for_the_same_input():
    # urlsafe base64 of b'{"id":"1","k":["k"]}'.
    expected = "eyJpZCI6IjEiLCJrIjpbImsiXX0="

    assert_that(encode_cursor(("k",), "1")).is_equal_to(expected)
    assert_that(decode_cursor(expected)).is_equal_to(
        Cursor(sort_keys=("k",), entity_id="1")
    )
    assert_that(encode_cursor(("k",), "1")).is_equal_to(expected)


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ("!!!not base64!!!", "not base64"),
        (base64.urlsafe_b64encode(b"not json").decode(), "base64 of non-JSON"),
        (base64.urlsafe_b64encode(b'["a","b"]').decode(), "JSON of a non-object"),
        (base64.urlsafe_b64encode(b'"a string"').decode(), "JSON of a scalar"),
        (base64.urlsafe_b64encode(b'{"k":["x"]}').decode(), "missing the id key"),
        (base64.urlsafe_b64encode(b'{"id":"x"}').decode(), "missing the sort key"),
        (base64.urlsafe_b64encode(b'{"k":"x","id":"1"}').decode(), "old single value"),
        (base64.urlsafe_b64encode(b'{"k":{"a":1},"id":"1"}').decode(), "k an object"),
        (base64.urlsafe_b64encode(b'{"k":null,"id":"1"}').decode(), "k null"),
        (base64.urlsafe_b64encode(b'{"k":[[1]],"id":"1"}').decode(), "nested value"),
        (base64.urlsafe_b64encode(b'{"k":[{}],"id":"1"}').decode(), "object value"),
        (base64.urlsafe_b64encode(b"null").decode(), "JSON null"),
        ("", "empty"),
    ],
)
def test_every_malformed_input_class_raises_invalid_cursor(raw, why):
    """Missing one of these turns a tampered token into a 500."""
    assert_that(decode_cursor).described_as(why).raises(InvalidCursor).when_called_with(
        raw
    )


def test_a_tampered_token_does_not_leak_its_contents():
    token = base64.urlsafe_b64encode(json.dumps({"k": ["x"]}).encode()).decode()
    try:
        decode_cursor(token)
    except InvalidCursor as exc:
        assert_that(exc.message).is_equal_to("Malformed page token")


# --- clamp_page_size ------------------------------------------------------


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (None, 20),  # unspecified
        (0, 20),  # non-positive is unspecified
        (-5, 20),  # ditto
        (1, 1),  # below the default
        (20, 20),  # at the default
        (50, 50),  # between default and cap
        (100, 100),  # at the cap
        (1000, 100),  # above the cap: clamped, never rejected
    ],
)
def test_clamp_page_size(requested, expected):
    assert_that(clamp_page_size(requested, default=20, cap=100)).is_equal_to(expected)


def test_a_default_above_the_cap_is_itself_clamped():
    assert_that(clamp_page_size(None, default=500, cap=100)).is_equal_to(100)


# --- the page envelope ----------------------------------------------------


def test_page_body_carries_items_and_next_page_token():
    page = Page(items=[{"id": "1"}], next_page_token="tok")
    assert_that(page.as_body()).is_equal_to(
        {"items": [{"id": "1"}], "nextPageToken": "tok"}
    )


def test_the_last_page_has_a_null_next_page_token():
    """Present-and-null rather than omitted: a client's type must not change shape."""
    assert_that(Page(items=[], next_page_token=None).as_body()).is_equal_to(
        {"items": [], "nextPageToken": None}
    )


def test_total_size_is_omitted_when_none():
    assert_that(Page(items=[], next_page_token=None).as_body()).does_not_contain_key(
        "totalSize"
    )


def test_total_size_is_included_when_opted_into():
    page = Page(items=[], next_page_token=None, total_size=3)
    assert_that(page.as_body()["totalSize"]).is_equal_to(3)


def test_page_body_is_camel_case_and_omits_an_absent_total():
    page = Page(items=["a"], next_page_token="tok")
    assert_that(page.as_body()).is_equal_to({"items": ["a"], "nextPageToken": "tok"})


def test_page_body_keeps_a_null_next_page_token():
    page: Page[str] = Page(items=[], next_page_token=None)
    assert_that(page.as_body()).is_equal_to({"items": [], "nextPageToken": None})


def test_page_round_trips_through_its_body():
    page = Page[str](items=["a"], next_page_token="tok", total_size=1)
    assert_that(Page[str].model_validate(page.as_body())).is_equal_to(page)


def test_page_is_generic():
    page: Page[int] = Page(items=[1, 2], next_page_token=None)
    assert_that(page.items).is_equal_to([1, 2])


# --- the RFC 8288 Link header ---------------------------------------------


def test_next_link_header_appends_a_first_query_parameter():
    assert_that(next_link_header("https://api.example/items", "tok")).is_equal_to(
        '<https://api.example/items?pageToken=tok>; rel="next"'
    )


def test_next_link_header_appends_to_an_existing_query_string():
    assert_that(
        next_link_header("https://api.example/items?status=open", "tok")
    ).is_equal_to('<https://api.example/items?status=open&pageToken=tok>; rel="next"')


def test_next_link_header_escapes_the_token():
    value = next_link_header("https://api.example/items", "a b/c=")
    assert_that(value).contains("pageToken=a%20b%2Fc%3D")


def test_next_link_header_honours_a_custom_parameter_name():
    assert_that(next_link_header("https://x/y", "tok", param="cursor")).contains(
        "cursor=tok"
    )


def test_a_real_token_survives_the_link_header_round_trip():
    from urllib.parse import parse_qs, urlparse

    token = encode_cursor(("2026-09-11T10:00:00Z",), "a1")
    value = next_link_header("https://api.example/items", token)
    url = value[1 : value.index(">")]
    recovered = parse_qs(urlparse(url).query)["pageToken"][0]
    assert_that(decode_cursor(recovered).entity_id).is_equal_to("a1")


# --- orderBy (AIP-132) ----------------------------------------------------


def test_parse_order_by_reads_the_direction():
    from rn_forge.web.pagination import OrderField, parse_order_by

    allowed = ["displayName", "createTime"]
    assert_that(parse_order_by(" displayName desc ", allowed=allowed)).is_equal_to(
        (OrderField("displayName", descending=True),)
    )
    assert_that(parse_order_by("createTime", allowed=allowed)).is_equal_to(
        (OrderField("createTime"),)
    )


@pytest.mark.parametrize(
    "raw",
    ["secret", "id sideways", "id desc extra", "id,,", "id,", ",id", "id,secret"],
    ids=[
        "unlisted",
        "bad-direction",
        "extra-word",
        "empty-term",
        "trailing-comma",
        "leading-comma",
        "second-unlisted",
    ],
)
def test_parse_order_by_rejects_bad_input(raw):
    from rn_forge.web.exceptions import InvalidOrderBy
    from rn_forge.web.pagination import parse_order_by

    assert_that(parse_order_by).raises(InvalidOrderBy).when_called_with(
        raw, allowed=["id"]
    )


def test_parse_order_by_reads_several_terms_with_mixed_directions():
    from rn_forge.web.pagination import OrderField, parse_order_by

    terms = parse_order_by(
        " team , score desc,name asc ", allowed=["team", "score", "name"]
    )

    assert_that(terms).is_equal_to(
        (
            OrderField("team"),
            OrderField("score", descending=True),
            OrderField("name"),
        )
    )


@pytest.mark.parametrize("raw", ["team,team desc", "team,score,team"])
def test_parse_order_by_rejects_a_repeated_field(raw):
    from rn_forge.web.exceptions import InvalidOrderBy
    from rn_forge.web.pagination import parse_order_by

    with pytest.raises(InvalidOrderBy) as caught:
        parse_order_by(raw, allowed=["team", "score"])

    assert_that(caught.value.message).is_equal_to("orderBy names 'team' more than once")


def test_parse_order_by_rejects_an_empty_term_between_fields():
    from rn_forge.web.exceptions import InvalidOrderBy
    from rn_forge.web.pagination import parse_order_by

    with pytest.raises(InvalidOrderBy) as caught:
        parse_order_by("team,,score", allowed=["team", "score"])

    assert_that(caught.value.message).starts_with("Malformed orderBy term")


def test_format_order_by_is_canonical_for_several_terms():
    from rn_forge.web.pagination import OrderField, format_order_by

    terms = [OrderField("team"), OrderField("score", descending=True)]
    assert_that(format_order_by(terms)).is_equal_to("team,score desc")


@pytest.mark.parametrize("raw", [None, "", "  "])
def test_parse_order_by_blank_means_default_order(raw):
    from rn_forge.web.pagination import parse_order_by

    assert_that(parse_order_by(raw, allowed=["id"])).is_empty()


def test_cursor_carries_and_checks_its_order():
    from rn_forge.web.pagination import OrderField, check_cursor_order

    cursor = decode_cursor(encode_cursor(("2",), "2", "id desc"))
    check_cursor_order(cursor, [OrderField("id", descending=True)])
    assert_that(check_cursor_order).raises(InvalidCursor).when_called_with(cursor, [])


def test_a_token_with_the_wrong_number_of_values_is_rejected():
    from rn_forge.web.pagination import OrderField, check_cursor_order

    terms = [OrderField("team"), OrderField("score", descending=True)]
    cursor = decode_cursor(encode_cursor(("a",), "1", "team,score desc"))

    with pytest.raises(InvalidCursor) as caught:
        check_cursor_order(cursor, terms)

    assert_that(caught.value.message).is_equal_to("Malformed page token")


def test_a_token_with_one_value_per_term_passes_the_order_check():
    from rn_forge.web.pagination import OrderField, check_cursor_order

    terms = [OrderField("team"), OrderField("score", descending=True)]
    cursor = decode_cursor(encode_cursor(("a", None), "1", "team,score desc"))

    check_cursor_order(cursor, terms)
