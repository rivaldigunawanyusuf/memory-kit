# Order numbers

- Form: `TW-YYMM-NNNN`, for example `TW-2612-0042`. Year and month come from the moment of creation.
- The counter has four digits and starts again at `0001` every month.
- The next number is the highest existing one of that month plus one, not the count of orders. Deleted test orders left gaps.
- Numbers are never used again, not even after an order is cancelled.
- Older orders have numbers such as `1187` without a prefix. Leave them as they are and skip them when looking for the highest.
- The label printer cuts off after 12 characters, so the form cannot grow. That is why there is no customer code in it.
- More than 9999 orders a month is not expected. Raise an error instead of a fifth digit.
- Decided on 2026-02-03 with the office and the delivery partner.
- The month follows the calendar here, not the business day. This is the only place where that is so.
- Customers quote the last four digits on the phone. A search by those must stay possible.
