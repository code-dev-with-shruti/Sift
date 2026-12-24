# Expense splitter

Keeps track of who paid for what on a trip and works out the fewest payments needed to settle up.

Each person gets a net balance: what they paid minus their share. The app then matches the largest debtor with the largest creditor until every balance is zero.

Stack: React, Express, SQLite. Run npm install and npm start.
Known issue: rounding can leave one paisa unassigned, so the last person absorbs it.
