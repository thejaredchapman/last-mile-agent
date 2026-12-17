import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from last_mile.data.generate import generate, write
from legacy_oms.app import create_app

ORDER = next(o for o in generate()["orders"] if o["status"] == "D")
ONO = ORDER["order_no"]
SKU = ORDER["items"][0]["sku"]


@pytest.fixture
def paths(tmp_path):
    seed = tmp_path / "seed.json"
    write(seed)
    return tmp_path / "oms.db", seed


@pytest.fixture
def client(paths):
    return TestClient(create_app(*paths))


def send(client, body):
    response = client.post("/oms/svc", content=body)
    assert response.status_code == 200
    return ET.fromstring(response.content)


def request(op, ono=ONO, extra=""):
    return f"<REQ><OP>{op}</OP><ONO>{ono}</ONO>{extra}</REQ>"


RETURN_LINE = f'<ITM SKU="{SKU}" QTY="1"/>'
VALID = {"ORDQ": "", "RTNC": RETURN_LINE, "RFDC": "<AMT>100</AMT>"}


def test_lookup_returns_order(client):
    reply = send(client, request("ORDQ"))
    assert reply.findtext("RC") == "00"
    assert reply.findtext("ORD/ONO") == ONO
    assert reply.findtext("ORD/DDT") == ORDER["delivered"]


@pytest.mark.parametrize(("op", "result"), [("RTNC", "RMA"), ("RFDC", "RFN")])
def test_write_succeeds_and_client_ref_shows_in_lookup(client, op, result):
    reply = send(client, request(op, extra=VALID[op] + "<CREF>t1-a</CREF>"))
    assert reply.findtext("RC") == "00"
    assert reply.findtext(result)
    order = send(client, request("ORDQ")).find("ORD")
    assert [n.get("CREF") for n in order.iter() if n.get("CREF") == "t1-a"] == ["t1-a"]


def test_repeated_refund_is_accepted_twice(client):
    """Deliberate legacy behaviour: duplicate protection belongs to our tool layer."""
    body = request("RFDC", extra="<AMT>100</AMT><CREF>same</CREF>")
    assert send(client, body).findtext("RFN") != send(client, body).findtext("RFN")


@pytest.mark.parametrize("op", VALID)
def test_not_found(client, op):
    assert send(client, request(op, "QM999999", VALID[op])).findtext("RC") == "10"


@pytest.mark.parametrize("op", VALID)
def test_bad_order_number_is_malformed(client, op):
    assert send(client, request(op, "nope", VALID[op])).findtext("RC") == "20"


@pytest.mark.parametrize(
    "body",
    [
        "",
        "not xml",
        "<REQ><OP>ORDQ</OP>",
        "<OTHER/>",
        '<!DOCTYPE REQ [<!ENTITY a "b">]><REQ><OP>&a;</OP></REQ>',
        '<?xml version="1.0" encoding="nope"?><REQ/>',
        "<REQ>" + "x" * 70_000 + "</REQ>",
    ],
)
def test_malformed_documents(client, body):
    assert send(client, body).findtext("RC") == "20"


@pytest.mark.parametrize(
    ("op", "extra"),
    [
        ("RTNC", ""),
        ("RTNC", f'<ITM SKU="{SKU}" QTY="0"/>'),
        ("RFDC", ""),
        ("RFDC", "<AMT>-5</AMT>"),
        ("RFDC", "<AMT>1.50</AMT>"),
        ("RFDC", "<AMT>100</AMT><CREF>has space</CREF>"),
    ],
)
def test_malformed_fields_write_nothing(client, op, extra):
    before = client.post("/oms/svc", content=request("ORDQ")).content
    assert send(client, request(op, extra=extra)).findtext("RC") == "20"
    assert client.post("/oms/svc", content=request("ORDQ")).content == before


def test_bad_line_rejects_the_whole_return(client):
    before = client.post("/oms/svc", content=request("ORDQ")).content
    extra = RETURN_LINE + '<ITM SKU="NOPE" QTY="1"/>'
    assert send(client, request("RTNC", extra=extra)).findtext("RC") == "30"
    assert client.post("/oms/svc", content=request("ORDQ")).content == before


def test_unknown_operation(client):
    assert send(client, request("ZZZZ")).findtext("RC") == "40"


def test_writes_survive_restart_until_seed_changes(paths):
    send(TestClient(create_app(*paths)), request("RFDC", extra="<AMT>100</AMT><CREF>keep</CREF>"))
    reply = send(TestClient(create_app(*paths)), request("ORDQ"))
    assert reply.find(".//RFD[@CREF='keep']") is not None
    write(paths[1], seed=7)
    restarted = TestClient(create_app(*paths))
    assert send(restarted, request("ORDQ")).find(".//RFD[@CREF='keep']") is None
