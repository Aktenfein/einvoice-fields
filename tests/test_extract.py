from pathlib import Path
import json
import subprocess
import sys
import unittest

from einvoice_fields import extract, InvoiceError, MAX_BYTES

BASE = Path(__file__).resolve().parents[1]
UBL = (BASE / "examples/invoice.xml").read_bytes()
CII = (BASE / "examples/cii.xml").read_bytes()
CREDIT = (BASE / "examples/credit-note.xml").read_bytes()


class Extract(unittest.TestCase):
    def test_equivalent_invoices(self):
        for xml, kind in [(UBL, "UBL-Invoice"), (CII, "CII")]:
            with self.subTest(kind=kind):
                self.assertEqual(extract(xml), {
                    "syntax": kind, "number": "EX-0042", "type_code": "380",
                    "seller": "Musterbüro Nord", "issue_date": "2026-03-19",
                    "currency": "EUR", "gross": "119.00", "due": "99.00"
                })

    def test_credit_sign_preserved(self):
        fields = extract(CREDIT)
        self.assertEqual((fields["syntax"], fields["type_code"], fields["due"]),
                         ("UBL-CreditNote", "381", "9.90"))

    def test_precision(self):
        value = b"-123456789012345678.0020"
        self.assertEqual(extract(UBL.replace(b"99.00", value))["due"], value.decode())

    def test_prefix_independence(self):
        self.assertEqual(extract(CII.replace(b"ram:", b"agg:").replace(b"xmlns:ram=", b"xmlns:agg=")),
                         extract(CII))

    def test_trade_name_fallback(self):
        trade = UBL.replace(b"PartyLegalEntity", b"PartyName").replace(b"RegistrationName", b"Name")
        self.assertEqual(extract(trade)["seller"], "Musterbüro Nord")

    def test_invalid_or_ambiguous(self):
        for xml in (
            b"", b"<Invoice/>", UBL[:-15], UBL.replace(b"Invoice-2", b"Invoice-7"),
            UBL.replace(b"EX-0042", b" "), UBL.replace(b"EX-0042", b"<nested/>"),
            UBL.replace(b"EX-0042", b"X</cbc:ID><cbc:ID>Y"),
            UBL.replace(b"<cbc:ID>EX-0042</cbc:ID>", b""),
            UBL.replace(b"2026-03-19", b"2026-02-29"), CII.replace(b"102", b"203"),
            CII.replace(b"20260319", b"2026-03-19"), CII.replace(b"EUR", b"???"),
            CII.replace(b"DuePayableAmount", b"NotPayableAmount"),
            UBL.replace(b'currencyID="EUR"', b'currencyID="USD"'),
            UBL.replace(b"99.00", b"99,00"), CII.replace(b"119.00", b"NaN"),
            CII.replace(b"119.00", b"1e10"),
        ):
            with self.subTest(size=len(xml)), self.assertRaises(InvoiceError):
                extract(xml)

    def test_utf16(self):
        data = UBL.decode().replace("UTF-8", "UTF-16").encode("utf-16")
        self.assertEqual(extract(data), extract(UBL))

    def test_dtd_rejected(self):
        xml = UBL.decode().replace("<Invoice ", '<!DOCTYPE Invoice [<!ENTITY x "test">]><Invoice ')
        for data in (xml.encode(), xml.replace("UTF-8", "UTF-16").encode("utf-16")):
            with self.assertRaisesRegex(InvoiceError, "DTD"):
                extract(data)

    def test_limits(self):
        for xml in (b" " * (MAX_BYTES + 1), b"<x>" * 65 + b"</x>" * 65,
                    b"<x>" + b"<a/>" * 100000 + b"</x>"):
            with self.assertRaisesRegex(InvoiceError, "limit|MiB"):
                extract(xml)

    def test_cli(self):
        for data in (UBL, CII, CREDIT, b"broken"):
            run = subprocess.run([sys.executable, "-m", "einvoice_fields", "-"],
                                 input=data, capture_output=True, cwd=BASE, timeout=10)
            if data == b"broken":
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, b"")
                self.assertNotIn(data, run.stderr)
            else:
                self.assertEqual(run.returncode, 0)
                self.assertEqual(json.loads(run.stdout), extract(data))
