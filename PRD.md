# Product requirements

## Problem

A shop owner sees that this month's sales are lower than last month's. The accounting export tells them the total, not the cause. Spreadsheets take an hour and still end in a guess.

## Who it is for

Owners and managers of small shops and distributors, mostly in India, who keep sales in a billing or accounting tool that exports CSV. They are not analysts. They read in plain sentences and want one thing to check next.

## What it does

Upload a CSV. DipDetective compares two periods, ranks the products, places and weeks behind the change, splits each product's change into volume, price and mix, and writes a short explanation. The same file always gives the same answer. There is no language model in the loop.

## Requirements

| # | Requirement | Status |
| --- | --- | --- |
| R1 | Create an account, sign in, sign out, sign out everywhere, change password | Built |
| R2 | Upload a CSV up to 10 MB, see the first rows, confirm the column match | Built |
| R3 | Compare this month, this week or this month against last year, or two custom ranges | Built |
| R4 | Plain-English explanation with the top three causes, concentration, best location and weakest stretch, and what to check next | Built |
| R5 | Price, volume and mix per product that add up exactly to the change | Built, checked in code on every run |
| R6 | Waterfall chart and tables for product, location and period | Built |
| R7 | Saved history, delete, PDF and CSV export | Built |
| R8 | One-tap sample data so a new visitor sees a result in seconds | Built |
| R9 | Light and dark themes, currency and usual comparison saved to the account | Built |
| R10 | Admin page: accounts, deactivate, recent activity. Admins made only on the server | Built |
| R11 | Rows that cannot be read are skipped and counted, never hidden | Built |
| R12 | Email verification, password reset | Not built. Needs a mail provider |
| R15 | Search, filter and sort history. Tick two analyses and compare them side by side | Built |
| R16 | Result page: biggest causes, jump links, a tick list of what to check, copy, print, delete | Built |
| R17 | Help page (file guide, formats, FAQ) and a Your data page | Built |
| R18 | A 404 page that points somewhere useful | Built |
| R19 | Sidebar navigation with a Hide sidebar button, a drawer on phones, and a top bar with New analysis | Built |
| R20 | A signed-out page, and a sign-in page that shows what a result looks like | Built |
| R21 | Settings in six sections: appearance, analysis, account, your data, devices, delete account. Text size, spacing, movement and sidebar are kept on the device | Built |
| R22 | Download all of my data as one file | Built |
| R23 | Delete my account with my password, removing everything saved under it | Built |
| R24 | A custom icon for browser tabs, phones and installs | Built |
| R13 | Tamil and Hindi explanations | Not built |
| R14 | Read-only share link for an analysis | Not built |

## Rules the product keeps

- Every number on screen comes from arithmetic on the person's file.
- A wrong or missing setting stops the server. It never runs weaker.
- A person can only ever see their own data.
- Errors are plain sentences. No stack traces, SQL or validation jargon reach the screen.

## Out of scope

Live connections to billing tools, forecasting, multi-user teams, payments.

## Success looks like

A first-time visitor presses the sample button and understands the result without help. A shop owner uploads a real export and the top cause matches what they suspected, or surprises them in a way they can check.

## Open questions

- Which mail provider for verification and reset?
- Is one shop per account enough, or do owners with several shops need a workspace?
- Should a result be shareable with an accountant who has no account?
