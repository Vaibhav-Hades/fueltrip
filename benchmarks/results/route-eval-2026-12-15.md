# Routing evaluation

Valhalla: http://localhost:8002

- auto: routes found 12/12, latency p50 721 ms, max 2781 ms
- motorcycle: routes found 12/12, latency p50 543 ms, max 1363 ms
- motor_scooter: routes found 12/12, latency p50 234 ms, max 817 ms

| id | route | kind | auto km / min / ms | motorcycle km / min / ms | motor_scooter km / min / ms | osrm car km / min | restriction note |
|---|---|---|---|---|---|---|---|
| r01 | Hyderabad Charminar to HITEC City | city | 20.6 / 22 / 710 | 20.6 / 22 / 141 | 18.7 / 27 / 167 | 19.3 / 25 |  |
| r02 | Hyderabad to Warangal | highway | 145.4 / 118 / 290 | 145.4 / 118 / 453 | 178.4 / 242 / 158 | 148.8 / 125 |  |
| r03 | Hyderabad to Vijayawada | highway | 275.9 / 204 / 493 | 275.9 / 204 / 464 | 278.8 / 378 / 288 | 273.5 / 217 |  |
| r04 | Gachibowli to Hyderabad airport | expressway | 32.4 / 23 / 104 | 33.5 / 38 / 147 | 34.4 / 48 / 70 | 32.3 / 26 | Outer Ring Road: two-wheelers reported prohibited (verify with official notice) |
| r05 | Bengaluru to Mysuru | expressway | 143.7 / 102 / 1302 | 155.9 / 153 / 1236 | 167.8 / 232 / 366 | 143.5 / 119 | Bengaluru-Mysuru Expressway main carriageway: two-wheelers reported prohibited (verify) |
| r06 | Bengaluru to Chennai | highway | 357.8 / 252 / 1317 | 369.1 / 271 / 1085 | 352.3 / 481 / 728 | 326.1 / 242 |  |
| r07 | Chennai to Puducherry | coastal | 152.8 / 138 / 919 | 152.8 / 138 / 652 | 155.6 / 216 / 344 | 165.0 / 143 |  |
| r08 | Kochi to Munnar | ghat | 126.3 / 111 / 2781 | 128.9 / 113 / 1363 | 132.2 / 183 / 817 | 125.3 / 132 |  |
| r09 | Coimbatore to Ooty | ghat | 112.3 / 101 / 1208 | 112.3 / 101 / 568 | 94.6 / 145 / 121 | 101.4 / 111 |  |
| r10 | Visakhapatnam to Araku Valley | ghat | 115.5 / 87 / 346 | 115.5 / 87 / 519 | 141.3 / 190 / 181 | 115.1 / 89 |  |
| r11 | Mangaluru to Udupi | highway | 55.6 / 45 / 669 | 55.6 / 45 / 329 | 61.1 / 85 / 76 | 55.5 / 52 |  |
| r12 | Thiruvananthapuram to Kanyakumari | highway | 92.9 / 82 / 733 | 92.9 / 82 / 737 | 105.4 / 145 / 448 | 92.9 / 95 |  |
