# Accounting export

- One row per order, for the accountant's Excel, which is set to German. Any other form opens as one column.
- Separator is `;`. The first row is exactly `Number;Date;Customer;Total`.
- Totals use a decimal comma and always two digits, without a currency sign or thousands mark: `1234,50`.
- Dates are written day first: `31.12.2026`.
- Rows end with `\r\n`. Her import tool joins all rows otherwise.
- Cancelled orders stay in the file with total `0,00`, because the tax office wants numbers without gaps.
- A customer name that contains `;` is put between double quotes.
- She imports on the first working day of the month, before 10:00. Do not change the form in the last week of a month.
- Decided with the accountant on 2026-04-14. The older form with dots and commas is dropped and must not come back as an option.
- The file name does not matter to her tool, but she sorts by it: `orders-2026-12.csv`.
- She does not want a total row at the end. The import counts it as an order.
- Questions about tax columns go to her directly, not to the office.
