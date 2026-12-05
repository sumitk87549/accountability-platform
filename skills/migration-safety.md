# Skill: Migration Safety (run before applying any migration)
1. Show the generated migration and explain each operation in plain words.
2. Flag anything destructive (drop/rename column or table, type change, adding
   NOT NULL without default) and propose expand -> backfill -> contract.
3. Check indexes exist for new FKs and filter/order fields; check constraints
   (unique, check, partial unique for "one active assignment per user").
4. Confirm it works on the seeded dev DB and on an empty DB.
5. Never edit an already-applied migration; create a new one.
Wait for my approval before applying.