# Delivery partner API

- At most 50 items per request. It answers 200 and silently drops everything after the 50th (seen 2026-06-02, 38 cafes got half an order).
- Send larger orders in parts, one after the other. Two requests for the same order at the same time are mixed up on their side.
- The key of each part is `<order id>-<part number>`, starting at 1: `TW-2606-0007-1`. This holds for orders with one part too.
- The same key within 24 hours is ignored, so sending again after a failure is safe.
- An order without lines must not be sent. They bill a stop for it.
- Their test system accepts anything and proves nothing about limits.
- Limits per minute are far above what the bakery needs. No waiting between parts is needed.
- Quantities are pieces, never boxes. They convert boxes themselves.
- Their support answers by phone before 15:00, e-mail takes days.
- Version 1 of the API is switched off in March 2027. The code already uses version 2.
- They round delivery windows to 15 minutes without telling anyone.
- Ferry days (Tuesday and Friday) have an earlier limit: 02:30 instead of 04:30.
