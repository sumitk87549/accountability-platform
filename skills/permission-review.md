# Skill: Permission Review (run after every new or changed endpoint)
For the endpoint, answer in a table:
1. Who may call it? (anonymous / USER / SCRUM_MASTER / ADMIN)
2. How is the queryset scoped for each role?
3. Which fields can the client write? Any server-owned field exposed? (owner,
   role, status, assignment)
4. What happens for: another user's object, an unassigned user's object, an
   ex-mentor after a switch, an anonymous request? (expected: 404/401, no data)
5. Is it rate-limited if it is auth, AI, chat or submit?
6. Is the response free of PII/internal data for the caller's role?
Then write or confirm tests for each negative case. If any answer is unclear,
STOP and report it instead of guessing.