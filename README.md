# einvoice-fields

Read the invoice number, seller, date, currency and totals from standalone UBL
or CII XML with Python. The same eight string fields come back for both
syntaxes. No network calls, database, or runtime dependencies outside Python.

**Deutsch** · Liest ausgewählte Kopfdaten aus E-Rechnungen, etwa im Format
XRechnung. Bruttobetrag und Zahlbetrag bleiben getrennt. Das Beispiel enthält
119,00 € brutto und eine Anzahlung von 20,00 €. Zu zahlen sind 99,00 €.

## Try it locally

Use an up-to-date Python 3.10+ and run from the checkout. The three XML files
in `examples/` are intentionally small fictional fixtures.

```sh
python -m einvoice_fields examples/invoice.xml
python -m einvoice_fields examples/cii.xml
python -m einvoice_fields examples/credit-note.xml
```

The first command prints this JSON object on one line.

```json
{
  "syntax": "UBL-Invoice",
  "number": "EX-0042",
  "type_code": "380",
  "issue_date": "2026-03-19",
  "seller": "Musterbüro Nord",
  "currency": "EUR",
  "gross": "119.00",
  "due": "99.00"
}
```

Pass `-` for binary standard input. On a read or extraction failure the CLI
writes a diagnostic to standard error and exits with status 2. An optional
`python -m pip install .` in a virtual environment also installs the
`einvoice-fields` command. Building uses setuptools.

## Checking a folder of invoices in Excel

Two XML files can have the same supplier, invoice number and gross total
but different amounts due. In the example above, a €20 prepayment brings
€119 down to €99. A second file showing €89 due deserves a closer look.

The Python reader here is free under the MIT license. We also offer an
optional [Aktenfein Excel skill on Agensi](https://www.agensi.io/skills/xrechnung-e-invoice-xml-to-excel-with-duplicate-checks)
($10 once) for agents with local file access, a terminal and Python 3.10+.
It groups possible duplicates across UBL and CII files and shows both
amounts alongside the source filenames. The listing includes a seven-file
example with German column labels.

## Python API

```python
from decimal import Decimal
from pathlib import Path
from einvoice_fields import MAX_BYTES, InvoiceError, extract

with Path("examples/cii.xml").open("rb") as source:
    data = source.read(MAX_BYTES + 1)
try:
    fields = extract(data)
except InvoiceError as error:
    print(error)
else:
    assert Decimal(fields["due"]) == Decimal("99.00")
```

## Field mapping

| Key | UBL 2 Invoice or CreditNote | UN/CEFACT CII 100 |
| --- | --- | --- |
| syntax | UBL-Invoice or UBL-CreditNote | CII |
| number | Header ID | ExchangedDocument ID |
| type_code | InvoiceTypeCode or CreditNoteTypeCode | TypeCode |
| issue_date | IssueDate | IssueDateTime with format 102, returned as YYYY-MM-DD |
| seller | RegistrationName, fallback to PartyName | SellerTradeParty Name |
| currency | DocumentCurrencyCode | InvoiceCurrencyCode |
| gross | TaxInclusiveAmount | GrandTotalAmount |
| due | PayableAmount | DuePayableAmount |

**Scope.** The reader uses namespace URIs and explicit header paths. Missing,
repeated or blank required values fail. Decimal text and signs are preserved,
including credit notes. An amount's explicit currency must match the document
currency. Amounts come from the document and are never recalculated.

The reader does not extract attachments from PDFs or validate schemas, tax,
arithmetic, payment status or XRechnung compliance. Examples omit most fields
required for a real invoice. Review values before use. The CLI prints invoice
data to stdout, so keep its output out of shared logs.

The XML parser rejects DTDs. Limits are 5 MiB input, depth 64, 100,000 elements
and 128 ordinary attributes per element. Keep Python and its Expat library
patched. Treat all output values as untrusted text when exporting elsewhere.

## Tests and contributions

```sh
python -m unittest discover -s tests -v
```

For a bug report, please provide a reduced, fictional XML sample and the
expected output. Do not upload customer data. Contributions that extend field
coverage should include fixtures for both formats when relevant.

[MIT license](LICENSE)
