# Bank SMS rules

Rules an Android app uses to turn bank SMS into passbook entries. Messages are read on the phone; none are sent here.

Live file: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/sms/rules.json`

## Change a rule

1. Edit `sms/rules.json`. Do not edit `docs/sms/rules.json`: that is the published copy.
2. Add the message that was read wrongly to `sms/samples.json`, with the right answer in `expect`.
   Change names, account numbers and reference numbers first, because this repository is public.
3. Run `python3 sms/check.py`, or just push: GitHub runs the same check.

If every sample passes, the new rules are published with the next `version`. If one fails, the live
rules stay as they are and the Actions tab shows what went wrong.

## When a bank changes its format

The app marks a message `unread` when it comes from a known bank and mentions money, but no rule fits. A jump in
`unread` for one bank usually means a new format. User reports show what the new format looks like. Add one as a
sample, fix the rule, and push.

## What the parts do

Steps run in this order. All patterns ignore upper and lower case, and line breaks are read as spaces.

| Part | Purpose |
|---|---|
| `senders` | Sender code to bank name. Phone numbers are never accepted as banks |
| `fragments` | Shared pieces, used in patterns as `{{name}}` |
| `ignore` | Messages that are not transactions. `unless` cancels the match |
| `limit`, `balance` | Read first and removed, so they are never taken as the amount |
| `direction` | Debit or credit. The first group that matches decides; inside it, the earliest word wins |
| `amount`, `foreignAmount`, `account`, `channel`, `reference`, `party` | First match wins |
| `reportWords` | Words a user's error report may show. Every other word is hidden, so never add names |
| `selfTests` | Messages each phone tries before it accepts new rules |

Raise `engine` only when the app's parser code changes. Older apps then keep the last rules they understand.
