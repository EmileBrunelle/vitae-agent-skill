// Source of cv.pdf, written in plain Typst WITHOUT vitae's lib: a "foreign" CV.
// Planted defects (do not fix): (1) the EXPERIENCE heading is letterspaced
// (tracking: 0.6em, extracted as "E X P E R I E N C E"); (2) the Accounts Payable Clerk date range sits alone
// on a line after that role's bullets, away from its title.
#set page(paper: "us-letter", margin: 2cm)
#set text(font: "Liberation Sans", size: 10.5pt, lang: "en")
#set par(spacing: 0.7em)
#let h(t) = [#v(8pt) #text(weight: "bold", size: 12pt)[#t] #v(-4pt) #line(length: 100%, stroke: 0.5pt) #v(-2pt)]

#align(center)[#text(size: 20pt, weight: "bold")[Mathis Delacroix] \
Trois-Rivières, Québec · (819) 555-0177 · mathis.delacroix\@example.com]

#h[SUMMARY]
Accounts payable clerk with 6 years in a mid-size distribution company. Detail-oriented, reliable, comfortable with deadlines.

#h(text(tracking: 0.6em)[EXPERIENCE])
*Accounts Payable Clerk* — Distribution Laurentides (fictional), Trois-Rivières

- Processes about 400 supplier invoices a month and matches them to purchase orders and receipts.
- Answers supplier inquiries and resolves payment disputes within 3 business days.
- Prepares the weekly payment run for approval by the controller.
- Reconciles the 3 bank accounts every month and clears unmatched items; prepares accrual entries for the month-end close; builds Excel pivot tables to track overdue invoices.

2020 – present

*Accounting Clerk* — Atelier Boisvert inc. (fictional), Shawinigan \
2017 – 2020
- Entered sales and purchase invoices in the accounting software (Sage 50).
- Filed and archived supporting documents; supported the annual audit of a 12-person firm.

#h[EDUCATION]
*DEC in Accounting and Management Technology* — Cégep de Trois-Rivières (fictional) \
2014 – 2017

#h[SKILLS]
Sage 50, Excel, accounts payable, supplier relations, French (native), English (working)
