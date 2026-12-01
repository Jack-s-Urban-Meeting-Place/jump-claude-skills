# BOM.md and the DigiKey CSVs

## Looking parts up on DigiKey

- WebFetch works on digikey.com pages. Product detail pages
  (`https://www.digikey.com/en/products/detail/<maker>/<mfr-pn>/<id>`) give the DigiKey part number
  (ends in `-ND`), price, and stock. Keyword search pages
  (`https://www.digikey.com/en/products/result?keywords=<mfr-pn>`) often show one result and may omit the
  DigiKey number, so follow up on the detail page.
- For more than ~5 parts, hand the lookups to one subagent with a precise list (what's already known,
  what's needed per item: DigiKey #, maker + part #, description, qty-1 price, stock, URL).
- Check stock and lead time. Flag "not stocked / N-week lead time" items and offer an in-stock alternative
  or another store (Adafruit, Amazon, hardware store).
- Prefer cut-tape (`CT-ND`) numbers for small passives; tape-and-reel (`TR-ND`) starts at thousands.
- Check obsolete parts: DigiKey still lists them, with no price or stock.
- Record the date prices were checked; they drift.

## Table layout

```markdown
| # | Qty | What it is | Why we need it | DigiKey part # | Maker / part # | Each | Line total |
```

Sections, in order: **Must buy (DigiKey)** with a Subtotal row; **Skip these if the shop already has them**
(wire, heat shrink) with a "with both of these" total; **Optional**; **Already on hand**; **Not from DigiKey:
hardware store** (H-numbers, with what/why, bought after measuring on site); **Things to know before
ordering** (cutting plans, safety notes like "this current must not go through the breadboard", fallbacks,
and "Removed since the first version" so old orders make sense).

Add the cost totals by hand and double-check the arithmetic. State them in the README too.

## CSV format

DigiKey's cart "Upload a file" / BOM Manager accepts:

```
Quantity,Digi-Key Part Number,Customer Reference
1,1528-2689-ND,PLAY Button #1 electromagnet 5V
```

Put the project name and BOM number in Customer Reference; it prints on the packing slip.

- `bom-digikey.csv` is always the **complete** list for building one from scratch.
- When an order has already been placed and the design changes, write `bom-digikey-order2.csv` (3, ...)
  with **only** the new or changed parts, and list the orders in BOM.md under "Orders so far", saying
  what each contained and what happened to parts that are no longer used (for example "keep as bench power").
