# triangle_loop

Known hard case for the hybrid algorithm: the best plan revisits a planet through a loop of off-path planets, so the stored simple paths alone cannot find it.

- Routes (1 day each): P0–X, X–P3, X–Y, Y–Z, Z–X. Autonomy 10. Departure P0, arrival P3.
- Countdown 5. Hunters: P0 days 1–5, P3 days 1–4, X days 2 and 3, Y day 3, Z day 2.
- Only simple path: P0 → X → P3. With waits it gives at best 1 encounter (90%).
- Best plan: P0 (day 0) → X (1) → Y (2) → Z (3) → X (4) → P3 (5), all on hunter-free cells: 0 encounters, **100%**.

Expected: `give-me-the-odds fixtures/triangle_loop/millennium-falcon.json fixtures/triangle_loop/empire.json` prints `100`. Phase 1 alone must give `k1 = 1`, and phase 2 must improve it to `k = 0`.
