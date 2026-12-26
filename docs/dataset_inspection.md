# Dataset inspection

| File | Category | Pages | Tables | Unique chunks | Policy | Table | FAQ | Template | Status |
|---|---|---|---|---|---|---|---|---|---|
| sample_1.pdf | Fixed deposits and wealth | 25 | 16 | 25 | 6 | 2 | 10 | 7 | Indexed |
| sample_2.pdf | Payments, UPI, refunds | 25 | 18 | 21 | 3 | 2 | 10 | 6 | Indexed |
| sample_3.pdf | Credit cards | 26 | 18 | 23 | 8 | 2 | 10 | 3 | Indexed |
| sample_4.pdf | Savings and operations | 25 | 19 | 25 | 3 | 3 | 10 | 9 | Indexed |
| sample_5.pdf | Personal loans | 26 | 16 | 30 | 13 | 4 | 10 | 3 | Indexed |
| sample_6.pdf | KYC and security | 25 | 14 | 20 | 6 | 0 | 10 | 4 | Indexed |

All pages have extractable text. Effective date: October 1, 2026. Each file has 100 printed FAQs with 10 distinct ones.

## Problems found and handling
| Problem | Handling |
|---|---|
| ₹ extracts as `I` or `■` (ZapfDingbats glyph) | Replaced by font |
| "₹5,00,0" (savings) and "₹1,00,0" (loan) are cut off | Flagged, not guessed |
| Loan FAQs cite the wrong section numbers | Section phrases removed; FAQ entry and page cited |
| Contents lists do not match real headings | Contents skipped |
| Delay compensation T+2 vs T+5; mandate fee ₹150-400 vs ₹150-350 | Both kept; the LLM is told to report both |
| Forex markup with and without GST; physical card annual fee missing from FAQ | Both kept |
| Card freeze path differs between card and KYC files; ₹5,000 contactless vs 2FA above ₹2,000 | Both kept |
| Markdown symbols in text | Stripped |

## Validation
Automated tests check the rupee fix, table header pairing, the foreclosure section and page, and that 60 unique FAQs remain. Key values in the evaluation sets were matched against chunk text. Not every table cell was compared with the PDF by eye.
