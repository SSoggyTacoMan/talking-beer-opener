# DIY Talking Beer Opener BOM

Direct AliExpress NL item links extracted from AliExpress search-result HTML on 2026-06-30. Browser page-open was blocked by policy, so links are item URLs from result cards, not checkout-verified pages.

## Buy These

| Priority | Part | Buy link | Pick / option | Why this one |
|---|---|---|---|---|
| Must | DFPlayer Mini MP3 module | [AliExpress item 1005006462929348](https://nl.aliexpress.com/item/1005006462929348.html) | `DFPlayer Mini`, `MP3-TF-16P`, V3.0, 16 pins | Best result: about EUR 3.85, 4.7 rating, 3,000+ sold. Small board, MP3 from microSD, direct speaker output. |
| Must | Metal bottle opener insert | [AliExpress item 1005011782688613](https://nl.aliexpress.com/item/1005011782688613.html) | Round/flat stainless insert kit with screws | Best fit: about EUR 6.99, 4.9 rating, 1,000+ sold. Real metal takes bottle-opening force. |
| Must | 28 mm speaker | [AliExpress item 1005008459287038](https://nl.aliexpress.com/item/1005008459287038.html) | Select `8 ohm 1W 28mm` option if available | Best value: about EUR 0.99, 5 rating, 131 sold. Listing supports 20-57 mm sizes; use 28 mm for compact case. |
| Must | Better speaker backup | [AliExpress item 32947549129](https://nl.aliexpress.com/item/32947549129.html) | 2 pcs, 8 ohm 1 W, 28 mm, with wires | Safer speaker backup: 4.7 rating, 393 sold. Costs more, but exact 28 mm listing. |
| Must | Flat LiPo battery | [AliExpress item 1005006584143607](https://nl.aliexpress.com/item/1005006584143607.html) | `502030`, 3.7 V, 250 mAh, PH2.0/JST 2-pin | Best battery result: about EUR 5.99, 4.7 rating, 500+ sold. Compact, much smaller than AA/AAA. |
| Must | Microswitch trigger | [AliExpress item 1005009049556408](https://nl.aliexpress.com/item/1005009049556408.html) | 20 pcs mini micro switch, 3 pins, roller/arc lever | Best switch result: about EUR 6.69, 4.9 rating, 2,000+ sold. Lever makes automatic trigger easier. |
| Must | Small screws kit | [AliExpress item 1005007278965396](https://nl.aliexpress.com/item/1005007278965396.html) | M2/M2.5/M3 kit included | Best screw kit: about EUR 8.49, 4.8 rating, 5,000+ sold. Use for shell and metal insert. |
| Good | Heat-set inserts | [AliExpress item 1005006472962973](https://nl.aliexpress.com/item/1005006472962973.html) | M2/M2.5/M3 brass hot-melt insert kit | Best insert result: about EUR 5.99, 4.9 rating, 10,000+ sold. Cleaner than screwing into plastic. |
| Good | Silicone wire | [AliExpress item 1005006350734418](https://nl.aliexpress.com/item/1005006350734418.html) | 26-30 AWG silicone wire mix | Best wire result: about EUR 6.19, 4.8 rating, 5,000+ sold. Flexible wire fits tiny shell. |
| Optional | TP4056 USB-C charger board | [AliExpress item 1005006043031985](https://nl.aliexpress.com/item/1005006043031985.html) | Type-C TP4056 board with protection | Good optional charger: about EUR 2.75, 4.8 rating, 10,000+ sold. Warning: default 1 A charge current is too high for 250 mAh unless modified. |
| Optional | Alternate TP4056 | [AliExpress item 1005007791646079](https://nl.aliexpress.com/item/1005007791646079.html) | Type-C/Micro/Mini option with protection | About EUR 4.59, 4.9 rating, 2,000+ sold. Same 1 A warning. |

## Buy Elsewhere / Already Have

| Part | Recommendation |
|---|---|
| microSD card | Use old 4-32 GB known-good card if you have one. AliExpress storage is not worth trusting for tiny savings. |
| Red PETG filament | Buy locally if possible. Color/diameter consistency matters more than saving EUR 2. |
| Power switch | Skip for first prototype if you unplug battery. Add tiny slide switch later when shell layout is known. |

## Final Basket

```text
DFPlayer Mini
+ flat stainless bottle opener insert
+ 8 ohm 1 W 28 mm speaker
+ 502030 3.7 V 250 mAh LiPo
+ KW12-3 / mini lever microswitch
+ M2/M3 screws
+ red PETG shell
```

## Do Not Buy

| Skip | Reason |
|---|---|
| AA/AAA battery holder | Too bulky. Kills original-size goal. |
| CR2032 coin cell | Too weak for DFPlayer + speaker. |
| ISD1820 recorder | Easier, but bigger and worse than DFPlayer. |
| Plastic printed opener hook | Will fail. Use metal. |

## Notes

- Put `0001.mp3` on FAT32 microSD first.
- DFPlayer can run from single 3.7 V LiPo.
- TP4056 charger boards are optional. For 250 mAh LiPo, reduce charge current or charge battery externally.
