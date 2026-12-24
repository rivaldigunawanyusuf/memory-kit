# Business day

- A business day runs from 04:00 to 03:59 the next morning, because the night shift bakes for the day that started before.
- An order created on 2 May at 03:30 belongs to 1 May. One created at 04:00 belongs to 2 May.
- Sales of a day leave out orders with status `cancelled`.
- Refunds are taken off the day the order was created, not the day of the refund. Marit compares these figures with the till.
- All times are local time of the bakery, stored without a time zone. There is one bakery and it does not move.
- On the night the clock goes back, the hour that happens twice is counted once with the day before. The difference was accepted on 2026-10-26.
- The week starts on Monday in every report.
- The bakery is closed on 1 January, Good Friday and 25 December. A day without sales on those dates is correct.
- Monthly figures use business days too, so the first four hours of a month belong to the month before.
- The old spreadsheet used midnight. Its numbers from before 2026-02 do not match and nobody should try to make them match.
