"""Read selected header fields from a standalone UBL or CII XML document."""
from datetime import date
import re
from xml.etree import ElementTree as ET
from xml.parsers import expat

__all__ = ["extract", "InvoiceError", "MAX_BYTES"]
MAX_BYTES = 5 * 1024 * 1024
UBL = "urn:oasis:names:specification:ubl:schema:xsd:"
CEFACT = "urn:un:unece:uncefact:data:standard:"
NS = {
    "cbc": UBL + "CommonBasicComponents-2",
    "cac": UBL + "CommonAggregateComponents-2",
    "rsm": CEFACT + "CrossIndustryInvoice:100",
    "ram": CEFACT + "ReusableAggregateBusinessInformationEntity:100",
    "udt": CEFACT + "UnqualifiedDataType:100",
}
ROOTS = {
    f"{{{UBL}Invoice-2}}Invoice": "UBL-Invoice",
    f"{{{UBL}CreditNote-2}}CreditNote": "UBL-CreditNote",
    f"{{{NS['rsm']}}}CrossIndustryInvoice": "CII",
}


class InvoiceError(ValueError):
    """Unsupported XML, a missing field or an ambiguous value."""


def _parse(data):
    if not isinstance(data, bytes):
        raise TypeError("Pass the original XML bytes")
    if len(data) > MAX_BYTES:
        raise InvoiceError("XML exceeds 5 MiB")
    builder = ET.TreeBuilder()
    parser = expat.ParserCreate(namespace_separator="}")
    depth = count = 0

    def start(name, attrs):
        nonlocal count, depth
        count += 1
        depth += 1
        if depth > 64 or count > 100_000 or len(attrs) > 128:
            raise InvoiceError("XML complexity limit exceeded")
        builder.start(expanded(name), {expanded(k): v for k, v in attrs.items()})

    def end(name):
        nonlocal depth
        builder.end(expanded(name))
        depth -= 1

    def expanded(name):
        return "{" + name if "}" in name else name

    def forbidden(*_):
        raise InvoiceError("DTDs and external entities are unsupported")

    parser.StartDoctypeDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = builder.data
    try:
        parser.Parse(data, True)
        return builder.close()
    except (expat.ExpatError, LookupError, UnicodeError) as err:
        raise InvoiceError("Malformed XML or unsupported encoding") from err


def _one(parent, path, *, optional=False):
    for part in path.split("/"):
        matches = parent.findall(part, NS)
        if not matches and optional:
            return None
        if len(matches) != 1:
            raise InvoiceError(f"Expected one {part}, got {len(matches)}")
        parent = matches[0]
    return parent


def _value(node):
    if len(node) or not (node.text or "").strip():
        raise InvoiceError("Expected a non-empty text field")
    return node.text.strip()


def _amount(node, currency):
    if node.get("currencyID", currency) != currency:
        raise InvoiceError("Amount currency differs from document currency")
    amount = _value(node)
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", amount):
        raise InvoiceError("Expected a decimal amount")
    return amount


def _date(node, compact):
    raw = _value(node)
    if compact:
        if node.get("format") != "102" or not re.fullmatch("[0-9]{8}", raw):
            raise InvoiceError("Expected CII date with format 102")
        raw = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    if not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
        raise InvoiceError("Expected an ISO calendar date")
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as err:
        raise InvoiceError("Invalid calendar date") from err


def extract(xml: bytes) -> dict[str, str]:
    """Extract eight strings. Amounts preserve decimal precision and source signs."""
    root = _parse(xml)
    kind = ROOTS.get(root.tag)
    if not kind:
        raise InvoiceError("Expected UBL Invoice, UBL CreditNote or CII 100")
    if kind == "CII":
        doc = _one(root, "rsm:ExchangedDocument")
        number = _one(doc, "ram:ID")
        code = _one(doc, "ram:TypeCode")
        issued = _one(doc, "ram:IssueDateTime/udt:DateTimeString")
        tx = _one(root, "rsm:SupplyChainTradeTransaction")
        seller = _one(tx, "ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:Name")
        settlement = _one(tx, "ram:ApplicableHeaderTradeSettlement")
        currency = _value(_one(settlement, "ram:InvoiceCurrencyCode"))
        total = _one(settlement, "ram:SpecifiedTradeSettlementHeaderMonetarySummation")
        gross = _one(total, "ram:GrandTotalAmount")
        due = _one(total, "ram:DuePayableAmount")
    else:
        number = _one(root, "cbc:ID")
        code = _one(root, "cbc:InvoiceTypeCode" if kind == "UBL-Invoice" else "cbc:CreditNoteTypeCode")
        issued = _one(root, "cbc:IssueDate")
        party = _one(root, "cac:AccountingSupplierParty/cac:Party")
        seller = _one(party, "cac:PartyLegalEntity/cbc:RegistrationName", optional=True)
        if seller is None:
            seller = _one(party, "cac:PartyName/cbc:Name")
        currency = _value(_one(root, "cbc:DocumentCurrencyCode"))
        total = _one(root, "cac:LegalMonetaryTotal")
        gross = _one(total, "cbc:TaxInclusiveAmount")
        due = _one(total, "cbc:PayableAmount")
    if not re.fullmatch("[A-Z]{3}", currency):
        raise InvoiceError("Expected a three-letter currency code")
    return {
        "syntax": kind,
        "number": _value(number),
        "type_code": _value(code),
        "issue_date": _date(issued, kind == "CII"),
        "seller": _value(seller),
        "currency": currency,
        "gross": _amount(gross, currency),
        "due": _amount(due, currency),
    }
